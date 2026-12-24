# SPDX-License-Identifier: Apache-2.0 OR MIT
import math
import sys
import unittest
from pathlib import Path

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "Scripts"))
import convert_scene  # noqa: E402


def multiply(a, b):
    ax, ay, az, aw = a
    bx, by, bz, bw = b
    return (aw * bx + ax * bw + ay * bz - az * by, aw * by - ax * bz + ay * bw + az * bx,
            aw * bz + ax * by - ay * bx + az * bw, aw * bw - ax * bx - ay * by - az * bz)


def from_euler(degrees):
    """X, then Y, then Z, the order O3DE uses for "Rotate"."""
    half = [math.radians(d) / 2 for d in degrees]
    x, y, z = [tuple(math.sin(h) if i == axis else 0.0 for i in range(3)) + (math.cos(h),) for axis, h in enumerate(half)]
    return multiply(multiply(x, y), z)


SCENE = {
    "GameObjects": [{
        "__guid": "a", "Name": "Door", "Position": "100,0,0", "Rotation": "0,0,0.70710678,0.70710678", "Scale": "1,1,4",
        "Components": [
            {"__type": "Door", "__guid": "c", "OpenAngle": 90, "Locked": True, "OnComponentStart": None, "Sounds": ["x"]},
            {"__type": "Sandbox.ModelRenderer", "Model": "door.vmdl"},
        ],
        "Children": [{"__guid": "b", "Name": "Handle", "Position": "0,10,0"}],
    }]
}


def component(entity, type_name):
    return next(c for c in entity["Components"].values() if c["$type"].endswith(type_name))


class ConvertScene(unittest.TestCase):
    def test_rotations_survive(self):
        for q in [(0, 0, 0, 1), (0.1, -0.2, 0.3, 0.9), (0.5, 0.5, -0.5, 0.5), (0, 0.70710678, 0, 0.70710678), (0.3, 0.6, 0.1, -0.7), (0, 0, 1, 0)]:
            size = math.sqrt(sum(v * v for v in q))
            back = from_euler(convert_scene.euler_degrees(q))
            self.assertAlmostEqual(abs(sum(a * b / size for a, b in zip(q, back))), 1, places=5, msg=q)

    def test_scene(self):
        prefab, unmapped = convert_scene.convert(SCENE, "Level")
        door, handle = prefab["Entities"].values()
        self.assertEqual((door["Name"], handle["Name"]), ("Door", "Handle"))
        placed = component(door, "TransformComponent")
        for got, want in zip(placed["Transform Data"]["Translate"], (0, 2.54, 0)):
            self.assertAlmostEqual(got, want)
        self.assertAlmostEqual(placed["Transform Data"]["Rotate"][2], 90, places=3)
        self.assertEqual(placed["Parent Entity"], prefab["ContainerEntity"]["Id"])
        self.assertEqual(component(handle, "TransformComponent")["Parent Entity"], door["Id"])
        self.assertEqual(component(door, "EditorEntitySortComponent")["Child Entity Order"], [handle["Id"]])
        script = component(door, "GenericComponentWrapper")["m_template"]
        self.assertEqual((script["Class"], script["Properties"]), ("Door", {"OpenAngle": "90", "Locked": "true"}))
        self.assertEqual([u["what"] for u in unmapped],
                         ["non-uniform scale averaged", "Door.Sounds", "component Sandbox.ModelRenderer"])
        self.assertEqual(prefab, convert_scene.convert(SCENE, "Level")[0], "conversion must be repeatable")

    def test_empty_scene(self):
        self.assertEqual(convert_scene.convert({"GameObjects": None}, "x")[0]["Entities"], {})

    def test_rejects_other_json(self):
        with self.assertRaises(ValueError):
            convert_scene.convert({"x": 1}, "x")


if __name__ == "__main__":
    unittest.main()
