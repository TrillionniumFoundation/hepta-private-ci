"""Explicit local Debian13 transport around the unchanged TT native consumer.

One source-only candidate: no CI provenance, no format step, no numerical retry.
"""
import time
START = time.monotonic()
import argparse
import ctypes
import hashlib
import json
import os
from pathlib import Path
import platform
import resource
import signal
import stat
import struct
import sys
import traceback
import types

CLOSURE_BLOB = "8c8304c3ce6f4d0ed8079dd8cd3fae929288ac6e"
RUNNER_BLOB = "bf0d3e65af6165bbc601f2949866a02073b76517"
CI_REFERENCE = "fc588f4f40ec532e27d57aa2ed796dd2ecc2bdda"
PLATFORM_ASSESSMENT = "6d3f232e2fe46c3d5932f80af77d2284e8d84a58"
PERFORMANCE_ASSESSMENT = "397d9900a24492699bb6651c78a7691eebd415ec"
PYTHON_SHA = "ffa91f4fb142089dcfe1b2b874ce8641ef1a6f55c2505b8a81ca687ed7b8e796"
LINKER_SHA = "d2766988b6a1b1d1518cdc09242e726d1f24e151e16410ada3092b11ffd9081b"
WALL, PHASE_END, TOTAL, FINAL_CAP = 90.0, 84.0, 8 << 20, 256 << 10


def require(ok, message):
    if not ok:
        raise ValueError(message)


def identity(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest(),
            "git_blob": hashlib.sha1(b"blob " + str(len(raw)).encode() + b"\0" + raw).hexdigest()}


def read(path, pin=None, cap=2 << 20):
    s = path.lstat()
    require(stat.S_ISREG(s.st_mode) and s.st_nlink == 1 and s.st_size <= cap, "ordinary bounded input")
    raw = path.read_bytes()
    t = path.lstat()
    fields = lambda z: (z.st_dev, z.st_ino, z.st_size, z.st_mtime_ns, z.st_ctime_ns)
    require(fields(s) == fields(t) and len(raw) <= cap, "input changed")
    if pin is not None:
        require(identity(raw) == {k: pin[k] for k in ("bytes", "sha256", "git_blob")}, "source mismatch: " + str(path))
    return raw


def save(path, value, replace=False):
    raw = (json.dumps(value, sort_keys=True, indent=2, allow_nan=False) + "\n").encode()
    require(len(raw) <= FINAL_CAP, "metadata cap")
    with path.open("wb" if replace else "xb") as f:
        f.write(raw)
    return identity(raw)


def platform_record():
    require(sys.platform == "linux" and platform.machine().lower() in ("x86_64", "amd64"),
            "local Linux x86-64 required")
    require(platform.python_version() == "3.12.16" and sys.flags.isolated == 1
            and sys.flags.optimize == 0 and sys.dont_write_bytecode, "pinned isolated Python")
    require(sys.byteorder == "little" and struct.calcsize("P") == struct.calcsize("l") == 8,
            "LP64 little-endian")
    release = platform.freedesktop_os_release()
    require(release.get("ID") == "debian" and release.get("VERSION_ID") == "13",
            "this local profile is Debian13, not Ubuntu/Actions")
    require(not any(k.startswith("HEPTA_") for k in os.environ), "Hepta helper selections must be absent")
    require(not os.environ.get("LD_PRELOAD") and not os.environ.get("LD_LIBRARY_PATH"),
            "loader override outside profile")
    python = Path(sys.executable).resolve(strict=True)
    linker = Path("/usr/bin/ld").resolve(strict=True)
    py_id, ld_id = identity(read(python, cap=32 << 20)), identity(read(linker, cap=4 << 20))
    require(py_id["sha256"] == PYTHON_SHA and ld_id["sha256"] == LINKER_SHA,
            "local interpreter/linker identity changed since admission assessment")
    return {"python": platform.python_version(), "executable": str(python),
            "python_identity": py_id, "linker": str(linker), "linker_identity": ld_id,
            "os_release": release, "kernel": platform.release(), "machine": platform.machine(),
            "libc": list(platform.libc_ver()), "byteorder": sys.byteorder, "pointer_bits": 64,
            "long_bits": 64, "isolated": sys.flags.isolated, "optimize": sys.flags.optimize,
            "dont_write_bytecode": sys.dont_write_bytecode, "github_environment_used": False,
            "removed_github_environment_names": sorted(k for k in os.environ if k.startswith("GITHUB_"))}


def capture(sources, closure_path):
    closure_raw = read(closure_path)
    require(identity(closure_raw)["git_blob"] == CLOSURE_BLOB, "immutable original closure")
    closure = json.loads(closure_raw)
    require(closure["schema"] == "hepta.tt-actual-native.source-closure.v1"
            and len(closure["files"]) == 34 and closure["runner"]["git_blob"] == RUNNER_BLOB,
            "frozen 34-input/runner identity")
    require(set(p.name for p in sources.iterdir()) == set(closure["files"]) | {"bounded_runner.py"},
            "flat source namespace must contain exactly 34 inputs and the original runner")
    raw = {}
    for name, pin in closure["files"].items():
        require(Path(name).name == name and name not in ("", ".", ".."), "flat input name")
        raw[name] = read(sources / name, pin)
    raw["bounded_runner.py"] = read(sources / "bounded_runner.py", closure["runner"])
    require(sum(map(len, raw.values())) == 1811704 and sum(map(len, raw.values())) <= 2 << 20,
            "unchanged full input byte closure")
    return closure_raw, closure, raw


