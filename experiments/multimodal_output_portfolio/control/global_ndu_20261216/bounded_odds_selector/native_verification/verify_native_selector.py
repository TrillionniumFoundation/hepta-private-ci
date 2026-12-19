"""Frozen ordinary HIA frontend/VM/direct-native comparison; no model or RNG."""
import time
START = time.monotonic()
import argparse
import ctypes
import hashlib
import importlib.abc
import importlib.util
import json
import math
import os
from pathlib import Path
import platform
import resource
import stat
import sys
import traceback
import types

PINS = {
  "upstream_bundle.json": {
    "bytes": 780259,
    "sha256": "a3480590f3461fda3e5aa48bf49a6026f620ce8b0a17e39b9dbbab7e350f836a",
    "git_blob": "6eeec3d60281c507b3676241b2682a7367f70e41"
  },
  "exact_oracle.py": {
    "bytes": 8170,
    "sha256": "52a4e8cf624ee2e9c3fff1597a89b551e129f757d0a2b27bcf688ae0df11f9b5",
    "git_blob": "3ee910a72d6622c60ef9ac1d63c7a81d22c3a7c7"
  },
  "bounded_odds_r20.hepta": {
    "bytes": 9547,
    "sha256": "aa3a2b092b05b0c980f19c16419f9c8d9cca503186a0b4061dbd8a5192c952b6",
    "git_blob": "b9afa4e5c40402df7c14dade12d1727e0067224b"
  },
  "bounded_odds_r20.core.json": {
    "bytes": 60086,
    "sha256": "4822fb985298ca187a677ca4694d4f4c590ddbf7afb3e821880a6bce555b6f77",
    "git_blob": "e7ca732cfe732314346e547ac75cb9011a9b8d5e"
  },
  "bounded_odds_r21.hepta": {
    "bytes": 9547,
    "sha256": "283f5feecdc53b10a86755941f1cff66fcc172a5264d2cb3f778b821ade989c4",
    "git_blob": "2ec8962b8140c7bd4b596119af31db8eb9828a03"
  },
  "bounded_odds_r21.core.json": {
    "bytes": 60086,
    "sha256": "6950de5b66f54e54d08def73e4b3837de951073dee2ddb1bc242de7adf741891",
    "git_blob": "653cd7216fc2fe45bb227ee6226ac2ef88cbbbee"
  }
}
COMMIT = "dc7c2d68440cc030426054e19665b6f20a85290a"
MAX_FILE = 2 << 20
MAX_JSON = 2 << 20
AS_LIMIT = 256 << 20


def require(ok, message):
    if not ok:
        raise ValueError(message)


def identity(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest(),
            "git_blob": hashlib.sha1(b"blob " + str(len(raw)).encode() + b"\0" + raw).hexdigest()}


def read(path, pin=None, cap=MAX_FILE):
    before = path.lstat()
    require(stat.S_ISREG(before.st_mode) and before.st_nlink == 1 and before.st_size <= cap,
            "ordinary bounded single-link input required: " + path.name)
    with os.fdopen(os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK), "rb") as f:
        raw = f.read(cap + 1)
        after = os.fstat(f.fileno())
    key = lambda x: (x.st_dev, x.st_ino, x.st_size, x.st_mtime_ns, x.st_ctime_ns)
    require(len(raw) <= cap and key(before) == key(after) == key(path.lstat()), "input changed")
    if pin is not None:
        require(identity(raw) == pin, "source identity: " + path.name)
    return raw


def strict_json(raw):
    def pairs(items):
        d = {}
        for k, v in items:
            require(k not in d, "duplicate JSON key")
            d[k] = v
        return d
    def bad(_):
        raise ValueError("nonfinite JSON")
    def finite(s):
        v = float(s)
        require(math.isfinite(v), "nonfinite JSON number")
        return v
    return json.loads(raw, object_pairs_hook=pairs, parse_constant=bad, parse_float=finite)


def write_json(path, value):
    raw = (json.dumps(value, sort_keys=True, indent=2, allow_nan=False) + "\n").encode()
    require(len(raw) <= MAX_JSON, "JSON output cap")
    with path.open("xb") as f:
        f.write(raw)
    return identity(raw)


def tick(deadline):
    require(time.monotonic() <= deadline, "child wall deadline")


