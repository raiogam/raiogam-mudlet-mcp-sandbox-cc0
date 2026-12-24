// SPDX-License-Identifier: Apache-2.0 OR MIT
// Copy this folder to <project>/Scripts/CSharp. Edit it while the game runs to see it reload.

/// <summary>Swings open around its own Z axis when the player presses "use" nearby.</summary>
public sealed class Door : Component
{
    [Property] public float OpenAngle { get; set; } = 90f;
    [Property] public float DegreesPerSecond { get; set; } = 120f;
    [Property] public float ReachInches { get; set; } = 100f;
    [Property] public string PlayerName { get; set; } = "Player";

    private Rotation _closed;
    private float _angle;
    private bool _open;
    private bool _wasPressed;

    protected override void OnStart() => _closed = LocalRotation;

    protected override void OnUpdate()
    {
        var pressed = Input.Down("use");
        if (pressed && !_wasPressed && PlayerIsNear()) _open = !_open;
        _wasPressed = pressed;

        var target = _open ? OpenAngle : 0f;
        if (_angle == target) return;
        var step = DegreesPerSecond * Time.Delta;
        _angle = Math.Abs(target - _angle) <= step ? target : _angle + Math.Sign(target - _angle) * step;
        LocalRotation = _closed * Rotation.FromYaw(_angle);
    }

    private bool PlayerIsNear()
    {
        var player = GameObject.Find(PlayerName);
        return player.IsValid && player.WorldPosition.Distance(WorldPosition) <= ReachInches;
    }
}
