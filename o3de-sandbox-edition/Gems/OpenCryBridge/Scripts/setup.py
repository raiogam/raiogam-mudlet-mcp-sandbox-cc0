#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0 OR MIT
"""Prepare the Gem: fetch the s&box libraries, build the C# side, and add the Gem to a project.

    python3 Scripts/setup.py                                   # C# with the s&box libraries
    python3 Scripts/setup.py --without-sbox                    # C# only, nothing is fetched from s&box
    python3 Scripts/setup.py --engine ~/o3de --project ~/Game  # also register and enable the Gem
"""
import argparse
import os
import shutil
import subprocess
import sys
from pathlib import Path

GEM = Path(__file__).resolve().parent.parent
RUNTIME = GEM / "Managed" / "bin" / "runtime"


def run(*args):
    print("+", *args)
    subprocess.run([str(a) for a in args], check=True)


def build_managed(with_sbox: bool):
    projects = ["OpenCry.Managed"] + (["OpenCry.Sandbox"] if with_sbox else [])
    shutil.rmtree(RUNTIME, ignore_errors=True)
    RUNTIME.mkdir(parents=True)
    # The later project adds files. Files from OpenCry.Managed, which owns the runtime config, win.
    for name in projects:
        run("dotnet", "build", GEM / "Managed" / name, "-c", "Release", "-v", "q", "-nologo", "-clp:ErrorsOnly")
        output = GEM / "Managed" / name / "bin" / "Release" / "net10.0"
        for item in output.rglob("*"):
            target = RUNTIME / item.relative_to(output)
            if item.is_file() and not target.exists() and (name == "OpenCry.Managed" or item.suffix in (".dll", ".pdb")):
                target.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy(item, target)


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--without-sbox", action="store_true")
    parser.add_argument("--sbox-source", type=Path, help="existing sbox-public checkout to use instead of cloning")
    parser.add_argument("--engine", type=Path, help="O3DE engine folder")
    parser.add_argument("--project", type=Path, help="O3DE project folder")
    args = parser.parse_args()

    if not shutil.which("dotnet"):
        sys.exit("The .NET SDK (10 or newer) is not installed. On Ubuntu: sudo apt install dotnet-sdk-10.0")
    if bool(args.engine) != bool(args.project):
        parser.error("--engine and --project go together")

    if not args.without_sbox:
        source = ["--source", args.sbox_source] if args.sbox_source else []
        run(sys.executable, GEM / "Scripts" / "import_sbox.py", *source)
    build_managed(not args.without_sbox)

    if args.engine:
        cli = args.engine / "scripts" / ("o3de.bat" if os.name == "nt" else "o3de.sh")
        run(cli, "register", "--gem-path", GEM)
        run(cli, "enable-gem", "--gem-name", "OpenCryBridge", "--project-path", args.project)
        scripts = args.project / "Scripts" / "CSharp"
        if not args.without_sbox and not scripts.exists():
            shutil.copytree(GEM / "Samples" / "Scripts", scripts)
            print(f"Sample scripts are in {scripts}")
    print("Done. Build your O3DE project, then add a 'C# Script' component to an entity.")


if __name__ == "__main__":
    main()
