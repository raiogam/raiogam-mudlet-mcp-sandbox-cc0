// SPDX-License-Identifier: Apache-2.0 OR MIT
#include "DotNetHost.h"

#include <array>
#include <cstdio>
#include <cstdlib>
#include <vector>

#if defined(_WIN32)
#ifndef WIN32_LEAN_AND_MEAN
#define WIN32_LEAN_AND_MEAN
#endif
#ifndef NOMINMAX
#define NOMINMAX
#endif
#include <windows.h>
#define OCB_CALL __cdecl
#define OCB_TEXT(text) L##text
#else
#include <dlfcn.h>
#define OCB_CALL
#define OCB_TEXT(text) text
#endif

namespace OpenCryBridge
{
    namespace
    {
        namespace fs = std::filesystem;
        using Char = fs::path::value_type; // UTF-16 on Windows and UTF-8 elsewhere, as hostfxr expects

        // The documented hostfxr entry points: https://learn.microsoft.com/dotnet/core/tutorials/netcore-hosting
        using InitializeFn = int32_t(OCB_CALL*)(const Char* runtimeConfig, const void* parameters, void** context);
        using GetDelegateFn = int32_t(OCB_CALL*)(void* context, int32_t type, void** function);
        using CloseFn = int32_t(OCB_CALL*)(void* context);
#if defined(_WIN32)
        using LoadAssemblyFn = int(__stdcall*)(const Char*, const Char*, const Char*, const Char*, void*, void**);
#else
        using LoadAssemblyFn = int (*)(const Char*, const Char*, const Char*, const Char*, void*, void**);
#endif
        constexpr int32_t LoadAssemblyAndGetFunctionPointer = 5;
        const Char* const UnmanagedCallersOnlyMethod = reinterpret_cast<const Char*>(static_cast<intptr_t>(-1));

        void* OpenLibrary(const fs::path& path)
        {
#if defined(_WIN32)
            return reinterpret_cast<void*>(::LoadLibraryW(path.c_str()));
#else
            return ::dlopen(path.c_str(), RTLD_LAZY | RTLD_LOCAL);
#endif
        }

        template<typename Function>
        Function Symbol(void* library, const char* name)
        {
#if defined(_WIN32)
            return reinterpret_cast<Function>(::GetProcAddress(static_cast<HMODULE>(library), name));
#else
            return reinterpret_cast<Function>(::dlsym(library, name));
#endif
        }

        fs::path Environment(const char* name)
        {
#if defined(_WIN32)
            const std::wstring wide(name, name + std::char_traits<char>::length(name));
            const wchar_t* value = ::_wgetenv(wide.c_str());
#else
            const char* value = std::getenv(name);
#endif
            return value ? fs::path(value) : fs::path();
        }

        //! Numeric parts of "10.0.16". A preview suffix is ignored, so a release sorts equal to its previews.
        std::array<int, 3> ParseVersion(const std::string& text)
        {
            std::array<int, 3> parts{};
            size_t index = 0;
            for (const char c : text)
            {
                if (c >= '0' && c <= '9')
                {
                    parts[index] = parts[index] * 10 + (c - '0');
                }
                else if (c != '.' || ++index == parts.size())
                {
                    break;
                }
            }
            return parts;
        }

        std::string Hex(int32_t code)
        {
            char buffer[16];
            std::snprintf(buffer, sizeof(buffer), "0x%08x", static_cast<unsigned>(code));
            return buffer;
        }

        LoadAssemblyFn g_loadAssembly = nullptr; // set once: the runtime lives as long as the process
    } // namespace

