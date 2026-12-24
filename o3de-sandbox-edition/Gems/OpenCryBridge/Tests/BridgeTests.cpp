// SPDX-License-Identifier: Apache-2.0 OR MIT
// Runs the real .NET runtime against a small fake world. No O3DE needed.
// Usage: BridgeTests <runtime directory> <sample scripts directory>
#include "../Code/Source/Host/DotNetHost.h"

#include <chrono>
#include <cmath>
#include <cstdio>
#include <algorithm>
#include <cstring>
#include <fstream>
#include <functional>
#include <map>
#include <string>
#include <thread>
#include <vector>

namespace fs = std::filesystem;
using OpenCryBridge::DotNetHost;

static int g_failures = 0;
#define CHECK(condition) \
    do { if (!(condition)) { ++g_failures; std::printf("FAIL line %d: %s\n", __LINE__, #condition); } } while (0)

struct World
{
    struct Item { std::string name; OcbTransform transform; OcbVec3 velocity{}; OcbEntity parent = 0; };
    std::map<OcbEntity, Item> items;
    std::map<std::string, float> input;
    std::vector<std::string> errors, infos;
    int transformCalls = 0;
};
static World& W(void* context) { return *static_cast<World*>(context); }

static int32_t CopyOut(const std::string& text, char* buffer, int32_t capacity)
{
    if (buffer && capacity > 0)
    {
        const size_t count = std::min<size_t>(text.size(), capacity - 1);
        std::memcpy(buffer, text.data(), count);
        buffer[count] = 0;
    }
    return static_cast<int32_t>(text.size());
}

static OcbHostApi MakeHost(World& world)
{
    OcbHostApi api{};
    api.version = OCB_ABI_VERSION;
    api.size = sizeof(api);
    api.context = &world;
    api.log = [](void* c, int32_t level, const char* text) { (level == OCB_LOG_ERROR ? W(c).errors : W(c).infos).push_back(text); };
    api.execute_command = [](void*, const char*) { return 1; };
    api.get_cvar = [](void*, const char* name, char* b, int32_t n) { return std::string(name) == "long" ? CopyOut(std::string(1000, 'x'), b, n) : -1; };
    api.entity_exists = [](void* c, OcbEntity e) { return static_cast<int32_t>(W(c).items.count(e)); };
    api.entity_name = [](void* c, OcbEntity e, char* b, int32_t n) { auto i = W(c).items.find(e); return i == W(c).items.end() ? -1 : CopyOut(i->second.name, b, n); };
    api.entity_find = [](void* c, const char* name) -> OcbEntity { for (auto& [id, item] : W(c).items) if (item.name == name) return id; return 0; };
    api.entity_parent = [](void* c, OcbEntity e) -> OcbEntity { auto i = W(c).items.find(e); return i == W(c).items.end() ? 0 : i->second.parent; };
    api.get_transforms = [](void* c, const OcbEntity* e, OcbTransform* out, int32_t n) {
        ++W(c).transformCalls; int32_t done = 0;
        for (int32_t k = 0; k < n; ++k) if (auto i = W(c).items.find(e[k]); i != W(c).items.end()) { out[k] = i->second.transform; ++done; }
        return done; };
    api.set_transforms = [](void* c, const OcbEntity* e, const OcbTransform* in, int32_t n) {
        int32_t done = 0;
        for (int32_t k = 0; k < n; ++k) if (auto i = W(c).items.find(e[k]); i != W(c).items.end()) { i->second.transform = in[k]; ++done; }
        return done; };
    api.raycast = [](void*, OcbVec3 s, OcbVec3 d, float distance, OcbEntity ignore, OcbRayHit* hit) {
        *hit = { ignore + 1, { s.x + d.x * 2, s.y + d.y * 2, s.z + d.z * 2 }, { -d.x, -d.y, -d.z }, 2.0f };
        return distance > 2.0f ? 1 : 0; };
    api.get_velocity = [](void* c, OcbEntity e, OcbVec3* v) { *v = W(c).items[e].velocity; return 1; };
    api.set_velocity = [](void* c, OcbEntity e, OcbVec3 v) { W(c).items[e].velocity = v; return 1; };
    api.apply_impulse = [](void*, OcbEntity, OcbVec3) { return 1; };
    api.get_input = [](void* c, const char* name) { return W(c).input[name]; };
    return api;
}

static void Write(const fs::path& file, const std::string& text) { std::ofstream(file, std::ios::binary) << text; }

static std::string Property(const OcbManagedApi& api, OcbInstance id, const char* name)
{
    char buffer[256] = "";
    return api.get_property(id, name, buffer, sizeof(buffer)) < 0 ? "<none>" : buffer;
}

static bool TickUntil(const OcbManagedApi& api, const std::function<bool()>& done)
{
    const auto limit = std::chrono::steady_clock::now() + std::chrono::seconds(20);
    while (std::chrono::steady_clock::now() < limit)
    {
        api.tick(0, 0);
        if (done()) return true;
        std::this_thread::sleep_for(std::chrono::milliseconds(20));
    }
    return false;
}

static const char* ProbeV1 = R"(
public enum Mode { Slow, Fast }
public class Probe : Component
{
    [Property] public int Version { get; set; } = 1;
    [Property] public int Awakes, Starts, Updates, Fixed, Reloads, Disables;
    [Property] public Vector3 Offset { get; set; }
    [Property] public Mode Mode { get; set; }
    [Property] public string Text { get; set; } = "";
    [Property] public bool Boom { get; set; }
    [Property] public string Result { get; set; } = "";
    private Probe _friend;
    private List<Probe> _old = new();
    protected override void OnAwake() { Awakes++; _old.Add(this); }
    protected override void OnStart() { Starts++; }
    protected override void OnUpdate()
    {
        Updates++;
        _friend = GameObject.Find("Friend").GetComponent<Probe>();
        if (Boom) throw new Exception("boom");
        if (Text == "move") { WorldPosition = new Vector3(100, 0, 0); WorldRotation = Rotation.FromYaw(90); Text = ""; }
        if (Text == "trace") { var hit = Trace(0, new Vector3(1000, 0, 0)); Result = $"{hit?.Position.x:0.0} {hit?.Normal.x:0}"; Text = ""; }
        if (Text == "cvar") { Result = (OpenCry.Engine.GetCVar("long")?.Length ?? -1) + " " + (OpenCry.Engine.GetCVar("none") == null); Text = ""; }
        if (Text == "velocity") { Velocity = new Vector3(100, 0, 0); Text = ""; }
        if (Text == "destroyfriend") { Result = _friend == null ? "null" : "found"; Text = ""; }
    }
    protected override void OnFixedUpdate() { Fixed++; Result = Time.Delta.ToString("0.000"); }
    protected override void OnDisabled() { Disables++; }
    protected override void OnReloaded() { Reloads++; Result = _friend == null ? "lost" : "friend v" + _friend.Code; }
    public int Code => 1;
}
)";

static std::string Replace(std::string text, const std::string& from, const std::string& to)
{
    const size_t at = text.find(from);
    return at == std::string::npos ? text : text.replace(at, from.size(), to);
}

int main(int argc, char** argv)
{
    if (argc != 3) return 2;
    World world;
    world.items[1] = { "Main", { {}, 0, 0, 0, 1, 1 } };
    world.items[2] = { "Friend", { {}, 0, 0, 0, 1, 1 } };

    DotNetHost missing;
    CHECK(!missing.Start("/nonexistent", MakeHost(world)));
    CHECK(!missing.Error().empty());

    OcbHostApi wrong = MakeHost(world);
    wrong.version = 99;
    DotNetHost mismatched;
    CHECK(!mismatched.Start(argv[1], wrong));
    CHECK(mismatched.Error().find("different versions") != std::string::npos);

    DotNetHost host;
    if (!host.Start(argv[1], MakeHost(world))) { std::printf("FAIL start: %s\n", host.Error().c_str()); return 1; }
    const OcbManagedApi& api = host.Api();

    const fs::path scripts = fs::temp_directory_path() / ("ocb_" + std::to_string(std::chrono::steady_clock::now().time_since_epoch().count()));
    fs::create_directories(scripts);
    Write(scripts / "Probe.cs", ProbeV1);
    CHECK(api.load_scripts(scripts.string().c_str()) == 1);
    for (auto& error : world.errors) std::printf("  log: %s\n", error.c_str());

    // Unknown types and bad values are reported, not fatal.
    world.errors.clear();
    CHECK(api.create(1, "Nope", nullptr) == 0);
    CHECK(world.errors.size() == 1);

    // Lifecycle and properties.
    const OcbInstance a = api.create(1, "Probe", R"({"Offset":"1,2.5,3","Mode":"Fast","Text":"caf\u00e9"})");
    const OcbInstance b = api.create(2, "Probe", nullptr);
    CHECK(a && b && a != b);
    CHECK(Property(api, a, "Offset") == "1,2.5,3");
    CHECK(Property(api, a, "Mode") == "Fast");
    CHECK(Property(api, a, "Text") == "caf\xc3\xa9");
    CHECK(Property(api, a, "Awakes") == "1");
    CHECK(Property(api, a, "Starts") == "0");
    api.tick(1.0, 0.5f);
    api.tick(1.5, 0.5f);
    CHECK(Property(api, a, "Starts") == "1");
    CHECK(Property(api, a, "Updates") == "2");
    api.fixed_tick(0.02f);
    CHECK(Property(api, a, "Fixed") == "1");
    CHECK(Property(api, a, "Result") == "0.020");
    CHECK(api.set_property(a, "Version", "abc") == 0);
    CHECK(api.set_property(a, "Missing", "1") == 0);
    CHECK(api.set_property(999, "Version", "1") == 0);

    // Units: 100 inches forward is 2.54 m along O3DE Y. A yaw of 90 degrees stays about Z.
    api.set_property(a, "Text", "move");
    api.tick(2, 0.5f);
    const OcbTransform moved = world.items[1].transform;
    CHECK(std::fabs(moved.position.y - 2.54f) < 1e-4f && std::fabs(moved.position.x) < 1e-4f);
    CHECK(std::fabs(moved.qz - 0.70710678f) < 1e-4f && std::fabs(moved.qw - 0.70710678f) < 1e-4f);
    api.set_property(a, "Text", "velocity");
    api.tick(2, 0.5f);
    CHECK(std::fabs(world.items[1].velocity.y - 2.54f) < 1e-4f);
    api.set_property(a, "Text", "trace");
    api.tick(2, 0.5f);
    CHECK(Property(api, a, "Result") == "78.7 -1");
    api.set_property(a, "Text", "cvar");
    api.tick(2, 0.5f);
    CHECK(Property(api, a, "Result") == "1000 True");

    // Editor description.
    std::string description(api.describe_types(nullptr, 0) + 1, '\0');
    api.describe_types(description.data(), static_cast<int32_t>(description.size()));
    CHECK(description.find("\"Offset\"") != std::string::npos);

    // Broken code keeps the old version alive.
    const std::string before = Property(api, a, "Updates");
    world.errors.clear();
    Write(scripts / "Probe.cs", "public class Probe : Component { broken");
    CHECK(TickUntil(api, [&] { return !world.errors.empty(); }));
    CHECK(Property(api, a, "Version") == "1");

    // Good code replaces it, keeping handles, state and links between scripts.
    std::string v2 = Replace(ProbeV1, "Code => 1", "Code => 2");
    v2 = Replace(v2, "[Property] public string Text", "[Property] public int Added { get; set; } = 7;\n    [Property] public string Text");
    Write(scripts / "Probe.cs", v2);
    CHECK(TickUntil(api, [&] { return Property(api, a, "Reloads") == "1"; }));
    CHECK(Property(api, a, "Result") == "friend v2");
    CHECK(Property(api, a, "Offset") == "1,2.5,3");
    CHECK(Property(api, a, "Mode") == "Fast");
    CHECK(Property(api, a, "Awakes") == "1");
    CHECK(Property(api, a, "Starts") == "1");
    CHECK(Property(api, a, "Added") == "7");
    CHECK(std::stoi(Property(api, a, "Updates")) > std::stoi(before));

    // Removing a class that is in use is refused.
    world.errors.clear();
    Write(scripts / "Probe.cs", "public class Other : Component { }");
    CHECK(TickUntil(api, [&] { return !world.errors.empty(); }));
    CHECK(Property(api, a, "Reloads") == "1");

    // A script that throws is paused, and the other one carries on.
    world.errors.clear();
    api.set_property(a, "Boom", "true");
    api.tick(3, 0.5f);
    const std::string stopped = Property(api, a, "Updates"), running = Property(api, b, "Updates");
    api.tick(3, 0.5f);
    CHECK(world.errors.size() == 1);
    CHECK(Property(api, a, "Updates") == stopped);
    CHECK(Property(api, b, "Updates") != running);

    CHECK(api.set_enabled(b, 0) == 1);
    CHECK(Property(api, b, "Disables") == "1");
    api.destroy(b);
    api.destroy(b);
    CHECK(Property(api, b, "Version") == "<none>");
    api.destroy(a);

    // The shipped samples, copied so the test never writes to them.
    world.errors.clear();
    CHECK(api.load_scripts(argv[2]) == 1);
    world.items[1] = { "Player", { { 0, 1, 0 }, 0, 0, 0, 1, 1 } };
    world.items[3] = { "Frame", { { 5, 0, 0 }, 0, 0, 0.70710678f, 0.70710678f, 1 } };
    world.items[2] = { "DoorA", { {}, 0, 0, 0, 1, 1 } };
    world.items[4] = { "DoorB", { { 50, 0, 0 }, 0, 0, 0, 1, 1 }, {}, 3 };
    const OcbInstance door = api.create(2, "Door", nullptr), far = api.create(4, "Door", nullptr);
    CHECK(door && far);
    api.tick(4, 0.1f);
    world.input["keyboard_key_alphanumeric_E"] = 1;
    for (int i = 0; i < 20; ++i) api.tick(4 + i * 0.1, 0.1f);
    CHECK(std::fabs(world.items[2].transform.qz - 0.70710678f) < 1e-3f); // open
    CHECK(std::fabs(world.items[4].transform.qz) < 1e-3f); // out of reach, still closed
    for (auto& error : world.errors) std::printf("  log: %s\n", error.c_str());
    CHECK(world.errors.empty());

    host.Stop();
    CHECK(!host.IsRunning());
    fs::remove_all(scripts);
    std::printf(g_failures ? "%d checks failed\n" : "All bridge checks passed\n", g_failures);
    return g_failures != 0;
}
