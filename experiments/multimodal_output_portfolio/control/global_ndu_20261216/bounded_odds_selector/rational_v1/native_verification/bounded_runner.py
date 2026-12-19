"""One new bounded rational-odds native gate; preserve lossless case words."""
import time
START = time.monotonic()
import argparse
import ctypes
import hashlib
import json
import math
import os
from pathlib import Path
import platform
import resource
import signal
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
  },
  "verify_rational_native_selector.py": {
    "bytes": 21417,
    "sha256": "cc6834cdeb253470d24539ebab0d1388b47ae4439e5aa061153188b79d5103b7",
    "git_blob": "3cd3cb5f164f874353d55e78fa98ab8249f01dde"
  },
  "frozen_phase.py": {
    "bytes": 5614,
    "sha256": "20baba3f3f348a419fc113b807783d2afa8e0548584d8139b6d3b52800144d71",
    "git_blob": "b6e6ffa8e1fad77d9f23b217582d38409198567e"
  },
  "GATE_PROTOCOL_ZH.md": {
    "bytes": 10248,
    "sha256": "1a24eecc0ecf547463214fc9ae75ca28b94a11f45522b584caf9765acffa86cd",
    "git_blob": "2d1db7cf12644469d2ab79a056970c69f90d7b4f"
  },
  "RATIONAL_ODDS_BRIDGE_ZH.md": {
    "bytes": 10776,
    "sha256": "6e658f384e4098a19e29058bac0fbadc87685c90a30317440e311248db879623",
    "git_blob": "1b04213b9eb77bbf5dbd06e01cbf302de7ad80d5"
  }
}
WALL = 60.0
TOTAL = 8 << 20
FINAL_CAP = 256 << 10
AS_LIMIT = 256 << 20


def require(ok, text):
    if not ok:
        raise ValueError(text)


def identity(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest(),
            "git_blob": hashlib.sha1(b"blob " + str(len(raw)).encode() + b"\0" + raw).hexdigest()}


def read(path, expected=None, cap=2 << 20):
    st = path.lstat()
    require(stat.S_ISREG(st.st_mode) and st.st_nlink == 1 and 0 <= st.st_size <= cap,
            "bounded ordinary single-link input required")
    with os.fdopen(os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK), "rb") as f:
        raw = f.read(cap + 1)
        end = os.fstat(f.fileno())
    key = lambda s: (s.st_dev, s.st_ino, s.st_size, s.st_mtime_ns, s.st_ctime_ns)
    require(len(raw) <= cap and key(st) == key(end) == key(path.lstat()), "file changed while read")
    if expected is not None:
        require(identity(raw) == expected, "pinned source bytes differ: " + path.name)
    return raw


def json_bytes(value, cap=FINAL_CAP):
    raw = (json.dumps(value, indent=2, sort_keys=True, allow_nan=False) + "\n").encode()
    require(len(raw) <= cap, "metadata publication cap")
    return raw


def write(path, raw, replace=False):
    with path.open("wb" if replace else "xb") as f:
        f.write(raw)


def cpu_state():
    a = resource.getrusage(resource.RUSAGE_SELF)
    b = resource.getrusage(resource.RUSAGE_CHILDREN)
    return {"parent_cpu_seconds": a.ru_utime + a.ru_stime,
            "reaped_descendant_cpu_seconds": b.ru_utime + b.ru_stime,
            "total_observed_cpu_seconds": a.ru_utime + a.ru_stime + b.ru_utime + b.ru_stime,
            "parent_maxrss_bytes": a.ru_maxrss * 1024,
            "reaped_child_maxrss_bytes": b.ru_maxrss * 1024}


def configure():
    require(sys.platform == "linux" and platform.machine().lower() in ("x86_64", "amd64"),
            "Linux x86-64 required")
    require(platform.python_version() == "3.12.16" and sys.flags.isolated == 1
            and sys.flags.optimize == 0 and sys.dont_write_bytecode, "isolated pinned Python required")
    require(not any(k.startswith("HEPTA_") for k in os.environ), "Hepta helper selections must be absent")
    require(not os.environ.get("LD_PRELOAD") and not os.environ.get("LD_LIBRARY_PATH"),
            "loader override outside profile")
    allowed = os.sched_getaffinity(0)
    require(bool(allowed), "empty CPU affinity")
    os.sched_setaffinity(0, {min(allowed)})
    os.setpriority(os.PRIO_PROCESS, 0, 15)
    resource.setrlimit(resource.RLIMIT_AS, (AS_LIMIT, AS_LIMIT))
    resource.setrlimit(resource.RLIMIT_CPU, (20, 21))
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
    resource.setrlimit(resource.RLIMIT_FSIZE, (TOTAL, TOTAL))
    state = {"affinity": sorted(os.sched_getaffinity(0)),
             "nice": os.getpriority(os.PRIO_PROCESS, 0), "python": platform.python_version(),
             "rlimit_as": list(resource.getrlimit(resource.RLIMIT_AS)),
             "rlimit_cpu": list(resource.getrlimit(resource.RLIMIT_CPU)),
             "rlimit_core": list(resource.getrlimit(resource.RLIMIT_CORE)),
             "rlimit_fsize": list(resource.getrlimit(resource.RLIMIT_FSIZE))}
    require(len(state["affinity"]) == 1 and state["nice"] == 15, "actual scheduler limits")
    return state