def host_state():
    r = resource.getrusage(resource.RUSAGE_SELF)
    return {"python": platform.python_version(), "platform": platform.platform(),
            "byteorder": sys.byteorder, "word_bits": ctypes.sizeof(ctypes.c_void_p) * 8,
            "long_bits": ctypes.sizeof(ctypes.c_long) * 8,
            "affinity": sorted(os.sched_getaffinity(0)),
            "nice": os.getpriority(os.PRIO_PROCESS, 0),
            "isolated": sys.flags.isolated, "optimize": sys.flags.optimize,
            "dont_write_bytecode": sys.dont_write_bytecode,
            "rlimit_as": list(resource.getrlimit(resource.RLIMIT_AS)),
            "rlimit_cpu": list(resource.getrlimit(resource.RLIMIT_CPU)),
            "rlimit_core": list(resource.getrlimit(resource.RLIMIT_CORE)),
            "rss_bytes": r.ru_maxrss * 1024}


def environment():
    require(sys.platform == "linux" and platform.machine().lower() in ("x86_64", "amd64"),
            "Linux x86-64 required")
    require(platform.python_version() == "3.12.16" and sys.flags.isolated == 1
            and sys.flags.optimize == 0 and sys.dont_write_bytecode, "Python execution profile")
    require(not any(k.startswith("HEPTA_") for k in os.environ), "unexpected Hepta helper selection")
    require(not os.environ.get("LD_PRELOAD") and not os.environ.get("LD_LIBRARY_PATH"),
            "external loader override is outside this profile")
    h = host_state()
    require(h["word_bits"] == h["long_bits"] == 64 and h["byteorder"] == "little",
            "LP64 little endian required")
    require(len(h["affinity"]) == 1 and h["nice"] == 15
            and h["rlimit_as"] == [AS_LIMIT, AS_LIMIT]
            and h["rlimit_cpu"] == [20, 21] and h["rlimit_core"] == [0, 0],
            "actual child resource limits")
    return h


class CheckedModules(importlib.abc.MetaPathFinder, importlib.abc.Loader):
    def __init__(self, root, pins):
        self.root, self.pins, self.loaded = root, pins, {}
    def find_spec(self, fullname, path=None, target=None):
        if fullname != "hepta" and not fullname.startswith("hepta."):
            return None
        relative = "hepta/__init__.py" if fullname == "hepta" else fullname.replace(".", "/") + ".py"
        require(relative in self.pins, "unfrozen Hepta import: " + fullname)
        return importlib.util.spec_from_loader(fullname, self, is_package=fullname == "hepta")
    def create_module(self, spec):
        return None
    def exec_module(self, module):
        relative = "hepta/__init__.py" if module.__name__ == "hepta" else module.__name__.replace(".", "/") + ".py"
        path = self.root / relative
        raw = read(path, self.pins[relative])
        module.__file__ = str(path)
        if module.__name__ == "hepta":
            module.__path__ = [str(self.root / "hepta")]
        self.loaded[module.__name__] = {"path": relative, **identity(raw)}
        exec(compile(raw, str(path), "exec", dont_inherit=True), module.__dict__)


def stage_upstream(raw, output):
    b = strict_json(raw)
    require(b["schema"] == "ndu-hia-native-upstream-snapshot-v1"
            and b["repository"] == "TrillionniumFoundation/Hepta" and b["commit"] == COMMIT,
            "upstream identity")
    require(len(b["files"]) == 56 and sum(f["bytes"] for f in b["files"]) == 736960,
            "upstream closure shape")
    root, pins = output / "upstream", {}
    root.mkdir()
    for f in b["files"]:
        name = f["path"]
        require(name not in pins and name in ("pyproject.toml",) or
                (name not in pins and name.startswith(("hepta/", "docs/"))), "upstream path")
        parts = Path(name).parts
        require(not Path(name).is_absolute() and all(x not in ("", ".", "..") for x in parts),
                "canonical upstream path")
        data = f["content"].encode("utf-8")
        pin = {k: f[k] for k in ("bytes", "sha256", "git_blob")}
        require(identity(data) == pin, "upstream byte identity")
        pins[name] = pin
        p = root / name
        p.parent.mkdir(parents=True, exist_ok=True)
        with p.open("xb") as dst:
            dst.write(data)
    for name, pin in pins.items():
        read(root / name, pin)
    return root, pins


