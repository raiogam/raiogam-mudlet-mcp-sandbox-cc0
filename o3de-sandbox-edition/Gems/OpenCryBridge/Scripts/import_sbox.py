#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0 OR MIT
"""Fetch the MIT-licensed s&box libraries and build them without Source 2.

The sources come from the official repository at a pinned commit and land in
External/sbox, which git ignores. Only the projects in PROJECTS are taken. Native
binaries, game content, and the closed ActionGraphs package are never fetched into
the result.

    python3 Scripts/import_sbox.py                 # clone, adapt, build
    python3 Scripts/import_sbox.py --source DIR    # use an existing checkout
    python3 Scripts/import_sbox.py --no-build
"""
import argparse
import hashlib
import json
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

UPSTREAM = "https://github.com/Facepunch/sbox-public"
COMMIT = "2f513945c3b74b7c268329a4bbd220e1c2edd93d"
GEM = Path(__file__).resolve().parent.parent
DEST = GEM / "External" / "sbox"

# Projects that build with no native engine, and what each one gives an O3DE project.
PROJECTS = {
    "Sandbox.System": "math, time, attributes, diagnostics, utilities",
    "Sandbox.Bind": "property binding",
    "Sandbox.Filesystem": "virtual file system and file watching",
    "Sandbox.Reflection": "type library",
    "Sandbox.Hotload": "object migration between assembly versions",
    "Sandbox.Layout": "flexbox and grid layout",
    "Sandbox.Navigation": "navigation mesh, path queries, crowds",
    "Sandbox.Mounting": "content mounting interfaces",
    "Sandbox.Projects": "project file model",
    "Sandbox.CodeUpgrader": "Roslyn analyzers that migrate old API use",
    "Sandbox.Generator": "source generators",
    "Sandbox.Razor": "Razor UI compiler",
    "Sandbox.Compiling": "runtime C# compilation",
    "Sandbox.Services.Public": "service data models",
    "Microsoft.AspNetCore.Components": "Razor component contracts",
}
# Individual source folders that an allowed project compiles in from its neighbours.
SHARED_SOURCES = ["Borealis.Slang/Surfaces"]
SHARED_FILES = ["Directory.Packages.props"]

TEXT_SUFFIXES = {
    ".cs", ".csproj", ".props", ".targets", ".md", ".txt", ".json", ".razor", ".resx",
    ".editorconfig", ".shipped", ".unshipped", ".xml", ".scss",
}
CLOSED_PACKAGES = re.compile(r'^.*PackageReference Include="Facepunch\.[^"]*".*$\r?\n?', re.M)
METADATA_REF = "$(OpenCryGem)/Managed/OpenGraph.Metadata/OpenGraph.Metadata.csproj"


def run(*args, cwd=None):
    subprocess.run([str(a) for a in args], cwd=cwd, check=True)


def fetch(into: Path):
    run("git", "init", "-q", into)
    run("git", "remote", "add", "origin", UPSTREAM, cwd=into)
    paths = [f"/engine/{p}/" for p in PROJECTS]
    paths += [f"/engine/{p}/" for p in SHARED_SOURCES]
    paths += [f"/engine/{p}" for p in SHARED_FILES]
    paths += ["/LICENSE.md", "/game/thirdpartylegalnotices/"]
    run("git", "sparse-checkout", "set", "--no-cone", *paths, cwd=into)
    run("git", "fetch", "-q", "--depth", "1", "--filter=blob:none", "origin", COMMIT, cwd=into)
    run("git", "checkout", "-q", "FETCH_HEAD", cwd=into)


def copy_text(src: Path, dst: Path, manifest: dict, skipped: list, root: Path):
    for path in sorted(src.rglob("*")) if src.is_dir() else [src]:
        parts = path.relative_to(root).parts
        if not path.is_file() or path.is_symlink() or {"bin", "obj"} & set(parts):
            continue
        rel = "/".join(parts)
        data = path.read_bytes()
        named = path.name == ".editorconfig"
        if b"\0" in data or not (named or path.suffix.lower() in TEXT_SUFFIXES):
            skipped.append(rel)
            continue
        target = dst / Path(*parts)
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(data)
        manifest[rel] = hashlib.sha256(data).hexdigest()


