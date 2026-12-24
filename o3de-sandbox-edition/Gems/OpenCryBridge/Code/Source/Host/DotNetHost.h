// SPDX-License-Identifier: Apache-2.0 OR MIT
#pragma once

#include <OpenCryBridge/BridgeAbi.h>

#include <filesystem>
#include <string>

namespace OpenCryBridge
{
    //! Starts the .NET runtime inside this process and connects it to the bridge.
    //! Uses only the standard library, so it builds and is tested without O3DE.
    class DotNetHost
    {
    public:
        //! runtimeDirectory holds OpenCry.Managed.dll and its runtimeconfig.json.
        //! .NET cannot be unloaded or started twice in one process. Later calls reuse it.
        bool Start(const std::filesystem::path& runtimeDirectory, const OcbHostApi& host);
        void Stop();

        bool IsRunning() const { return m_running; }
        const OcbManagedApi& Api() const { return m_api; }
        const std::string& Error() const { return m_error; }

        //! Newest hostfxr library in the given .NET install, or in the usual places when empty.
        static std::filesystem::path FindHostFxr(const std::filesystem::path& dotnetRoot = {});

    private:
        bool Fail(std::string message);

        OcbManagedApi m_api{};
        std::string m_error;
        bool m_running = false;
    };
} // namespace OpenCryBridge
