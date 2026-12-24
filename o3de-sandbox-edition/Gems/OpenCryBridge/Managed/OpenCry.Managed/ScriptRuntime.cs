// SPDX-License-Identifier: Apache-2.0 OR MIT
using System.Reflection;
using System.Runtime.CompilerServices;
using System.Runtime.Loader;
using System.Text.Json;

namespace OpenCry;

/// <summary>Owns loaded scripts and their instances, and runs their lifecycle.</summary>
public static class ScriptRuntime
{
    private static readonly SortedDictionary<ulong, Behaviour> Instances = [];
    private static readonly Dictionary<Entity, List<Behaviour>> ByEntity = [];
    private static ulong _nextId = 1;
    private static ScriptAssembly? _scripts;
    private static ScriptSource? _source;

    internal static string RuntimeDirectory { get; } = Path.GetDirectoryName(typeof(ScriptRuntime).Assembly.Location)!;

    /// <summary>Raised before updates with the current time and the frame or step length.</summary>
    public static event Action<double, float>? BeforeUpdate;

    public static double Now { get; private set; }
    public static float Delta { get; private set; }

    public static IReadOnlyList<Behaviour> BehavioursOn(Entity entity) =>
        ByEntity.TryGetValue(entity, out var list) ? list.ToArray() : [];

    // ---- Loading -------------------------------------------------------------------------

    internal static bool Load(string path)
    {
        _source = new ScriptSource(path);
        return _source.Build() is { } image && Apply(image);
    }

    /// <summary>Swaps in new code. On any failure the old code keeps running.</summary>
    internal static bool Apply(ScriptImage image)
    {
        ScriptAssembly next;
        try { next = new ScriptAssembly(image); }
        catch (Exception e)
        {
            Log.Error($"C# scripts could not be loaded, keeping the previous version. {e.Message}");
            return false;
        }

        var replacements = new Dictionary<Behaviour, Behaviour>(ReferenceEqualityComparer.Instance);
        try
        {
            foreach (var old in Instances.Values)
            {
                var type = next.Find(old.GetType().FullName!)
                    ?? throw new InvalidOperationException($"{old.GetType().FullName} is in use and no longer exists.");
                replacements[old] = (Behaviour)Activator.CreateInstance(type)!;
            }
            foreach (var (old, fresh) in replacements) StateTransfer.Copy(old, fresh, replacements);
        }
        catch (Exception e)
        {
            Log.Error($"C# reload was cancelled, keeping the previous version. {(e.InnerException ?? e).Message}");
            next.Unload();
            return false;
        }

        foreach (var id in Instances.Keys.ToArray()) Instances[id] = replacements[Instances[id]];
        foreach (var list in ByEntity.Values)
            for (var i = 0; i < list.Count; i++) list[i] = replacements[list[i]];

        var previous = _scripts;
        _scripts = next;
        foreach (var old in replacements.Keys) old.InstanceId = 0;
        previous?.Unload();
        foreach (var fresh in replacements.Values) Run(fresh, fresh.OnReloaded);
        Log.Info($"C# scripts loaded: {next.Types.Count} types, {replacements.Count} live instances kept.");
        return true;
    }

    // ---- Instances -----------------------------------------------------------------------

    internal static ulong Create(Entity entity, string typeName, string? json)
    {
        var type = _scripts?.Find(typeName);
        if (type is null)
        {
            Log.Error($"C# script type '{typeName}' was not found.");
            return 0;
        }

        var behaviour = (Behaviour)Activator.CreateInstance(type)!;
        behaviour.Entity = entity;
        behaviour.InstanceId = _nextId++;
        if (!string.IsNullOrEmpty(json))
        {
            var values = JsonSerializer.Deserialize<Dictionary<string, string>>(json) ?? [];
            foreach (var (name, value) in values) Assign(behaviour, name, value);
        }

        Instances.Add(behaviour.InstanceId, behaviour);
        if (!ByEntity.TryGetValue(entity, out var list)) ByEntity[entity] = list = [];
        list.Add(behaviour);
        var id = behaviour.InstanceId;
        Run(behaviour, behaviour.OnAwake);
        if (behaviour.IsAlive) SetEnabled(id, true);
        return id;
    }

    internal static void Destroy(ulong id)
    {
        if (!Instances.TryGetValue(id, out var behaviour)) return;
        SetEnabled(id, false);
        Instances.Remove(id);
        if (ByEntity.TryGetValue(behaviour.Entity, out var list))
        {
            list.Remove(behaviour);
            if (list.Count == 0) ByEntity.Remove(behaviour.Entity);
        }
        Run(behaviour, behaviour.OnDestroy);
        behaviour.InstanceId = 0;
    }

    internal static bool SetEnabled(ulong id, bool enabled)
    {
        if (!Instances.TryGetValue(id, out var behaviour)) return false;
        if (behaviour.Active == enabled) return true;
        behaviour.Active = enabled;
        if (enabled) behaviour.Faulted = false;
        Run(behaviour, enabled ? behaviour.OnEnabled : behaviour.OnDisabled);
        return true;
    }