def child_mode(args):
    require(sys.platform == "linux" and args.expected_parent > 1, "Linux child guardian")
    self_raw = read(Path(__file__).resolve())
    require(hashlib.sha256(self_raw).hexdigest() == args.runner_sha256, "child launcher source")
    libc = ctypes.CDLL(None, use_errno=True)
    require(libc.prctl(1, signal.SIGKILL, 0, 0, 0) == 0
            and os.getppid() == args.expected_parent, "parent-death guardian")
    os.execv(sys.executable, [sys.executable, "-I", "-B",
        str(args.sources / "verify_rational_native_selector.py"), "--root", str(args.sources),
        "--output", str(args.output), "--remaining-seconds", str(args.remaining_seconds)])
    raise RuntimeError("exec unexpectedly returned")


def inventory(root):
    rows, total = {}, 0
    for p in sorted(root.rglob("*")):
        require(not p.is_symlink(), "output symlink")
        if p.is_dir():
            continue
        name = p.relative_to(root).as_posix()
        if name in ("artifact_manifest.json", "runner_receipt.json"):
            continue
        raw = read(p, cap=TOTAL)
        rows[name] = identity(raw)
        total += len(raw)
        require(total <= TOTAL - 2 * FINAL_CAP, "output payload reservation exceeded")
    return {"schema": "ndu-hia-rational-native-artifact-inventory-v1", "files": rows,
            "payload_bytes": total, "reserved_final_metadata_bytes": 2 * FINAL_CAP,
            "downloaded_artifact_verified": False}


def wire_u64(text):
    require(type(text) is str and 1 <= len(text) <= 20 and text.isascii()
            and text.isdigit() and (len(text) == 1 or text[0] != "0"),
            "canonical decimal word required")
    value = int(text)
    require(value < 1 << 64, "decimal word outside u64")
    return value


