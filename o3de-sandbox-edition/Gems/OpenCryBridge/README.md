# OpenCryBridge

C# scripting with hot reload for Open 3D Engine, joined to the MIT-licensed s&box libraries.
O3DE owns the world. CryCommon, the CryEngine-derived layer that ships in O3DE, handles logging,
console commands and variables. Source 2, CryEngine itself and closed packages are not used.

## Install

You need O3DE, Python 3, Git, and the .NET 10 SDK or newer.

```bash
cp -r OpenCryBridge ~/o3de/Gems/          # or keep it anywhere
cd ~/o3de/Gems/OpenCryBridge
python3 Scripts/setup.py --engine ~/o3de --project ~/MyGame
```

Rebuild your project. In the Editor, add **C# Script** to an entity and set **Class** to `Door` or
`Spinner`. Scripts live in `<project>/Scripts/CSharp`. Save one while the game runs and it reloads,
keeping its state. If it does not compile, the old version keeps running and the error is logged.

```csharp
public sealed class Spinner : Component
{
    [Property] public float Speed { get; set; } = 90f;
    protected override void OnUpdate() => WorldRotation *= Rotation.FromYaw(Speed * Time.Delta);
}
```

Only want C#? `setup.py --without-sbox` fetches nothing from s&box. Scripts then derive from
`Behaviour`, mark members `[Exposed]`, and use O3DE units directly.

**Scripts are trusted code.** They run with the full rights of the game. Do not load scripts from
people you do not trust.

## What is inside

| Part | Where | State |
|---|---|---|
| C interface between engine and C# | `Code/Include/OpenCryBridge/BridgeAbi.h` | works |
| .NET host, no link-time dependency | `Code/Source/Host` | works |
| Logging, console, variables through CryCommon | `Code/Source/Cry` | compiled against O3DE headers |
| O3DE system component and C# Script component | `Code/Source/Clients` | compiled against O3DE headers |
| Lifecycle, properties, Roslyn builds, hot reload | `Managed/OpenCry.Managed` | works |
| s&box style `Component` and `GameObject`, unit conversion | `Managed/OpenCry.Sandbox` | works |
| Open stand-in for the closed ActionGraphs metadata | `Managed/OpenGraph.Metadata` | works; graphs do not run |
| s&box importer, pinned commit | `Scripts/import_sbox.py` | works |
| s&box scene and prefab converter | `Scripts/convert_scene.py` | works; not yet opened in the Editor |
| Header catalog, detection and installer | `Headers`, `Code/Include/OpenHeaders` | works |

"Works" means covered by the tests in `Tests`, which run the real .NET runtime against a small fake
world. **The Gem has not been built or run inside a full O3DE build yet.**

### s&box libraries

These 15 build without Source 2 and without ActionGraphs: System, Bind, Filesystem, Reflection,
Hotload, Layout, Navigation, Mounting, Projects, CodeUpgrader, Generator, Razor, Compiling,
Services.Public, and the Razor component contracts. System, Layout and Navigation can be used from
scripts now. The others are built and ready to connect.

`Sandbox.Reflection` is built without `NodeLibrary.cs`, the adapter for the closed graph runtime.
`Sandbox.Compiling` and `Sandbox.System` reference the MIT-licensed Sentry package. Nothing in this
Gem starts it, so no reports are sent.

### Not done

`Sandbox.Engine`, the editor, UI rendering and Borealis call the native Source 2 engine in hundreds of
files. Each call needs an O3DE replacement. Suggested order:

1. Build and run this Gem in O3DE. Fix what that shows.
2. Inspector: list classes and typed properties using `DescribeScripts`.
3. UI: `Sandbox.UI` on `Sandbox.Layout`, drawn by an Atom pass.
4. Audio, animation, and spawning prefabs from C#.
5. Networked properties over the Multiplayer Gem.
6. Borealis as an optional renderer.

## Header library

`Headers/catalog.txt` lists every header you may look for, with its real name, license and package.

```c
#include <OpenHeaders/StandardC.h>  /* all of ISO C */
#include <OpenHeaders/Posix.h>      /* all Unix headers present */
#include <OpenHeaders/WindowsApi.h> /* Windows headers, in a working order */
#include <OpenHeaders/Detect.h>
#if OPENHEADERS_HAS_PNG_H
#include <png.h>
#endif
```

```bash
python3 Scripts/install_headers.py --list
python3 Scripts/install_headers.py --all --apt --run   # Ubuntu and Debian
python3 Scripts/install_headers.py png.h --vcpkg       # any platform
```

Libraries come from package managers because a header is useless without its matching library. GPL
libraries are skipped unless you ask, since linking them affects the license of your game. Closed SDKs
are detected but never fetched. Names that are programs or protocols, such as Tor or IPFS, have a note
on how to reach them. License and package columns are a guide: check them before you ship.

## Tests

```bash
python3 Scripts/setup.py
cmake -B build && cmake --build build && ctest --test-dir build --output-on-failure
```

## License

Apache-2.0 or MIT, like O3DE. See `LICENSE.txt`.
