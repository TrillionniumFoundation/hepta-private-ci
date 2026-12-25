"""Closed source/input identities and bounded evidence I/O for the new component."""
import argparse
import ctypes
import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import platform
import sys

from retained_gate import SEEDS, identity, read_json, require, verify as retained_verify

HERE = Path(__file__).resolve().parent
PLAN = dict(micro_cases=58, micro_environments=4, micro_native_calls=232,
    retained_vectors=240, retained_route_decisions=54, retained_remaining=6,
    retained_native_calls=300, total_native_calls=532, hia_builds=1, capture_builds=1,
    assemble_entries=1, verify_entries=3, emit_entries=2, compile_entries=1,
    native_worker_cpu_seconds=120, native_worker_wait_seconds=180,
    build_wait_seconds=180, c_command_timeout_seconds=30, hia_link_timeout_seconds=30,
    maximum_leader_wait_sum_seconds=360, whole_job_seconds=600,
    c_tool_commands=4, ld_tool_commands=2, output_reserve_bytes=134217728)
TOOLS = {"python", "cc", "cc1", "collect2", "as", "ld", "libc", "libm", "loader"}
COMPILER_PIN_SHA = "dc98070457a5e58d42da86df71f197a47cfa74ca150bbd26979649244f9c3316"
COMPILER_IMPLEMENTATION = "1bce6bd84adb214e8b26a4a0ca0cb842f9c174eaff04faf0b016634162bd4275"
KERNEL_NAMES = {"hia_builder.py", "ordered_actor_codegen.py", "PROTOCOL_CANDIDATE_ZH.md"}


def save(path, value, raw=False):
    path = Path(path)
    data = value if raw else (json.dumps(value, sort_keys=True, indent=2, allow_nan=False) + "\n").encode()
    require(type(data) is bytes and len(data) <= 64 << 20, "Bounded explicit evidence")
    with path.open("xb") as stream:
        stream.write(data)
        stream.flush()
        os.fsync(stream.fileno())
    require(path.read_bytes() == data, "Actual complete evidence readback")
    return identity(path)


def directory_bytes(root, expected, extra=()):
    root = Path(root)
    require(root.is_dir() and all(not p.is_symlink() for p in (root, *root.parents)), "Ordinary source root")
    for name in expected:
        p = PurePosixPath(name)
        require(str(p) == name and not p.is_absolute() and ".." not in p.parts, "Safe relative source name")
    observed = {}
    for p in sorted(root.rglob("*")):
        require(not p.is_symlink() and (p.is_file() or p.is_dir()), "No linked/special source members")
        if p.is_file() and p.relative_to(root).as_posix() not in extra:
            observed[p.relative_to(root).as_posix()] = identity(p)
    require(observed == expected, "Exact complete source inventory and bytes")
    return observed


def arguments():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("plan", "freeze-sha256", "publication", "output"):
        parser.add_argument("--" + name, required=True)
    parser.add_argument("--build")
    return parser.parse_args()