def adapt(engine: Path, framework: str):
    """Retarget project files and cut the closed dependency. No .cs file is edited."""
    for name in PROJECTS:
        project = engine / name / f"{name}.csproj"
        text = project.read_text(encoding="utf-8-sig")
        uses_graphs = "Facepunch.ActionGraphs" in text
        text = CLOSED_PACKAGES.sub("", text)
        text = re.sub(r"net11\.0", framework, text)
        text = re.sub(r"<LangVersion>(latest|15)</LangVersion>", "<LangVersion>preview</LangVersion>", text)
        # Compiler warnings differ between SDK versions, so they must not stop the import.
        text = re.sub(r"<TreatWarningsAsErrors>\s*true\s*</TreatWarningsAsErrors>", "", text, flags=re.I)
        # The interop code generator is a separate tool; these projects do not need its output.
        text = re.sub(r'^.*<Import Project="[^"]*CodeGen\.Targets"\s*/>.*$\r?\n?', "", text, flags=re.M)
        # Keep every output inside the project folder.
        text = re.sub(r"<OutputPath>[^<]*</OutputPath>", "", text)
        extra = ""
        if uses_graphs:
            extra += f'    <ProjectReference Include="{METADATA_REF}" />\n'
        if name == "Sandbox.Reflection":
            # The adapter for the closed graph runtime. Script Canvas fills that role here.
            extra += '    <Compile Remove="TypeLibrary/NodeLibrary.cs" />\n'
        if extra:
            head, tail = text.rsplit("</Project>", 1)
            text = f"{head}  <ItemGroup>\n{extra}  </ItemGroup>\n</Project>{tail}"
        project.write_text(text, encoding="utf-8")
    (engine / "Directory.Build.props").write_text(
        "<Project>\n  <PropertyGroup>\n"
        "    <OpenCryGem>$([MSBuild]::NormalizeDirectory('$(MSBuildThisFileDirectory)../../..'))</OpenCryGem>\n"
        "  </PropertyGroup>\n</Project>\n"
    )


def build(engine: Path) -> dict:
    solution = engine / "Imported.proj"
    refs = "".join(f'    <P Include="{n}/{n}.csproj" />\n' for n in PROJECTS)
    solution.write_text(
        f"<Project>\n  <ItemGroup>\n{refs}  </ItemGroup>\n"
        '  <Target Name="Restore"><MSBuild Projects="@(P)" Targets="Restore" /></Target>\n'
        '  <Target Name="Build"><MSBuild Projects="@(P)" Targets="Build" BuildInParallel="true"'
        ' Properties="Configuration=Release" ContinueOnError="true" /></Target>\n</Project>\n'
    )
    run("dotnet", "msbuild", solution, "-t:Restore", "-v:q", "-nologo")
    result = subprocess.run(
        ["dotnet", "msbuild", str(solution), "-t:Build", "-v:q", "-nologo", "-m"],
        capture_output=True, text=True,
    )
    log = engine / "build.log"
    log.write_text(result.stdout + result.stderr)
    failed = {}
    for line in log.read_text().splitlines():
        found = re.search(r"error (\w+): (.*?) \[.*?([\w.]+)\.csproj", line)
        if found:
            failed.setdefault(found[3], f"{found[1]}: {found[2]}")
    for name in PROJECTS:
        # MSBuild skips a project silently when something it depends on failed.
        if name not in failed and not list((engine / name / "bin").rglob(f"{name}.dll")):
            failed[name] = f"no output, see {log}"
    return failed


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--source", type=Path, help="existing sbox-public checkout")
    parser.add_argument("--framework", default="net10.0", help="target framework (default: net10.0)")
    parser.add_argument("--no-build", action="store_true")
    args = parser.parse_args()

    with tempfile.TemporaryDirectory() as tmp:
        source = args.source.resolve() if args.source else Path(tmp) / "sbox"
        if not args.source:
            print(f"Fetching {UPSTREAM} at {COMMIT[:12]}")
            fetch(source)
        license_text = (source / "LICENSE.md").read_text(encoding="utf-8")
        if "Permission is hereby granted, free of charge" not in license_text:
            sys.exit("LICENSE.md is not the expected MIT text. Review it before importing.")
        commit = subprocess.run(["git", "rev-parse", "HEAD"], cwd=source, capture_output=True, text=True).stdout.strip()

        if DEST.exists():
            if not (DEST / "IMPORT.json").exists():
                sys.exit(f"{DEST} exists and was not made by this script. Move it first.")
            shutil.rmtree(DEST)
        engine = DEST / "engine"
        manifest, skipped = {}, []
        for item in [*PROJECTS, *SHARED_SOURCES, *SHARED_FILES]:
            copy_text(source / "engine" / item, engine, manifest, skipped, source / "engine")
        shutil.copy(source / "LICENSE.md", DEST / "LICENSE.md")
        notices = source / "game" / "thirdpartylegalnotices"
        shutil.copytree(notices, DEST / "thirdpartylegalnotices")

    record = {
        "upstream": UPSTREAM, "commit": commit, "license": "MIT", "framework": args.framework,
        "projects": PROJECTS, "skipped_non_text": skipped, "original_sha256": manifest,
    }
    (DEST / "IMPORT.json").write_text(json.dumps(record, indent=1))
    adapt(engine, args.framework)
    print(f"Imported {len(manifest)} text files, skipped {len(skipped)} others")
    if args.no_build:
        return
    failed = build(engine)
    for name in PROJECTS:
        print(f"  {'FAILED' if name in failed else 'ok':7}{name}" + (f"  {failed[name]}" if name in failed else ""))
    if failed:
        sys.exit(1)


if __name__ == "__main__":
    main()