def source_shape(core, name):
    require(core["schema"] == "hepta.hia.program.v6" and core["exports"] == [name],
            "fixed Core schema/export")
    require(len(core["functions"]) == 1, "fixed function count")
    fn = core["functions"][0]
    require(fn["name"] == name and len(fn["params"]) == 6 and
            all(p["type"] == "u64" for p in fn["params"]) and fn["returns"] == ["u64"]
            and fn["effects"] == [] and len(fn["blocks"]) == 1, "fixed ABI")
    block = fn["blocks"][0]
    require(len(block["ops"]) == 170 and block["term"]["op"] == "ret",
            "fixed 170-op scalar leaf")


def run(args, result, deadline):
    result["host_before"] = environment()
    result["helper_selection"] = {"mode": "hosted-default", "all_hepta_environment_keys_absent": True,
                                  "machine_plan": None, "selected_native_manifest": None}
    raw = {name: read(args.root / name, pin) for name, pin in PINS.items()}
    result["source_before"] = {name: identity(data) for name, data in raw.items()}
    upstream, upstream_pins = stage_upstream(raw["upstream_bundle.json"], args.output)
    require(not any(k == "hepta" or k.startswith("hepta.") for k in sys.modules),
            "Hepta was already imported")
    loader = CheckedModules(upstream, upstream_pins)
    sys.meta_path.insert(0, loader)
    sys.path.insert(0, str(upstream))
    from hepta.hia_agent_assembly import assemble_program
    from hepta.hia_program import verify_program
    from hepta.hia_program_runtime import execute_program
    from hepta.hia_program_native import emit_program_machine, compile_program_machine
    oracle = types.ModuleType("frozen_odds_oracle")
    oracle.__file__ = str(args.root / "exact_oracle.py")
    exec(compile(raw["exact_oracle.py"], oracle.__file__, "exec", dont_inherit=True), oracle.__dict__)
    result["host_rejections"] = oracle.check_host_rejections()
    require(len(result["host_rejections"]) == 15, "host rejection count")
    with (args.output / "case_results.jsonl").open("xb") as stream:
        for odds in (20, 21):
            tick(deadline)
            name = "bounded_odds_r" + str(odds)
            program = assemble_program(raw[name + ".hepta"])
            independent_core = verify_program(raw[name + ".core.json"])
            require(program.canonical_bytes == independent_core.canonical_bytes, "assembly/Core mismatch")
            source_shape(program.as_dict(), name)
            (args.output / (name + ".canonical.json")).write_bytes(program.canonical_bytes)
            image = emit_program_machine(program)
            require(image.exports == (name,) and dict(image.function_frames) == {name: 1520},
                    "actual export/frame differs from declared shape")
            (args.output / (name + ".o")).write_bytes(image.object_bytes)
            library_path = args.output / (name + ".so")
            commands = []
            build = None
            try:
                build = compile_program_machine(image, program=program, output=library_path,
                    kind="shared", linker="/usr/bin/ld", timeout_seconds=min(15.0, deadline - time.monotonic()),
                    parent_death_guard=True, command_log=commands)
            finally:
                write_json(args.output / (name + ".build.json"), {"receipt": build, "commands": commands})
            tick(deadline)
            require(build["ok"] is True and build["status"] == "native_emitted_not_executed"
                    and build["toolchain"]["mode"] == "gnu-ld"
                    and build["object_sha256"] == image.sha256
                    and build["parent_death_guarded_linker"] is True
                    and len(commands) == 2 and all(c["status"] == "completed" and c["returncode"] == 0 for c in commands),
                    "ordinary native build did not complete")
            binary = read(library_path)
            require(len(binary) == build["artifact_bytes"]
                    and hashlib.sha256(binary).hexdigest() == build["artifact_sha256"], "ELF identity")
            library = ctypes.CDLL(str(library_path), mode=os.RTLD_NOW | os.RTLD_LOCAL)
            entry = getattr(library, name)
            entry.argtypes, entry.restype = [ctypes.c_uint64] * 6, ctypes.c_uint64
            cases = oracle.frozen_cases(odds)
            require(len(cases) == 415 and sum(c["valid"] for c in cases) == 380, "cohort shape")
            variant = {"odds": odds, "build": build, "native_calls": 0, "vm_calls": 0,
                       "native_call_attempts": 0, "vm_call_attempts": 0,
                       "valid": 0, "invalid": 0, "ratio_ties": 0}
            result["variants"].append(variant)
            for case in cases:
                tick(deadline)
                q, mask = oracle.host_words(case["q"], case["legal_mask"])
                words = (*q, mask)
                variant["native_call_attempts"] += 1
                actual = int(entry(*words))
                variant["native_calls"] += 1
                variant["vm_call_attempts"] += 1
                vm = execute_program(program, name, words, max_steps=172, max_heap_bytes=0, max_call_depth=1)
                variant["vm_calls"] += 1
                require(vm["status"] == "returned" and vm["steps"] == 172 and vm["word_bits"] == 64
                        and all(type(x) is int and x == 0 for x in vm["resources"].values()),
                        "VM result/resource shape")
                require(vm["result"] == actual, "VM/native full word mismatch")
                expected = oracle.verify_result(q, mask, odds, actual)
                require(expected["valid"] == case["valid"], "valid/invalid classification")
                if "required_high_count" in case:
                    require(expected["high_count"] == case["required_high_count"], "nonuniform exact tie")
                    variant["ratio_ties"] += 1
                variant["valid" if expected["valid"] else "invalid"] += 1
                row = {"odds": odds, "case": case, "native_word": actual, "vm": vm, "expected": expected}
                line = (json.dumps(row, sort_keys=True, separators=(",", ":"), allow_nan=False) + "\n").encode()
                require(stream.tell() + len(line) <= MAX_JSON, "case log cap")
                stream.write(line)
                stream.flush()
            require(variant["native_calls"] == variant["vm_calls"] == 415
                    and variant["valid"] == 380 and variant["invalid"] == 35
                    and variant["ratio_ties"] == 12, "actual variant counts")
            require(read(library_path) == binary, "ELF changed during invocation")
    result["loaded_modules"] = loader.loaded
    result["upstream_after"] = {name: identity(read(upstream / name, pin)) for name, pin in upstream_pins.items()}
    result["source_after"] = {name: identity(read(args.root / name, pin)) for name, pin in PINS.items()}
    result["host_after"] = environment()
    result["native_calls"] = sum(v["native_calls"] for v in result["variants"])
    result["vm_calls"] = sum(v["vm_calls"] for v in result["variants"])
    require(result["native_calls"] == result["vm_calls"] == 830, "total call counts")
    require(result["source_after"] == result["source_before"], "source mutation")
    tick(deadline)


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--root", type=Path, required=True)
    p.add_argument("--output", type=Path, required=True)
    p.add_argument("--remaining-seconds", type=float, required=True)
    args = p.parse_args()
    require(math.isfinite(args.remaining_seconds) and 0 < args.remaining_seconds <= 60, "duration")
    deadline = START + args.remaining_seconds
    args.output.mkdir()
    result = {"schema": "ndu-hia-odds-native-verification-v1", "passed": False,
              "variants": [], "native_calls": 0, "vm_calls": 0,
              "scope": {"finite_vm_native_comparison": True, "safe_core_refinement_proved": False,
                        "all_inputs_machine_proof": False, "self_hosted_compiler": False,
                        "shared_worker_adopted": False, "model_or_training_executed": False}}
    try:
        run(args, result, deadline)
        result["passed"] = True
    except BaseException as exc:
        result["error"] = {"type": type(exc).__name__, "message": str(exc),
                           "traceback": traceback.format_exc()}
    for count in ("native_calls", "vm_calls", "native_call_attempts", "vm_call_attempts"):
        result[count] = sum(v[count] for v in result["variants"])
    result["elapsed_before_publication"] = time.monotonic() - START
    usage = resource.getrusage(resource.RUSAGE_SELF)
    children = resource.getrusage(resource.RUSAGE_CHILDREN)
    result["usage"] = {"self_cpu_seconds": usage.ru_utime + usage.ru_stime,
        "reaped_tool_cpu_seconds": children.ru_utime + children.ru_stime, "maxrss_bytes": usage.ru_maxrss * 1024}
    path = args.output / "verification.json"
    write_json(path, result)
    if time.monotonic() > deadline:
        result["passed"] = False
        result["late_failure"] = "child publication crossed local duration"
        raw = (json.dumps(result, sort_keys=True, indent=2, allow_nan=False) + "\n").encode()
        require(len(raw) <= MAX_JSON, "late JSON cap")
        path.write_bytes(raw)
    print(json.dumps({"passed": result["passed"], "native_calls": result["native_calls"],
                      "vm_calls": result["vm_calls"], "elapsed": time.monotonic() - START}), flush=True)
    if time.monotonic() > deadline:
        result["passed"] = False
        result["late_failure"] = "child stdout crossed local duration"
        raw = (json.dumps(result, sort_keys=True, indent=2, allow_nan=False) + "\n").encode()
        require(len(raw) <= MAX_JSON, "late JSON cap")
        path.write_bytes(raw)
    return 0 if result["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
