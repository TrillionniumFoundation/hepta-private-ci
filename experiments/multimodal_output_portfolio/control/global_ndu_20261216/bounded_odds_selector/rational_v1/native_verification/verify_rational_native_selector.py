"""New rational-odds native/VM comparison; lossless u64 records, no model or RNG."""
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
  "bounded_odds_r20085_b1000.hia": {
    "bytes": 9721,
    "sha256": "da8d31b37fa81301be98aa6430991854d3bf4755f0f942f90b24324312c8eb40",
    "git_blob": "646831e46590d1f0227797e5baaa204a7b9b0724"
  },
  "bounded_odds_r20085_b1000.core.json": {
    "bytes": 61089,
    "sha256": "6d3a2d8ebf56621fe237efc26eacfd21a8dc6ff0c674e4dee05f89a86256165f",
    "git_blob": "e7f4d4500d03a5e6a217069542437dadcb397f43"
  },
  "bounded_odds_r20086_b1000.hia": {
    "bytes": 9721,
    "sha256": "53dd1da0252b0c64a4fb2a686b8c2b1acf3dbdc33d1a150c96a468086e9414e1",
    "git_blob": "8b791f795741f50a4e36a4d1d761c2053df18abe"
  },
  "bounded_odds_r20086_b1000.core.json": {
    "bytes": 61089,
    "sha256": "e90bea4fbe35ceed06cc0193fb80210c21c4871e646f10dba2991f40239f392a",
    "git_blob": "2f6d7473d723f0fbac49021face737df4386b767"
  },
  "rational_odds_oracle.py": {
    "bytes": 6430,
    "sha256": "d2b13dbfdb30eeee3048d7b875b69c36a8bd416ca4e795b1be3eb16b719d0994",
    "git_blob": "e335a8eed002888d9738c77beadea55c263623a6"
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
    require(core["schema"] == "hepta.hia.program.v6" and core["exports"] == [name]
            and core["module"] == "ndu_local_odds_r" + name.split("_r", 1)[1] + "_pack22_v1",
            "fixed Core schema/export")
    require(len(core["functions"]) == 1, "fixed function count")
    fn = core["functions"][0]
    require(fn["name"] == name and len(fn["params"]) == 6 and
            all(p["type"] == "u64" for p in fn["params"]) and fn["returns"] == ["u64"]
            and fn["effects"] == [] and len(fn["blocks"]) == 1, "fixed ABI")
    block = fn["blocks"][0]
    require(len(block["ops"]) == 173 and block["term"]["op"] == "ret",
            "fixed 173-op scalar leaf")



def decimal_integers(value):
    """Convert raw Python integers before any JSON/browser number transport."""
    if type(value) is int:
        return str(value)
    if value is None or type(value) in (bool, str):
        return value
    if type(value) is float and math.isfinite(value):
        return value
    if type(value) in (tuple, list):
        return [decimal_integers(x) for x in value]
    if type(value) is dict and all(type(k) is str for k in value):
        return {k: decimal_integers(v) for k, v in value.items()}
    raise TypeError("unsupported or nonfinite case-record value")


def host_rejections(oracle):
    base, bad = (0, 1, 2, 3, 4), []
    for label, value in (("negative", -1), ("too_large", 1 << 64),
                         ("boolean", True), ("float", 1.0), ("text", "1"), ("none", None)):
        bad.extend(((label + "_q", (value, 1, 2, 3, 4), 31),
                    (label + "_mask", base, value)))
    bad.extend((("short_q", base[:-1], 31), ("long_q", base + (5,), 31),
                ("iterator_q", iter(base), 31)))
    rejected = []
    for label, q, mask in bad:
        try:
            oracle.host_words(q, mask)
        except (TypeError, ValueError):
            rejected.append(label)
        else:
            raise ValueError("malformed host value accepted: " + label)
    require(len(rejected) == 15, "host rejection count")
    return rejected


def compare_case(oracle, execute, program, name, entry, odds, case, variant, stream):
    row = {"odds_numerator": str(odds), "odds_denominator": "1000",
           "case": decimal_integers(case), "complete": False}
    try:
        q, mask = oracle.host_words(case["q"], case["legal_mask"])
        words = (*q, mask)
        row["arguments"] = [str(x) for x in words]
        variant["native_call_attempts"] += 1
        actual = entry(*words)
        variant["native_calls"] += 1
        require(type(actual) is int and 0 <= actual < 1 << 64, "raw native u64 required")
        row["native_word"] = str(actual)
        wire = oracle.wire_record(q, mask, odds, actual)
        row["wire"] = wire
        require(wire["layout"] == oracle.LAYOUT
                and tuple(map(oracle.parse_wire_word, wire["q"])) == q
                and oracle.parse_wire_word(wire["legal_mask"]) == mask
                and oracle.parse_wire_word(wire["packed"]) == actual
                and oracle.parse_wire_word(wire["odds_numerator"]) == odds
                and oracle.parse_wire_word(wire["odds_denominator"]) == 1000,
                "canonical decimal wire round trip")
        variant["wire_roundtrips"] += 1
        variant["vm_call_attempts"] += 1
        vm = execute(program, name, words, max_steps=175, max_heap_bytes=0, max_call_depth=1)
        variant["vm_calls"] += 1
        row["vm"] = decimal_integers(vm)
        require(vm["status"] == "returned" and vm["steps"] == 175 and vm["word_bits"] == 64
                and all(type(x) is int and x == 0 for x in vm["resources"].values()),
                "VM result/resource shape")
        require(type(vm["result"]) is int and 0 <= vm["result"] < 1 << 64
                and vm["result"] == actual, "VM/native complete raw u64 mismatch")
        expected = oracle.verify_result(q, mask, odds, actual)
        row["expected"] = decimal_integers(expected)
        require(expected["valid"] == case["valid"], "valid/invalid classification")
        if "required_high_count" in case:
            require(expected["high_count"] == case["required_high_count"], "canonical high count")
            variant["canonical_high_count_cases"] += 1
        if case["id"].startswith("tie_") or case["id"] == "mask_31_pattern_6":
            require(expected["high_count"] == 1, "nonuniform ratio tie must choose k=1")
            variant["ratio_ties"] += 1
        if case.get("required_above_2pow53") or case.get("required_odd_word"):
            require(case.get("required_above_2pow53") is True
                    and case.get("required_odd_word") is True
                    and actual > 1 << 53 and actual & 1 == 1, "odd large-word witness")
            if odds == 20086:
                require(actual == 11866679429895299, "independent exact packed witness")
            variant["large_odd_cases"] += 1
            variant["large_odd_word"] = str(actual)
        variant["valid" if expected["valid"] else "invalid"] += 1
        row["complete"] = True
    except BaseException as exc:
        row["error"] = {"type": type(exc).__name__, "message": str(exc)}
        raise
    finally:
        line = (json.dumps(row, sort_keys=True, separators=(",", ":"), allow_nan=False) + "\n").encode()
        require(stream.tell() + len(line) <= MAX_JSON, "case log cap")
        stream.write(line)
        stream.flush()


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
    oracle = types.ModuleType("frozen_rational_odds_oracle")
    oracle.__file__ = str(args.root / "rational_odds_oracle.py")
    exec(compile(raw["rational_odds_oracle.py"], oracle.__file__, "exec", dont_inherit=True), oracle.__dict__)
    result["host_rejections"] = host_rejections(oracle)
    require(len(result["host_rejections"]) == 15, "host rejection count")
    with (args.output / "case_results.jsonl").open("xb") as stream:
        for odds in (20085, 20086):
            tick(deadline)
            name = "bounded_odds_r" + str(odds) + "_b1000"
            program = assemble_program(raw[name + ".hia"])
            independent_core = verify_program(raw[name + ".core.json"])
            require(program.canonical_bytes == independent_core.canonical_bytes, "assembly/Core mismatch")
            source_shape(program.as_dict(), name)
            (args.output / (name + ".canonical.json")).write_bytes(program.canonical_bytes)
            image = emit_program_machine(program)
            require(image.exports == (name,) and dict(image.function_frames) == {name: 1536},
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
            variant = {"odds_numerator": str(odds), "odds_denominator": "1000", "build": build,
                       "native_calls": 0, "vm_calls": 0, "native_call_attempts": 0, "vm_call_attempts": 0,
                       "valid": 0, "invalid": 0, "ratio_ties": 0, "canonical_high_count_cases": 0,
                       "large_odd_cases": 0, "wire_roundtrips": 0}
            result["variants"].append(variant)
            for case in cases:
                tick(deadline)
                compare_case(oracle, execute_program, program, name, entry, odds, case, variant, stream)
            require(variant["native_calls"] == variant["vm_calls"] == variant["wire_roundtrips"] == 415
                    and variant["valid"] == 380 and variant["invalid"] == 35
                    and variant["ratio_ties"] == 13 and variant["canonical_high_count_cases"] == 14
                    and variant["large_odd_cases"] == 1, "actual rational-variant counts")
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
    result = {"schema": "ndu-hia-rational-odds-native-verification-v1", "passed": False,
              "variants": [], "native_calls": 0, "vm_calls": 0,
              "layout": "ndu.rational-odds.u64.n22-d17-mask5.v1",
              "operations_per_variant": 173, "vm_ticks_per_call": 175, "native_frame_bytes": 1536,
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