def validate(result, case_path):
    layout = "ndu.rational-odds.u64.n22-d17-mask5.v1"
    require(result["schema"] == "ndu-hia-rational-odds-native-verification-v1"
            and result["passed"] is True and result["layout"] == layout
            and result["operations_per_variant"] == 173 and result["vm_ticks_per_call"] == 175
            and result["native_frame_bytes"] == 1536, "actual rational verification failed or missing")
    require(result["native_calls"] == result["vm_calls"] == 830
            and result["native_call_attempts"] == result["vm_call_attempts"] == 830
            and len(result["variants"]) == 2 and len(result["host_rejections"]) == 15
            and len(set(result["host_rejections"])) == 15, "actual fixed totals")
    for v, odds in zip(result["variants"], ("20085", "20086")):
        require(v["odds_numerator"] == odds and v["odds_denominator"] == "1000"
                and v["native_calls"] == v["vm_calls"] == v["wire_roundtrips"] == 415
                and v["native_call_attempts"] == v["vm_call_attempts"] == 415
                and v["valid"] == 380 and v["invalid"] == 35 and v["ratio_ties"] == 13
                and v["canonical_high_count_cases"] == 14 and v["large_odd_cases"] == 1,
                "actual rational variant totals")
        require(v["build"]["status"] == "native_emitted_not_executed"
                and v["build"]["claims"]["backend_refinement_proved"] is False
                and v["build"]["claims"]["self_hosted"] is False, "ordinary backend scope")
        require(wire_u64(v["large_odd_word"]) > 1 << 53
                and wire_u64(v["large_odd_word"]) & 1 == 1, "large odd word summary")
    names = ("upstream_bundle.json", "rational_odds_oracle.py",
             "bounded_odds_r20085_b1000.hia", "bounded_odds_r20085_b1000.core.json",
             "bounded_odds_r20086_b1000.hia", "bounded_odds_r20086_b1000.core.json")
    require(result["source_before"] == result["source_after"] == {n: PINS[n] for n in names},
            "actual source closure")
    rows = read(case_path).splitlines()
    require(len(rows) == 830, "complete raw per-case rows")
    seen, counts, large = set(), {a: {True: 0, False: 0} for a in ("20085", "20086")}, {}
    for raw in rows:
        row = json.loads(raw)
        a, case, vm, expected, wire = (row[k] for k in
            ("odds_numerator", "case", "vm", "expected", "wire"))
        pair = a, case["id"]
        require(row["complete"] is True and pair not in seen and a in counts
                and row["odds_denominator"] == "1000", "incomplete or duplicate case row")
        seen.add(pair)
        require(len(row["arguments"]) == 6 and len(case["q"]) == len(wire["q"]) == 5,
                "six captured words")
        arguments = tuple(wire_u64(x) for x in row["arguments"])
        require(arguments == tuple(wire_u64(x) for x in case["q"]) + (wire_u64(case["legal_mask"]),)
                == tuple(wire_u64(x) for x in wire["q"]) + (wire_u64(wire["legal_mask"]),)
                and wire["layout"] == layout and wire["odds_numerator"] == a
                and wire["odds_denominator"] == "1000", "captured-input wire mismatch")
        word = wire_u64(row["native_word"])
        require(word == wire_u64(vm["result"]) == wire_u64(expected["packed"]) == wire_u64(wire["packed"])
                and vm["values"] == [vm["result"]] and vm["steps"] == "175"
                and vm["word_bits"] == "64" and vm["status"] == "returned"
                and vm["function"] == "bounded_odds_r" + a + "_b1000"
                and all(wire_u64(x) == 0 for x in vm["resources"].values()), "raw fullword/VM mismatch")
        valid = expected["valid"]
        require(type(valid) is bool and case["valid"] is valid, "raw validity classification")
        counts[a][valid] += 1
        if valid:
            require((word & 31) == wire_u64(expected["high_mask"])
                    and ((word >> 5) & 131071) == wire_u64(expected["denominator"])
                    and (word >> 22) == wire_u64(expected["numerator"]), "raw packed22/17/5 mismatch")
        else:
            require(word == 0, "invalid ABI sentinel")
        if case.get("required_above_2pow53"):
            require(a not in large and case["id"] == "mask_31_pattern_7"
                    and case.get("required_odd_word") is True and word > 1 << 53 and word & 1 == 1,
                    "raw large odd witness")
            large[a] = word
    require(all(c[True] == 380 and c[False] == 35 for c in counts.values())
            and set(large) == set(counts) and large["20086"] == 11866679429895299
            and all(large[v["odds_numerator"]] == wire_u64(v["large_odd_word"])
                    for v in result["variants"]), "raw row totals or witnesses")