def verify(args):
    inherited_hia_keys = sorted(name for name in os.environ if name.startswith("HEPTA_HIA_"))
    require(not inherited_hia_keys, "Inherited HIA selector keys must be absent: " + repr(inherited_hia_keys))
    plan_path = Path(args.plan)
    plan = read_json(plan_path)
    freeze_path = HERE / "SOURCE_FREEZE.json"
    require(identity(freeze_path)["sha256"] == args.freeze_sha256, "Published scientific freeze bytes")
    frozen = read_json(freeze_path)
    require(frozen["schema"] == "hepta.ordered-f64-actor.qualification-freeze.v1"
            and frozen["plan"] == PLAN and plan["schema"] == "hepta.ordered-f64-actor.locations.v1"
            and Path(plan["source"]).resolve() == HERE
            and frozen["compiler_pin_source_sha256"] == COMPILER_PIN_SHA,
            "Fixed declared plan and source role")
    require(len(args.publication) == 40 and all(c in "0123456789abcdef" for c in args.publication),
            "Explicit exact source publication identifier")
    source = directory_bytes(HERE, frozen["sources"], ("SOURCE_FREEZE.json",))
    require(set(frozen["kernel_sources"]) == KERNEL_NAMES, "Three reviewed ordered-kernel sources")
    kernel = directory_bytes(plan["kernel_source"], frozen["kernel_sources"])
    compiler = directory_bytes(plan["compiler"], frozen["compiler_sources"])
    require(len(compiler) == 52 and sum(v["bytes"] for v in compiler.values()) == 695781,
            "Exact 52-source recovered compiler; no installed compiler substitution")
    host = frozen["host"]
    require(set(host["tools"]) == set(plan["tools"]) == TOOLS
            and set(host["headers"]) == set(plan["headers"]) == {"fenv.h", "bits/fenv.h"},
            "Fixed actual external tool/runtime/header bindings")
    tools = {name: identity(plan["tools"][name]) for name in sorted(TOOLS)}
    headers = {name: identity(plan["headers"][name]) for name in sorted(host["headers"])}
    require(tools == host["tools"] and headers == host["headers"], "Actual host binaries and fenv headers")
    require(Path(sys.executable).resolve() == Path(plan["tools"]["python"]).resolve()
            and list(sys.version_info[:3]) == host["python_version"] and sys.flags.optimize == 0
            and sys.dont_write_bytecode and sys.platform == "linux" and platform.machine() == "x86_64"
            and sys.byteorder == "little" and ctypes.sizeof(ctypes.c_void_p) == 8,
            "Fixed nonoptimized Linux x86_64 Python process")
    require(all(not os.environ.get(name) for name in ("LD_PRELOAD", "LD_LIBRARY_PATH", "LD_AUDIT"))
            and os.environ.get("PYTHONDONTWRITEBYTECODE") == "1", "No loader injection or bytecode mutation")
    profiles = {s: plan["profiles"][str(s)] for s in SEEDS}
    old = retained_verify(plan["retained"], profiles)
    return plan, frozen, dict(plan=identity(plan_path), freeze=identity(freeze_path), hia_selector_keys=inherited_hia_keys,
        source=source, kernel=kernel, compiler=compiler, tools=tools, headers=headers, retained=old)


def new_output(path, plan):
    path = Path(path).absolute()
    require(all(not p.is_symlink() for p in (path, *path.parents)), "No linked output component")
    output = path.resolve()
    protected = [HERE, Path(plan["kernel_source"]), Path(plan["compiler"]), Path(plan["retained"])]
    protected += [Path(p) for p in plan["profiles"].values()]
    require(all(not output.is_relative_to(p.resolve()) and not p.resolve().is_relative_to(output)
                for p in protected), "New output cannot overlap immutable sources or retained inputs")
    output.mkdir(parents=True, exist_ok=False, mode=0o700)
    return output


def seal(output, complete):
    members = {p.relative_to(output).as_posix(): identity(p)
               for p in sorted(output.rglob("*")) if p.is_file()}
    require("MANIFEST.json" not in members, "Fresh manifest excludes itself")
    save(output / "MANIFEST.json", dict(output_complete=complete, files=members))
    return identity(output / "MANIFEST.json")


def completed(root):
    root = Path(root)
    manifest = read_json(root / "MANIFEST.json")
    require(manifest["output_complete"] is True, "Only a fully closed prior stage")
    directory_bytes(root, manifest["files"], ("MANIFEST.json",))
    result = read_json(root / "RESULT.json")
    require(result["passed"] is True and result["exit_code"] == 0, "Saved successful prior child result")
    return result, identity(root / "MANIFEST.json")


def loaded_runtime(plan, frozen):
    """Inspect this worker's maps only; never another process."""
    names = {}
    for line in Path("/proc/self/maps").read_text().splitlines():
        fields = line.split(maxsplit=5)
        if len(fields) == 6 and fields[5].startswith("/") and not fields[5].endswith(" (deleted)"):
            names[str(Path(fields[5]).resolve())] = True
    result = {}
    for role in ("libc", "libm", "loader"):
        path = Path(plan["tools"][role]).resolve()
        require(str(path) in names, "Fixed actual loaded runtime: " + role)
        result[role] = identity(path)
        require(result[role] == frozen["host"]["tools"][role], "Loaded runtime bytes match freeze")
    return result

