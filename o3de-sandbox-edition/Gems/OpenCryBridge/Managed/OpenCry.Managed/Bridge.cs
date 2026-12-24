// SPDX-License-Identifier: Apache-2.0 OR MIT
using System.Runtime.InteropServices;
using System.Runtime.Loader;
using System.Text;

namespace OpenCry;

/// <summary>Entry points called by the native host. No exception may leave this class.</summary>
internal static unsafe class Bridge
{
    [UnmanagedCallersOnly]
    public static int Initialize(HostApi* host, ManagedApi* managed)
    {
        if (host->Version != HostApi.CurrentVersion || host->Size != sizeof(HostApi) || managed->Size != sizeof(ManagedApi))
            return 0;

        Engine.Attach(*host);
        // Companion assemblies such as OpenCry.Sandbox sit beside this one but are not in its deps.json.
        var context = AssemblyLoadContext.GetLoadContext(typeof(Bridge).Assembly)!;
        context.Resolving -= ResolveBeside;
        context.Resolving += ResolveBeside;

        managed->Version = HostApi.CurrentVersion;
        managed->LoadScripts = &LoadScripts;
        managed->Create = &Create;
        managed->Destroy = &Destroy;
        managed->SetEnabled = &SetEnabled;
        managed->SetProperty = &SetProperty;
        managed->GetProperty = &GetProperty;
        managed->DescribeTypes = &DescribeTypes;
        managed->Tick = &Tick;
        managed->FixedTick = &FixedTick;
        managed->Shutdown = &Shutdown;
        return 1;
    }

    private static System.Reflection.Assembly? ResolveBeside(AssemblyLoadContext context, System.Reflection.AssemblyName name)
    {
        var path = Path.Combine(ScriptRuntime.RuntimeDirectory, name.Name + ".dll");
        return File.Exists(path) ? context.LoadFromAssemblyPath(path) : null;
    }

    [UnmanagedCallersOnly]
    private static int LoadScripts(byte* path) => Guard(() => ScriptRuntime.Load(Utf8(path)) ? 1 : 0);

    [UnmanagedCallersOnly]
    private static ulong Create(ulong entity, byte* type, byte* json) =>
        Guard(() => ScriptRuntime.Create(new Entity(entity), Utf8(type), json == null ? null : Utf8(json)));

    [UnmanagedCallersOnly]
    private static void Destroy(ulong id) => Guard(() => { ScriptRuntime.Destroy(id); return 0; });

    [UnmanagedCallersOnly]
    private static int SetEnabled(ulong id, int enabled) => Guard(() => ScriptRuntime.SetEnabled(id, enabled != 0) ? 1 : 0);

    [UnmanagedCallersOnly]
    private static int SetProperty(ulong id, byte* name, byte* value) =>
        Guard(() => ScriptRuntime.SetProperty(id, Utf8(name), Utf8(value)) ? 1 : 0);

    [UnmanagedCallersOnly]
    private static int GetProperty(ulong id, byte* name, byte* buffer, int capacity) =>
        Guard(() => CopyOut(ScriptRuntime.GetProperty(id, Utf8(name)), buffer, capacity), -1);

    [UnmanagedCallersOnly]
    private static int DescribeTypes(byte* buffer, int capacity) =>
        Guard(() => CopyOut(ScriptRuntime.DescribeTypes(), buffer, capacity), -1);

    [UnmanagedCallersOnly]
    private static void Tick(double now, float delta) => Guard(() => { ScriptRuntime.Tick(now, delta); return 0; });

    [UnmanagedCallersOnly]
    private static void FixedTick(float delta) => Guard(() => { ScriptRuntime.FixedTick(delta); return 0; });

    [UnmanagedCallersOnly]
    private static void Shutdown() => Guard(() => { ScriptRuntime.Shutdown(); return 0; });

    private static string Utf8(byte* text) => Marshal.PtrToStringUTF8((nint)text) ?? "";

    private static int CopyOut(string? text, byte* buffer, int capacity)
    {
        if (text is null) return -1;
        var bytes = Encoding.UTF8.GetBytes(text);
        if (buffer != null && capacity > 0)
        {
            var count = Math.Min(bytes.Length, capacity - 1);
            bytes.AsSpan(0, count).CopyTo(new Span<byte>(buffer, count));
            buffer[count] = 0;
        }
        return bytes.Length;
    }

    private static T Guard<T>(Func<T> call, T failure = default!)
    {
        try { return call(); }
        catch (Exception e)
        {
            Log.Error(e.ToString());
            return failure;
        }
    }
}