def parent(args):
    deadline = START + WALL
    receipt = {"schema": "ndu-hia-rational-native-runner-v1", "passed": False, "child_launches": 0,
               "whole_wall_seconds": WALL, "cleanup_seconds": 2, "actual_execution": True,
               "safe_core_refinement_proved": False, "model_or_training_executed": False,
               "runtime_or_shared_worker_adopted": False, "automatic_retries": 0}
    output = args.output.absolute()
    require(not output.exists() and not output.is_symlink(), "output must be new")
    output.mkdir(parents=False)
    own, raw, snapshot, sources = None, None, None, None
    try:
        receipt["limits"] = configure()
        sources = args.sources.resolve(strict=True)
        require(sources != output and sources not in output.parents and output not in sources.parents,
                "source and output directories must be disjoint")
        self_path = Path(__file__).resolve()
        own = read(self_path)
        require(hashlib.sha256(own).hexdigest() == args.runner_sha256, "trusted runner SHA")
        raw = {name: read(sources / name, pin) for name, pin in PINS.items()}
        require(sum(len(v) for v in raw.values()) + len(own) <= 2 << 20, "source snapshot budget")
        receipt["source_before"] = {name: identity(data) for name, data in raw.items()}
        receipt["runner_before"] = identity(own)
        snapshot = output / "source_snapshot"
        snapshot.mkdir()
        for name, data in raw.items():
            write(snapshot / name, data)
        write(snapshot / "bounded_runner.py", own)
        for name, pin in PINS.items():
            read(snapshot / name, pin)
        require(read(snapshot / "bounded_runner.py") == own, "launcher snapshot")
        phase = types.ModuleType("frozen_native_phase")
        phase.__file__ = str(snapshot / "frozen_phase.py")
        exec(compile(raw["frozen_phase.py"], phase.__file__, "exec", dont_inherit=True), phase.__dict__)
        remaining = deadline - time.monotonic() - 3
        require(remaining > 0, "deadline exhausted before unique child")
        argv = [sys.executable, "-I", "-B", str(snapshot / "bounded_runner.py"),
                "--child", "--sources", str(snapshot), "--output", str(output / "results"),
                "--runner-sha256", args.runner_sha256, "--expected-parent", str(os.getpid()),
                "--remaining-seconds", str(remaining)]
        receipt["child_launch_attempts"] = 1
        receipt["child_launches"] = None
        phase_result = phase.run_phase(argv, environment=dict(os.environ),
            logs={"stdout": output / "child.stdout.txt", "stderr": output / "child.stderr.txt"},
            deadline=deadline - 3, cap=256 << 10)
        receipt["phase"] = phase_result
        receipt["child_launches"] = int("pid" in phase_result)
        write(output / "phase.json", json_bytes(phase_result))
        require(phase_result["complete"] is True and phase_result.get("group_absent") is True
                and receipt["child_launches"] == 1, "unique child phase did not complete")
        result = json.loads(read(output / "results" / "verification.json"))
        validate(result, output / "results" / "case_results.jsonl")
        receipt["result"] = {"native_calls": 830, "vm_calls": 830, "host_rejections": 15,
                            "variant_numerators": ["20085", "20086"], "odds_denominator": "1000",
                            "finite_comparison_passed": True, "word_encoding": "canonical_decimal_strings"}
        require(time.monotonic() <= deadline, "whole deadline before inventory")
        require(cpu_state()["total_observed_cpu_seconds"] <= 20, "aggregate observed CPU budget")
        receipt["passed"] = True
    except BaseException as exc:
        receipt["error"] = {"type": type(exc).__name__, "message": str(exc),
                            "traceback": traceback.format_exc()}
    try:
        if raw is not None:
            receipt["source_after"] = {name: identity(read(sources / name, pin)) for name, pin in PINS.items()}
            require(receipt["source_before"] == receipt["source_after"], "source changed")
        if snapshot is not None and raw is not None:
            for name, pin in PINS.items():
                read(snapshot / name, pin)
        if own is not None:
            require(read(Path(__file__).resolve()) == own, "runner source changed")
            if snapshot is not None:
                require(read(snapshot / "bounded_runner.py") == own, "runner snapshot changed")
    except BaseException as exc:
        receipt["passed"] = False
        receipt["source_recheck_error"] = {"type": type(exc).__name__, "message": str(exc)}
    try:
        inv = inventory(output)
        write(output / "artifact_manifest.json", json_bytes(inv))
        receipt["artifact_manifest"] = identity(read(output / "artifact_manifest.json", cap=FINAL_CAP))
    except BaseException as exc:
        receipt["passed"] = False
        receipt["inventory_error"] = {"type": type(exc).__name__, "message": str(exc)}
    receipt["usage"] = cpu_state()
    receipt["elapsed_before_publication"] = time.monotonic() - START
    if receipt["elapsed_before_publication"] > WALL or receipt["usage"]["total_observed_cpu_seconds"] > 20:
        receipt["passed"] = False
        receipt["late_failure"] = "whole phase wall or aggregate CPU exceeded"
    receipt_path = output / "runner_receipt.json"
    write(receipt_path, json_bytes(receipt))
    print(json.dumps({"passed": receipt["passed"], "child_launches": receipt["child_launches"],
                      "elapsed": time.monotonic() - START, "usage": cpu_state()}), flush=True)
    if time.monotonic() > deadline or cpu_state()["total_observed_cpu_seconds"] > 20:
        receipt["passed"] = False
        receipt["late_failure"] = "post-publication or post-stdout deadline/CPU"
        receipt["usage"] = cpu_state()
        write(receipt_path, json_bytes(receipt), replace=True)
    return 0 if receipt["passed"] else 1


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--sources", type=Path, required=True)
    p.add_argument("--output", type=Path, required=True)
    p.add_argument("--runner-sha256", required=True)
    p.add_argument("--child", action="store_true")
    p.add_argument("--expected-parent", type=int, default=0)
    p.add_argument("--remaining-seconds", type=float, default=0)
    args = p.parse_args()
    if args.child:
        require(math.isfinite(args.remaining_seconds) and 0 < args.remaining_seconds <= WALL, "duration")
        child_mode(args)
    return parent(args)


if __name__ == "__main__":
    raise SystemExit(main())