    internal static bool SetProperty(ulong id, string name, string value) =>
        Instances.TryGetValue(id, out var behaviour) && Assign(behaviour, name, value);

    internal static string? GetProperty(ulong id, string name) =>
        Instances.TryGetValue(id, out var behaviour) && ExposedMember.Find(behaviour.GetType(), name) is { } member
            ? PropertyText.Format(member.Get(behaviour))
            : null;

    private static bool Assign(Behaviour behaviour, string name, string value)
    {
        if (ExposedMember.Find(behaviour.GetType(), name) is not { } member)
        {
            Log.Warning($"{behaviour.GetType().Name} has no exposed property '{name}'.");
            return false;
        }
        try
        {
            member.Set(behaviour, PropertyText.Parse(member.Type, value));
            return true;
        }
        catch (Exception e)
        {
            Log.Error($"{behaviour.GetType().Name}.{name} = '{value}' failed: {(e.InnerException ?? e).Message}");
            return false;
        }
    }

    internal static string DescribeTypes()
    {
        var types = _scripts?.Types.Values.OrderBy(t => t.FullName, StringComparer.Ordinal).Select(type => new
        {
            name = type.FullName,
            properties = ExposedMember.All(type).Select(m => new { name = m.Name, type = m.Type.Name }).ToArray(),
        });
        return JsonSerializer.Serialize(types?.ToArray() ?? []);
    }

    // ---- Frame ---------------------------------------------------------------------------

    internal static void Tick(double now, float delta)
    {
        if (_source?.TakeRebuilt() is { } image) Apply(image);
        (Now, Delta) = (now, delta);
        BeforeUpdate?.Invoke(now, delta);
        Step(behaviour => behaviour.OnUpdate);
    }

    internal static void FixedTick(float delta)
    {
        var frameDelta = Delta;
        Delta = delta;
        BeforeUpdate?.Invoke(Now, delta);
        Step(behaviour => behaviour.OnFixedUpdate);
        Delta = frameDelta;
        BeforeUpdate?.Invoke(Now, frameDelta);
    }

    private static void Step(Func<Behaviour, Action> callback)
    {
        // Scripts may create or destroy others while this runs, so walk a snapshot.
        foreach (var behaviour in Instances.Values.ToArray())
        {
            if (!behaviour.IsAlive || !behaviour.Active || behaviour.Faulted) continue;
            if (!behaviour.Started)
            {
                behaviour.Started = true;
                Run(behaviour, behaviour.OnStart);
                if (!behaviour.IsAlive || !behaviour.Active || behaviour.Faulted) continue;
            }
            Run(behaviour, callback(behaviour));
        }
    }

    /// <summary>A script that throws is paused, so one bad script cannot flood the log or stop the rest.</summary>
    private static void Run(Behaviour behaviour, Action callback)
    {
        try { callback(); }
        catch (Exception e)
        {
            behaviour.Faulted = true;
            Log.Error($"{behaviour.GetType().Name} on '{behaviour.Entity.Name}' was paused after an error in {callback.Method.Name}: {e}");
        }
    }

    internal static void Shutdown()
    {
        foreach (var id in Instances.Keys.Reverse().ToArray()) Destroy(id);
        _source = null;
        _scripts?.Unload();
        _scripts = null;
        BeforeUpdate = null;
        Engine.Detach();
    }
}

/// <summary>One loaded version of the game's scripts, in a context that can be unloaded.</summary>
internal sealed class ScriptAssembly
{
    private readonly Context _context = new();
    public IReadOnlyDictionary<string, Type> Types { get; }

    public ScriptAssembly(ScriptImage image)
    {
        // Loading from memory leaves the file free for the next build.
        using var code = new MemoryStream(image.Code);
        using var symbols = image.Symbols is null ? null : new MemoryStream(image.Symbols);
        _context.Directory = image.Directory;
        var assembly = _context.LoadFromStream(code, symbols);
        Types = assembly.GetTypes()
            .Where(t => !t.IsAbstract && !t.ContainsGenericParameters && typeof(Behaviour).IsAssignableFrom(t))
            .ToDictionary(t => t.FullName!);
    }

    public Type? Find(string name) =>
        Types.GetValueOrDefault(name) ?? Types.Values.FirstOrDefault(t => t.Name == name);

    [MethodImpl(MethodImplOptions.NoInlining)]
    public void Unload() => _context.Unload();

    private sealed class Context() : AssemblyLoadContext("OpenCry scripts", isCollectible: true)
    {
        public string? Directory;

        protected override Assembly? Load(AssemblyName name)
        {
            // Engine-side assemblies must be shared, or a script's base class would be a different type.
            var shared = Path.Combine(ScriptRuntime.RuntimeDirectory, name.Name + ".dll");
            if (File.Exists(shared)) return GetLoadContext(typeof(ScriptRuntime).Assembly)!.LoadFromAssemblyName(name);
            var local = Directory is null ? null : Path.Combine(Directory, name.Name + ".dll");
            if (!File.Exists(local)) return null;
            using var stream = new MemoryStream(File.ReadAllBytes(local));
            return LoadFromStream(stream);
        }
    }
}
