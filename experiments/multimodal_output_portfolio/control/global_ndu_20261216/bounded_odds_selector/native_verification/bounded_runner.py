"""One bounded Linux HIA native engineering execution; retain first outcome."""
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
  },
  "verify_native_selector.py": {
    "bytes": 17505,
    "sha256": "946b784aa0bbed441871038b721728c82377f9c123791a1a5a843b9e5b1b77a3",
    "git_blob": "cc91156ca94216f4d0710a1abcc843d9ccdf6987"
  },
  "frozen_phase.py": {
    "bytes": 5614,
    "sha256": "20baba3f3f348a419fc113b807783d2afa8e0548584d8139b6d3b52800144d71",
    "git_blob": "b6e6ffa8e1fad77d9f23b217582d38409198567e"
  },
  "GATE_PROTOCOL_ZH.md": {
    "bytes": 11649,
    "sha256": "e5ecf92cf9c86b52ae31e32fab754d39a95199dc84ad411b62eaba8071a42bd3",
    "git_blob": "cba1b7649deb1c0286dd9795cded1dd655900359"
  },
  "CONTRACT_ZH.md": {
    "bytes": 9321,
    "sha256": "54530d34d0ec6f35cec1c924f5aef8eb4cc6e62346915e0f705a638434f0f2d2",
    "git_blob": "302fce438dfd3d5d6be23adad201d4da0471bba9"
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
        str(args.sources / "verify_native_selector.py"), "--root", str(args.sources),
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
    return {"schema": "ndu-hia-native-artifact-inventory-v1", "files": rows,
            "payload_bytes": total, "reserved_final_metadata_bytes": 2 * FINAL_CAP,
            "downloaded_artifact_verified": False}


def validate(result, case_path):
    require(result["schema"] == "ndu-hia-odds-native-verification-v1" and result["passed"] is True,
            "actual verification failed or missing")
    require(result["native_calls"] == result["vm_calls"] == 830
            and result["native_call_attempts"] == result["vm_call_attempts"] == 830
            and len(result["variants"]) == 2 and len(result["host_rejections"]) == 15,
            "actual fixed totals")
    for v, odds in zip(result["variants"], (20, 21)):
        require(v["odds"] == odds and v["native_calls"] == v["vm_calls"] == 415
                and v["native_call_attempts"] == v["vm_call_attempts"] == 415
                and v["valid"] == 380 and v["invalid"] == 35 and v["ratio_ties"] == 12,
                "actual variant totals")
        require(v["build"]["status"] == "native_emitted_not_executed"
                and v["build"]["claims"]["backend_refinement_proved"] is False
                and v["build"]["claims"]["self_hosted"] is False, "ordinary backend scope")
    require(result["source_before"] == result["source_after"]
            == {n: PINS[n] for n in ("upstream_bundle.json", "exact_oracle.py",
                "bounded_odds_r20.hepta", "bounded_odds_r20.core.json",
                "bounded_odds_r21.hepta", "bounded_odds_r21.core.json")}, "actual source closure")
    rows = read(case_path).splitlines()
    require(len(rows) == 830, "complete raw per-case rows")
    seen = set()
    for raw in rows:
        row = json.loads(raw)
        pair = row["odds"], row["case"]["id"]
        require(pair not in seen and pair[0] in (20, 21), "duplicate case row")
        seen.add(pair)
        require(row["native_word"] == row["vm"]["result"] == row["expected"]["packed"]
                and row["vm"]["steps"] == 172, "actual raw row mismatch")


def parent(args):
    deadline = START + WALL
    receipt = {"schema": "ndu-hia-native-runner-v1", "passed": False, "child_launches": 0,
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
                            "variants": [20, 21], "finite_comparison_passed": True}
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