def phase_module(out, closure):
    source = out / "inputs" / "frozen_phase.py"
    raw = read(source, closure["files"]["frozen_phase.py"])
    module = types.ModuleType("frozen_local_tt_phase")
    module.__file__ = str(source)
    exec(compile(raw, module.__file__, "exec", dont_inherit=True), module.__dict__)
    return module


def recheck(args, out, closure_raw, closure, own):
    require(read(args.closure) == closure_raw == read(out / "outer_source" / "SOURCE_CLOSURE.json"),
            "closure changed")
    for name, pin in closure["files"].items():
        read(args.sources / name, pin)
        read(out / "inputs" / name, pin)
    read(args.sources / "bounded_runner.py", closure["runner"])
    read(out / "inputs" / "bounded_runner.py", closure["runner"])
    require(read(Path(__file__).resolve()) == own
            and read(out / "outer_source" / "local_outer.py") == own, "outer source changed")


def exec_inner(args):
    require(args.expected_parent > 1 and os.getppid() == args.expected_parent, "parent identity")
    require(identity(read(Path(__file__).resolve()))["sha256"] == args.adapter_sha256,
            "guardian source identity")
    require(identity(read(args.sources / "bounded_runner.py"))["git_blob"] == RUNNER_BLOB,
            "unchanged inner entry")
    libc = ctypes.CDLL(None, use_errno=True)
    require(libc.prctl(1, signal.SIGKILL, 0, 0, 0) == 0
            and os.getppid() == args.expected_parent, "outer parent-death guard")
    os.execv(sys.executable, [sys.executable, "-I", "-B", str(args.sources / "bounded_runner.py"),
        "--sources", str(args.sources), "--output", str(args.output),
        "--runner-sha256", "0e504b2889d4fd2436d00a42427a4db813add76efa2eaee395d50d1242cc0e8d"])
    raise RuntimeError("exec returned")


def artifact_inventory(out):
    files, total, error = {}, 0, None
    try:
        for p in sorted(out.rglob("*")):
            require(not p.is_symlink(), "artifact symlink")
            if p.is_dir():
                continue
            name = p.relative_to(out).as_posix()
            if name in ("artifact_manifest.json", "outer_receipt.json"):
                continue
            raw = read(p, cap=TOTAL)
            files[name] = identity(raw)
            total += len(raw)
            require(total <= TOTAL - 2 * FINAL_CAP, "complete 8MiB artifact envelope")
    except BaseException as exc:
        error = {"type": type(exc).__name__, "message": str(exc)}
    return {"schema": "hepta.tt-actual-native.local-debian13.inventory.v1", "files": files,
            "payload_bytes": total, "reserved_final_metadata_bytes": 2 * FINAL_CAP,
            "byte_inventory_complete": error is None, "scan_error": error,
            "downloaded_zip_independently_verified": False}


