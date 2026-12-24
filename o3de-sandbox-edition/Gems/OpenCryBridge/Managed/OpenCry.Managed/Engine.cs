// SPDX-License-Identifier: Apache-2.0 OR MIT
using System.Numerics;
using System.Runtime.InteropServices;
using System.Text;

namespace OpenCry;

/// <summary>Calls from C# into O3DE. Values here are in O3DE units: metres, Z up, Y forward.</summary>
public static unsafe class Engine
{
    private static HostApi _api;
    private static bool _attached;

    internal static void Attach(in HostApi api) { _api = api; _attached = true; }
    internal static void Detach() => _attached = false;

    private static ref readonly HostApi Api
    {
        get
        {
            if (!_attached) throw new InvalidOperationException("The engine is not attached.");
            return ref _api;
        }
    }

    internal static void WriteLog(int level, string message)
    {
        if (!_attached) { Console.Error.WriteLine(message); return; }
        fixed (byte* text = Encode(message)) _api.Log(_api.Context, level, text);
    }

    /// <summary>Runs a console command through the engine console.</summary>
    public static bool Execute(string command)
    {
        fixed (byte* text = Encode(command)) return Api.ExecuteCommand(_api.Context, text) != 0;
    }

    public static string? GetCVar(string name)
    {
        fixed (byte* text = Encode(name))
        {
            var pinned = text;
            return ReadString((buffer, capacity) => _api.GetCVar(_api.Context, pinned, buffer, capacity));
        }
    }

    internal static bool Exists(ulong id) => _attached && _api.EntityExists(_api.Context, id) != 0;
    internal static string? Name(ulong id) => ReadString((buffer, capacity) => Api.EntityName(_api.Context, id, buffer, capacity));
    internal static ulong Parent(ulong id) => Api.EntityParent(_api.Context, id);
    internal static ulong Find(string name)
    {
        fixed (byte* text = Encode(name)) return Api.EntityFind(_api.Context, text);
    }

    /// <summary>Reads many world transforms in one call. Returns how many entities had one.</summary>
    public static int GetTransforms(ReadOnlySpan<Entity> entities, Span<NativeTransform> results)
    {
        if (results.Length < entities.Length) throw new ArgumentException("Too small.", nameof(results));
        fixed (Entity* ids = entities)
        fixed (NativeTransform* output = results)
            return Api.GetTransforms(_api.Context, (ulong*)ids, output, entities.Length);
    }

    /// <summary>Writes many world transforms in one call. Returns how many were applied.</summary>
    public static int SetTransforms(ReadOnlySpan<Entity> entities, ReadOnlySpan<NativeTransform> values)
    {
        if (values.Length < entities.Length) throw new ArgumentException("Too small.", nameof(values));
        fixed (Entity* ids = entities)
        fixed (NativeTransform* input = values)
            return Api.SetTransforms(_api.Context, (ulong*)ids, input, entities.Length);
    }

    /// <summary>Casts a ray through the default physics scene. Returns null when nothing is hit.</summary>
    public static RayHit? Raycast(Vector3 start, Vector3 direction, float distance, Entity ignore = default)
    {
        if (direction == Vector3.Zero || distance <= 0) return null;
        NativeRayHit hit;
        return Api.Raycast(_api.Context, start, Vector3.Normalize(direction), distance, ignore.Id, &hit) != 0
            ? new RayHit(new Entity(hit.Entity), hit.Position, hit.Normal, hit.Distance)
            : null;
    }

    internal static Vector3 GetVelocity(ulong id)
    {
        Vector3 value;
        return Api.GetVelocity(_api.Context, id, &value) != 0 ? value : Vector3.Zero;
    }

    internal static bool SetVelocity(ulong id, Vector3 value) => Api.SetVelocity(_api.Context, id, value) != 0;
    internal static bool ApplyImpulse(ulong id, Vector3 value) => Api.ApplyImpulse(_api.Context, id, value) != 0;

    /// <summary>Value of an O3DE input channel, for example "keyboard_key_alphanumeric_W".</summary>
    public static float GetInput(string channel)
    {
        fixed (byte* text = Encode(channel)) return Api.GetInput(_api.Context, text);
    }

    private static byte[] Encode(string text)
    {
        var bytes = new byte[Encoding.UTF8.GetByteCount(text) + 1];
        Encoding.UTF8.GetBytes(text, bytes);
        return bytes;
    }

    private delegate int Reader(byte* buffer, int capacity);

    private static string? ReadString(Reader read)
    {
        var buffer = new byte[256];
        while (true)
        {
            int length;
            fixed (byte* pointer = buffer) length = read(pointer, buffer.Length);
            if (length < 0) return null;
            if (length < buffer.Length) return Encoding.UTF8.GetString(buffer, 0, length);
            buffer = new byte[length + 1];
        }
    }
}

public readonly record struct RayHit(Entity Entity, Vector3 Position, Vector3 Normal, float Distance);

public static class Log
{
    public static void Info(object? message) => Engine.WriteLog(0, message?.ToString() ?? "null");
    public static void Warning(object? message) => Engine.WriteLog(1, message?.ToString() ?? "null");
    public static void Error(object? message) => Engine.WriteLog(2, message?.ToString() ?? "null");
}

/// <summary>Refers to an O3DE entity. O3DE owns it; this stays safe to hold after it is destroyed.</summary>
[StructLayout(LayoutKind.Sequential)]
public readonly record struct Entity(ulong Id)
{
    public bool IsValid => Id != 0 && Engine.Exists(Id);
    public string Name => Engine.Name(Id) ?? "";
    public Entity Parent => new(Engine.Parent(Id));

    public static Entity Find(string name) => new(Engine.Find(name));

    /// <summary>World transform, or identity when the entity is gone.</summary>
    public NativeTransform Transform
    {
        get
        {
            Span<NativeTransform> result = [new() { Rotation = Quaternion.Identity, Scale = 1 }];
            Engine.GetTransforms([this], result);
            return result[0];
        }
    }

    /// <summary>Returns false when the entity is gone.</summary>
    public bool SetTransform(in NativeTransform value) => Engine.SetTransforms([this], [value]) == 1;

    /// <summary>Rigid body velocity, or zero without a rigid body.</summary>
    public Vector3 Velocity => Engine.GetVelocity(Id);
    public bool SetVelocity(Vector3 value) => Engine.SetVelocity(Id, value);

    public bool ApplyImpulse(Vector3 impulse) => Engine.ApplyImpulse(Id, impulse);

    public T? GetBehaviour<T>() where T : class => ScriptRuntime.BehavioursOn(this).OfType<T>().FirstOrDefault();
    public IEnumerable<T> GetBehaviours<T>() where T : class => ScriptRuntime.BehavioursOn(this).OfType<T>();
}
