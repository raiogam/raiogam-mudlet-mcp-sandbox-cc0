#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0 OR MIT
"""Install the libraries behind the headers in Headers/catalog.txt.

    python3 Scripts/install_headers.py --list                    # what is available, and from where
    python3 Scripts/install_headers.py png.h zlib.h --apt        # print the command for these
    python3 Scripts/install_headers.py --all --apt --run         # install every permissive library (sudo)
    python3 Scripts/install_headers.py png.h --vcpkg             # print a vcpkg.json (Windows, macOS, Linux)

GPL and AGPL libraries are left out unless you add --include-gpl. Closed SDKs are never installed.
"""
import argparse
import json
import subprocess
import sys

sys.dont_write_bytecode = True
from generate_headers import read_catalog  # noqa: E402


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("names", nargs="*", help="header names")
    parser.add_argument("--all", action="store_true")
    parser.add_argument("--list", action="store_true")
    parser.add_argument("--include-gpl", action="store_true")
    parser.add_argument("--apt", action="store_true")
    parser.add_argument("--vcpkg", action="store_true")
    parser.add_argument("--run", action="store_true", help="run the apt command instead of printing it")
    args = parser.parse_args()
    rows = read_catalog()

    if args.list:
        for r in rows:
            print(f"{r['kind']:7}{r['requested']:40}{r['license']:16}{r['vcpkg'] or r['apt']:24}{r['note']}")
        return
    if not (args.names or args.all) or args.apt == args.vcpkg:
        parser.error("give header names or --all, and one of --apt or --vcpkg")

    known = {name: r for r in rows for name in (r["header"], r["requested"]) if name}
    unknown = [n for n in args.names if n not in known]
    if unknown:
        sys.exit(f"Not in the catalog: {', '.join(unknown)}")
    chosen = rows if args.all else [known[n] for n in args.names]

    column, packages = "apt" if args.apt else "vcpkg", set()
    for r in chosen:
        if r["kind"] == "gpl" and not args.include_gpl:
            reason = f"{r['license']}: add --include-gpl if your project can accept that"
        elif r["kind"] not in ("open", "gpl", "posix", "none") or not r[column]:
            reason = r["note"] or ("part of the system" if r["kind"] in ("std", "posix", "win") else f"no {column} package")
        else:
            packages.add(r[column])
            continue
        if not args.all:
            print(f"skipped {r['requested']}: {reason}", file=sys.stderr)

    if args.vcpkg:
        print(json.dumps({"name": "opencrybridge-headers", "version": "0.1.0", "dependencies": sorted(packages)}, indent=2))
        return
    if not packages:
        return
    if not args.run:
        print("sudo apt-get install", *sorted(packages))
        return
    # Names differ between releases, so a missing package must not block the rest.
    have = {p for p in packages if subprocess.run(["apt-cache", "show", "--no-all-versions", p], capture_output=True).returncode == 0}
    for p in sorted(packages - have):
        print(f"not in this release: {p}", file=sys.stderr)
    subprocess.run(["sudo", "apt-get", "install", "-y", *sorted(have)], check=True)


if __name__ == "__main__":
    main()
