// SPDX-License-Identifier: Apache-2.0 OR MIT
namespace OpenCry;

/// <summary>Makes a field or property editable in the O3DE Inspector.</summary>
[AttributeUsage(AttributeTargets.Field | AttributeTargets.Property)]
public sealed class ExposedAttribute : Attribute;

/// <summary>Base class for C# scripts attached to an O3DE entity.</summary>
public abstract class Behaviour
{
    internal ulong InstanceId;
    internal bool Started;
    internal bool Active;
    internal bool Faulted;

    public Entity Entity { get; internal set; }

    /// <summary>False after the script or its entity was destroyed.</summary>
    public bool IsAlive => InstanceId != 0;

    public bool Enabled
    {
        get => Active;
        set => ScriptRuntime.SetEnabled(InstanceId, value);
    }

    /// <summary>Runs once, right after properties are set.</summary>
    protected internal virtual void OnAwake() { }
    protected internal virtual void OnEnabled() { }
    /// <summary>Runs once, before the first update.</summary>
    protected internal virtual void OnStart() { }
    protected internal virtual void OnUpdate() { }
    /// <summary>Runs once per physics step.</summary>
    protected internal virtual void OnFixedUpdate() { }
    protected internal virtual void OnDisabled() { }
    protected internal virtual void OnDestroy() { }
    /// <summary>Runs on the new instance after a code change was applied.</summary>
    protected internal virtual void OnReloaded() { }
}