    fs::path DotNetHost::FindHostFxr(const fs::path& dotnetRoot)
    {
        std::vector<fs::path> roots;
        if (!dotnetRoot.empty())
        {
            roots.push_back(dotnetRoot);
        }
        else
        {
            roots.push_back(Environment("DOTNET_ROOT"));
#if defined(_WIN32)
            roots.push_back(Environment("ProgramFiles") / "dotnet");
#elif defined(__APPLE__)
            roots.insert(roots.end(), { "/usr/local/share/dotnet", "/opt/homebrew/opt/dotnet/libexec" });
#else
            roots.insert(roots.end(), { "/usr/lib/dotnet", "/usr/share/dotnet", "/usr/lib64/dotnet", "/snap/dotnet-sdk/current" });
#endif
#if !defined(_WIN32)
            if (const fs::path home = Environment("HOME"); !home.empty())
            {
                roots.push_back(home / ".dotnet");
            }
#endif
        }

#if defined(_WIN32)
        constexpr const char* fileName = "hostfxr.dll";
#elif defined(__APPLE__)
        constexpr const char* fileName = "libhostfxr.dylib";
#else
        constexpr const char* fileName = "libhostfxr.so";
#endif
        for (const fs::path& root : roots)
        {
            if (root.empty())
            {
                continue;
            }
            fs::path best;
            std::array<int, 3> bestVersion{ -1, 0, 0 };
            std::error_code error;
            for (const auto& entry : fs::directory_iterator(root / "host" / "fxr", error))
            {
                const auto version = ParseVersion(entry.path().filename().string());
                if (version > bestVersion && fs::exists(entry.path() / fileName, error))
                {
                    bestVersion = version;
                    best = entry.path() / fileName;
                }
            }
            if (!best.empty())
            {
                return best;
            }
        }
        return {};
    }

    bool DotNetHost::Start(const fs::path& runtimeDirectory, const OcbHostApi& host)
    {
        if (m_running)
        {
            return true;
        }
        const fs::path assembly = runtimeDirectory / "OpenCry.Managed.dll";
        const fs::path config = runtimeDirectory / "OpenCry.Managed.runtimeconfig.json";
        std::error_code error;
        if (!fs::exists(assembly, error) || !fs::exists(config, error))
        {
            return Fail("OpenCry.Managed was not found in " + runtimeDirectory.string() + ". Run Scripts/setup.py first.");
        }

        if (!g_loadAssembly)
        {
            const fs::path library = FindHostFxr();
            if (library.empty())
            {
                return Fail("No .NET runtime was found. Install .NET 10 or newer, or set DOTNET_ROOT.");
            }
            void* hostfxr = OpenLibrary(library);
            const auto initialize = hostfxr ? Symbol<InitializeFn>(hostfxr, "hostfxr_initialize_for_runtime_config") : nullptr;
            const auto getDelegate = hostfxr ? Symbol<GetDelegateFn>(hostfxr, "hostfxr_get_runtime_delegate") : nullptr;
            const auto close = hostfxr ? Symbol<CloseFn>(hostfxr, "hostfxr_close") : nullptr;
            if (!initialize || !getDelegate || !close)
            {
                return Fail("Could not load " + library.string());
            }

            void* context = nullptr;
            // Positive codes mean the runtime was already started by someone else, which is fine.
            int32_t code = initialize(config.c_str(), nullptr, &context);
            if (code < 0 || !context)
            {
                return Fail("The .NET runtime did not start (" + Hex(code) + "). The installed version may be too old.");
            }
            void* function = nullptr;
            code = getDelegate(context, LoadAssemblyAndGetFunctionPointer, &function);
            close(context);
            if (code != 0 || !function)
            {
                return Fail("The .NET runtime did not provide its loader (" + Hex(code) + ").");
            }
            g_loadAssembly = reinterpret_cast<LoadAssemblyFn>(function);
        }

        void* entry = nullptr;
        const int code = g_loadAssembly(assembly.c_str(), OCB_TEXT("OpenCry.Bridge, OpenCry.Managed"), OCB_TEXT("Initialize"),
            UnmanagedCallersOnlyMethod, nullptr, &entry);
        if (code != 0 || !entry)
        {
            return Fail("OpenCry.Bridge.Initialize could not be loaded (" + Hex(code) + ").");
        }

        m_api = {};
        m_api.version = OCB_ABI_VERSION;
        m_api.size = sizeof(OcbManagedApi);
        if (!reinterpret_cast<OcbInitializeFn>(entry)(&host, &m_api))
        {
            return Fail("The C# assemblies and this Gem were built from different versions. Rebuild both.");
        }
        m_error.clear();
        m_running = true;
        return true;
    }

    void DotNetHost::Stop()
    {
        if (m_running)
        {
            m_running = false;
            m_api.shutdown();
            m_api = {};
        }
    }

    bool DotNetHost::Fail(std::string message)
    {
        m_error = std::move(message);
        return false;
    }
} // namespace OpenCryBridge