def parent(args):
    out, owned, own, closure_raw, closure = args.output.absolute(), False, None, None, None
    report = {"schema": "hepta.tt-actual-native.local-debian13.outer.v1", "passed": False,
              "attempts": 0, "automatic_retries": 0, "outer_wall_seconds": WALL,
              "inner_wall_seconds": 60, "outer_phase_deadline_seconds": PHASE_END,
              "cleanup_seconds": 2, "archive_cap_bytes": TOTAL,
              "CI_run_id": None, "CI_environment_claimed": False, "actual_just_fmt_invoked": False,
              "numerical_or_model_inputs_changed": False, "old830_replayed": False,
              "inner_resource_cleanup_verified": None, "outer_group_absent": None,
              "source_CI_reference": CI_REFERENCE, "platform_assessment": PLATFORM_ASSESSMENT,
              "performance_assessment": PERFORMANCE_ASSESSMENT,
              "resource_success_not_predicted": True}
    try:
        require(out == out.resolve() and not out.exists() and not out.is_symlink(), "new canonical output")
        require(out.parent.is_dir(), "existing output parent required")
        out.mkdir(mode=0o700)
        owned = True
        args.sources, args.closure = args.sources.resolve(strict=True), args.closure.resolve(strict=True)
        require(out not in args.sources.parents and args.sources not in out.parents and out != args.sources,
                "disjoint source and output directories")
        report["platform"] = platform_record()
        own = read(Path(__file__).resolve())
        require(identity(own)["sha256"] == args.adapter_sha256, "trusted outer SHA")
        closure_raw, closure, raw = capture(args.sources, args.closure)
        report["source_closure"] = identity(closure_raw)
        report["original_input_files"] = 34
        report["original_inputs_plus_runner_bytes"] = sum(map(len, raw.values()))
        (out / "inputs").mkdir()
        (out / "outer_source").mkdir()
        for name, data in raw.items():
            with (out / "inputs" / name).open("xb") as f:
                f.write(data)
        for name, data in (("SOURCE_CLOSURE.json", closure_raw), ("local_outer.py", own)):
            with (out / "outer_source" / name).open("xb") as f:
                f.write(data)
        recheck(args, out, closure_raw, closure, own)
        phase = phase_module(out, closure)
        require(START + PHASE_END - time.monotonic() >= 62, "full inner60+cleanup2 must still fit")
        environment = {k: v for k, v in os.environ.items() if not k.startswith("GITHUB_")}
        argv = [sys.executable, "-I", "-B", str(out / "outer_source" / "local_outer.py"),
                "--exec-inner", "--expected-parent", str(os.getpid()),
                "--sources", str(out / "inputs"), "--output", str(out / "run_01"),
                "--adapter-sha256", args.adapter_sha256]
        report["launch_attempts"] = 1
        report["attempts"] = None
        result = phase.run_phase(argv, environment=environment,
            logs={"stdout": out / "native_0.stdout", "stderr": out / "native_0.stderr"},
            deadline=START + PHASE_END, cap=256 << 10)
        report["attempts"] = int("pid" in result)
        report["phase"] = result
        report["outer_group_absent"] = result.get("group_absent")
        save(out / "native_0.json", result)
        inner_path = out / "run_01" / "runner_receipt.json"
        if inner_path.is_file():
            inner_raw = read(inner_path)
            inner = json.loads(inner_raw)
            report["inner_receipt"] = identity(inner_raw)
            report["inner_resource_cleanup_verified"] = inner.get("phase", {}).get("group_absent") is True
            report["inner_passed"] = inner.get("passed")
            report["inner_usage"] = inner.get("usage")
            report["summary"] = inner.get("result")
        else:
            inner = {}
        require(result["complete"] is True and result.get("group_absent") is True and report["attempts"] == 1,
                "unique outer native phase failed")
        require(inner.get("schema") == "hepta.tt-actual-native.runner.v1"
                and inner.get("passed") is True and inner.get("child_launches") == 1
                and inner.get("phase", {}).get("complete") is True
                and report["inner_resource_cleanup_verified"] is True, "frozen inner did not pass")
        summary = inner["result"]
        require(summary["native_calls"] == summary["vm_calls"] == 2304 and summary["states"] == 1152
                and summary["old_cohort_replayed"] is False and summary["Q_recomputed"] is False
                and summary["accepted"] is False, "original consumer result schema")
        recheck(args, out, closure_raw, closure, own)
        report["passed"] = True
    except BaseException as exc:
        report["error"] = {"type": type(exc).__name__, "message": str(exc), "traceback": traceback.format_exc()}
    if owned:
        try:
            if closure is not None and own is not None:
                recheck(args, out, closure_raw, closure, own)
        except BaseException as exc:
            report["passed"] = False
            report["source_recheck_error"] = {"type": type(exc).__name__, "message": str(exc)}
        try:
            inventory = artifact_inventory(out)
            inventory["outer_group_absent"] = report["outer_group_absent"]
            inventory["inner_resource_cleanup_verified"] = report["inner_resource_cleanup_verified"]
            report["inventory"] = save(out / "artifact_manifest.json", inventory)
            require(inventory["byte_inventory_complete"], "artifact inventory incomplete")
        except BaseException as exc:
            report["passed"] = False
            report["finalization_error"] = {"type": type(exc).__name__, "message": str(exc)}
        usage = resource.getrusage(resource.RUSAGE_SELF)
        report["outer_only_cpu_seconds"] = usage.ru_utime + usage.ru_stime
        report["outer_maxrss_bytes"] = usage.ru_maxrss * 1024
        report["elapsed_before_publication"] = time.monotonic() - START
        if time.monotonic() > START + WALL:
            report["passed"] = False
            report["late_failure"] = "whole outer deadline before publication"
        save(out / "outer_receipt.json", report)
    print(json.dumps({"schema": report["schema"], "passed": report["passed"],
                      "attempts": report["attempts"], "owned_output": owned,
                      "elapsed": time.monotonic() - START}), flush=True)
    if time.monotonic() > START + WALL:
        report["passed"] = False
        report["late_failure"] = "post-publication/stdout deadline"
        if owned:
            save(out / "outer_receipt.json", report, replace=True)
    return 0 if report["passed"] else 1


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--sources", type=Path, required=True)
    parser.add_argument("--closure", type=Path)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--adapter-sha256", required=True)
    parser.add_argument("--exec-inner", action="store_true")
    parser.add_argument("--expected-parent", type=int, default=0)
    args = parser.parse_args()
    if args.exec_inner:
        exec_inner(args)
    require(args.closure is not None, "local SOURCE_CLOSURE path required")
    return parent(args)


if __name__ == "__main__":
    raise SystemExit(main())

