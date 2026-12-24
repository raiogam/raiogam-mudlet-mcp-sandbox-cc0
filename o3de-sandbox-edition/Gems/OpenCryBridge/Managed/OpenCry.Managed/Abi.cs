// SPDX-License-Identifier: Apache-2.0 OR MIT
// Mirror of Code/Include/OpenCryBridge/BridgeAbi.h. Field order and types must match exactly.
using System.Numerics;
using System.Runtime.InteropServices;

namespace OpenCry;

[StructLayout(LayoutKind.Sequential)]
public struct NativeTransform
{
    public Vector3 Position;
    public Quaternion Rotation;
    public float Scale;
}

[StructLayout(LayoutKind.Sequential)]
internal struct NativeRayHit
{
    public ulong Entity;
    public Vector3 Position;
    public Vector3 Normal;
    public float Distance;
}

[StructLayout(LayoutKind.Sequential)]
internal unsafe struct HostApi
{
    public const uint CurrentVersion = 1;

    public uint Version;
    public uint Size;
    public void* Context;

    public delegate* unmanaged<void*, int, byte*, void> Log;
    public delegate* unmanaged<void*, byte*, int> ExecuteCommand;
    public delegate* unmanaged<void*, byte*, byte*, int, int> GetCVar;

    public delegate* unmanaged<void*, ulong, int> EntityExists;
    public delegate* unmanaged<void*, ulong, byte*, int, int> EntityName;
    public delegate* unmanaged<void*, byte*, ulong> EntityFind;
    public delegate* unmanaged<void*, ulong, ulong> EntityParent;

    public delegate* unmanaged<void*, ulong*, NativeTransform*, int, int> GetTransforms;
    public delegate* unmanaged<void*, ulong*, NativeTransform*, int, int> SetTransforms;

    public delegate* unmanaged<void*, Vector3, Vector3, float, ulong, NativeRayHit*, int> Raycast;
    public delegate* unmanaged<void*, ulong, Vector3*, int> GetVelocity;
    public delegate* unmanaged<void*, ulong, Vector3, int> SetVelocity;
    public delegate* unmanaged<void*, ulong, Vector3, int> ApplyImpulse;

    public delegate* unmanaged<void*, byte*, float> GetInput;
}

[StructLayout(LayoutKind.Sequential)]
internal unsafe struct ManagedApi
{
    public uint Version;
    public uint Size;

    public delegate* unmanaged<byte*, int> LoadScripts;
    public delegate* unmanaged<ulong, byte*, byte*, ulong> Create;
    public delegate* unmanaged<ulong, void> Destroy;
    public delegate* unmanaged<ulong, int, int> SetEnabled;
    public delegate* unmanaged<ulong, byte*, byte*, int> SetProperty;
    public delegate* unmanaged<ulong, byte*, byte*, int, int> GetProperty;
    public delegate* unmanaged<byte*, int, int> DescribeTypes;
    public delegate* unmanaged<double, float, void> Tick;
    public delegate* unmanaged<float, void> FixedTick;
    public delegate* unmanaged<void> Shutdown;
}
