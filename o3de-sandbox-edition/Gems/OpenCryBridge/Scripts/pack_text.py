#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0 OR MIT
"""Write the whole Gem as one text file that can be pasted anywhere and unpacks itself.

    python3 Scripts/pack_text.py OpenCryBridge.py
    python3 OpenCryBridge.py ~/o3de/Gems        # on the other machine
"""
import subprocess
import sys
from pathlib import Path

GEM = Path(__file__).resolve().parent.parent
HEAD = '''#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0 OR MIT
"""OpenCryBridge for Open 3D Engine, as one text file.

Save this text as OpenCryBridge.py and run:  python3 OpenCryBridge.py <folder>
It creates <folder>/OpenCryBridge. Then read README.md in there.
"""
import sys
from pathlib import Path

FILES = {}
'''
TAIL = '''
def main():
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    root = Path(sys.argv[1]).expanduser() / "OpenCryBridge"
    if root.exists():
        sys.exit(f"{root} already exists. Nothing was changed.")
    for name, text in FILES.items():
        path = root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(text[1:].encode("utf-8"))
    print(f"Wrote {len(FILES)} files to {root}")


main()
'''


def main():
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    listed = subprocess.run(["git", "ls-files", "-co", "--exclude-standard", "-z"], cwd=GEM, capture_output=True, check=True).stdout
    parts = [HEAD]
    for name in sorted(n for n in listed.decode().split("\0") if n):
        text = (GEM / name).read_bytes().decode("utf-8")
        # Readable raw text. Only the characters that would end the literal are treated specially.
        body = text.replace("\\", "\\\\").replace("'''", "\\'\\'\\'")
        if body.endswith("'"):
            body = body[:-1] + "\\'"
        parts.append(f"\nFILES[{name!r}] = '''\n{body}'''\n")
    Path(sys.argv[1]).write_bytes(("".join(parts) + TAIL).encode("utf-8"))


if __name__ == "__main__":
    main()
