// SPDX-License-Identifier: Apache-2.0 OR MIT
using OpenCry;

namespace Sandbox;

/// <summary>
/// The only place where the two coordinate systems meet. Both are right-handed with Z up.
/// s&amp;box uses inches with X forward and Y left. O3DE uses metres with Y forward and X right.
/// </summary>
public static class Units
{
    public const float MetresPerInch = 0.0254f;

    public static System.Numerics.Vector3 DirectionToO3de(Vector3 v) => new(-v.y, v.x, v.z);
    public static Vector3 DirectionFromO3de(System.Numerics.Vector3 v) => new(v.Y, -v.X, v.Z);

    public static System.Numerics.Vector3 ToO3de(Vector3 v) => DirectionToO3de(v) * MetresPerInch;
    public static Vector3 FromO3de(System.Numerics.Vector3 v) => DirectionFromO3de(v / MetresPerInch);

    // The axis swap is itself a rotation, so a quaternion's axis moves like any direction.
    public static System.Numerics.Quaternion ToO3de(Rotation r) => new(-r.y, r.x, r.z, r.w);
    public static Rotation FromO3de(System.Numerics.Quaternion q) => new(q.Y, -q.X, q.Z, q.W);

    public static Transform FromO3de(in NativeTransform t) => new(FromO3de(t.Position), FromO3de(t.Rotation), t.Scale);

    public static NativeTransform ToO3de(in Transform t) => new()
    {
        Position = ToO3de(t.Position),
        Rotation = ToO3de(t.Rotation),
        // O3DE has one scale per entity. A non-uniform scale becomes its average.
        Scale = (t.Scale.x + t.Scale.y + t.Scale.z) / 3f,
    };
}
