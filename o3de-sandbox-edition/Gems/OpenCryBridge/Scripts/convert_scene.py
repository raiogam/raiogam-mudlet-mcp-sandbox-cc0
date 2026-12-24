#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0 OR MIT
"""Convert an s&box .scene or .prefab source file into an O3DE .prefab.

    python3 Scripts/convert_scene.py start.scene Start.prefab

Kept: the object tree, names, transforms, and your own C# components with their simple values.
Built-in s&box components have no direct match here. They are listed in <output>.report.json with
their original data, so nothing is lost silently. Only convert content that you may use.
"""
import argparse
import hashlib
import json
import math
import sys
from pathlib import Path

INCH = 0.0254
TRANSFORM = "{27F1E1A1-8D9D-4C3B-BD3A-AFB9762449C0} TransformComponent"
EDITOR_COMPONENTS = (
    "EditorDisabledCompositionComponent", "EditorEntityIconComponent", "EditorEntitySortComponent",
    "EditorInspectorComponent", "EditorLockComponent", "EditorOnlyEntityComponent",
    "EditorPendingCompositionComponent", "EditorVisibilityComponent",
)
BOOKKEEPING = {"Flags", "OnComponentDestroy", "OnComponentDisabled", "OnComponentEnabled",
               "OnComponentFixedUpdate", "OnComponentStart", "OnComponentUpdate"}


def stable_id(*parts) -> int:
    """The same input always gives the same 63-bit id, so converting twice makes no spurious changes."""
    return int.from_bytes(hashlib.sha256("/".join(parts).encode()).digest()[:8], "big") >> 1 or 1


def floats(text, default):
    values = [float(v) for v in text.split(",")] if isinstance(text, str) and text else list(default)
    return values if len(values) == len(default) and all(map(math.isfinite, values)) else list(default)


def position(v):
    """Inches, X forward, Y left -> metres, Y forward, X right."""
    return [-v[1] * INCH, v[0] * INCH, v[2] * INCH]


def euler_degrees(q):
    """Quaternion (already in O3DE axes) to the X, Y, Z degrees O3DE stores: R = Rx * Ry * Rz."""
    x, y, z, w = q
    n = math.sqrt(x * x + y * y + z * z + w * w) or 1.0
    x, y, z, w = x / n, y / n, z / n, w / n
    sin_y = max(-1.0, min(1.0, 2 * (x * z + w * y)))
    if abs(sin_y) > 0.999999:  # looking straight along X: only the sum of the other two is defined
        return [math.degrees(math.atan2(2 * (y * z + w * x), 1 - 2 * (x * x + z * z))), math.copysign(90.0, sin_y), 0.0]
    return [
        math.degrees(math.atan2(2 * (w * x - y * z), 1 - 2 * (x * x + y * y))),
        math.degrees(math.asin(sin_y)),
        math.degrees(math.atan2(2 * (w * z - x * y), 1 - 2 * (y * y + z * z))),
    ]


class Converter:
    def __init__(self, script_type: str):
        self.script_type = script_type
        self.entities = {}
        self.unmapped = []

    @staticmethod
    def entity_key(guid):
        return f"Entity_[{stable_id('entity', guid)}]"

    def components(self, key, parent, transform=None, children=()):
        result = {}

        def add(type_name, **fields):
            number = stable_id(key, type_name, str(len(result)))
            result[f"Component_[{number}]"] = {"$type": type_name, "Id": number, **fields}

        for name in EDITOR_COMPONENTS:
            add(name, **({"Child Entity Order": list(children)} if name == "EditorEntitySortComponent" and children else {}))
        add(TRANSFORM, **{"Parent Entity": parent}, **({"Transform Data": transform} if transform else {}))
        return result, add

    def convert(self, obj, parent, path):
        name = obj.get("Name") or "Object"
        path = f"{path}/{name}"
        guid = obj.get("__guid") or path
        key = self.entity_key(guid)
        if key in self.entities:
            key = self.entity_key(f"{guid}#{len(self.entities)}")

        rotation = floats(obj.get("Rotation"), (0, 0, 0, 1))
        scale = floats(obj.get("Scale"), (1, 1, 1))
        transform = {
            "Translate": position(floats(obj.get("Position"), (0, 0, 0))),
            "Rotate": euler_degrees([-rotation[1], rotation[0], rotation[2], rotation[3]]),
            "UniformScale": sum(scale) / 3,
        }
        if max(scale) - min(scale) > 1e-4:
            self.note(path, "non-uniform scale averaged", scale)
        if obj.get("__Prefab"):
            self.note(path, "nested prefab instance", obj["__Prefab"])
        if obj.get("Enabled") is False:
            self.note(path, "object was disabled", None)

        self.entities[key] = None  # keep parents ahead of children
        children = [self.convert(child, key, path) for child in obj.get("Children") or []]
        components, add = self.components(key, parent, transform, children)
        for component in obj.get("Components") or []:
            kind = component.get("__type", "")
            if not kind or kind.startswith(("Sandbox.", "Editor.")):
                self.note(path, f"component {kind or 'without a type'}", component)
                continue
            values = {}
            for field, value in component.items():
                if field.startswith("__") or field in BOOKKEEPING or value is None:
                    continue
                if isinstance(value, (str, int, float, bool)):
                    values[field] = str(value).lower() if isinstance(value, bool) else str(value)
                else:
                    self.note(path, f"{kind}.{field}", value)
            # The Editor stores runtime-only components inside this wrapper.
            add("GenericComponentWrapper", m_template={"$type": self.script_type, "Class": kind, "Properties": values})
        self.entities[key] = {"Id": key, "Name": name, "Components": components}
        return key

    def note(self, path, what, data):
        self.unmapped.append({"object": path, "what": what, "data": data})


def script_type() -> str:
    text = (Path(__file__).resolve().parent.parent / "Code/Include/OpenCryBridge/OpenCryBridgeTypeIds.h").read_text()
    return text.split('CSharpScriptComponentTypeId = "')[1].split('"')[0] + " CSharpScriptComponent"


def convert(data: dict, name: str):
    roots = data["GameObjects"] or [] if "GameObjects" in data else [data["RootObject"]] if "RootObject" in data else None
    if roots is None:
        raise ValueError("not an s&box scene or prefab: it has neither GameObjects nor RootObject")
    converter = Converter(script_type())
    container = f"Entity_[{stable_id('container', data.get('__guid') or name)}]"
    children = [converter.convert(root, container, "") for root in roots]
    components, add = converter.components(container, "", children=children)
    add("EditorPrefabComponent")
    prefab = {
        "ContainerEntity": {"Id": container, "Name": name, "Components": components},
        "Entities": converter.entities,
    }
    return prefab, converter.unmapped


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("source", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    if args.output.exists():
        sys.exit(f"{args.output} already exists.")
    try:
        prefab, unmapped = convert(json.loads(args.source.read_text(encoding="utf-8-sig")), args.output.stem)
    except ValueError as error:
        sys.exit(f"{args.source}: {error}")
    args.output.write_text(json.dumps(prefab, indent=4))
    report = args.output.with_suffix(".report.json")
    report.write_text(json.dumps(unmapped, indent=2))
    print(f"{len(prefab['Entities'])} entities written. {len(unmapped)} items need attention: {report}")


if __name__ == "__main__":
    main()
