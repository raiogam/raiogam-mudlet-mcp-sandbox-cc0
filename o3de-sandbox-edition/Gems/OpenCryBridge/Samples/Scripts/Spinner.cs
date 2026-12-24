// SPDX-License-Identifier: Apache-2.0 OR MIT

/// <summary>Turns at a steady rate.</summary>
public sealed class Spinner : Component
{
    [Property] public float Speed { get; set; } = 90f;

    protected override void OnUpdate() => WorldRotation *= Rotation.FromYaw(Speed * Time.Delta);
}
