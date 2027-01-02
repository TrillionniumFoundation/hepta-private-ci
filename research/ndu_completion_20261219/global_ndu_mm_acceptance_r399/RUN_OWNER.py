"""One local bounded fixed-30 run. No H, provider, model, Rust or activation."""
import hashlib
import json
import os
from pathlib import Path
import resource
import signal
import stat
import subprocess
import sys
import time

NAMES = (
    "cell_terminal_law.py", "cell_global_mm_adapter.py", "mm_acceptance.py",
    "joint_moment_state.py", "test_cell_global_mm_adapter.py",
    "retained_qualification.py", "qualification_io.py", "RUN_OWNER.py",
)


def bootstrap_read(path, cap):
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW)
    error, parts, size = None, [], 0
    try:
        meta = os.fstat(fd)
        if not stat.S_ISREG(meta.st_mode) or meta.st_nlink != 1 or meta.st_size > cap:
            raise ValueError("bounded regular bootstrap source required")
        while True:
            part = os.read(fd, min(65536, cap + 1 - size))
            if not part:
                break
            size += len(part)
            if size > cap:
                raise ValueError("bootstrap byte cap")
            parts.append(part)
    except BaseException as caught:
        error = caught
    try:
        os.close(fd)
    except BaseException as caught:
        if error is None:
            error = caught
        else:
            error.add_note("secondary close: " + type(caught).__name__ + ": " + str(caught))
    if error is not None:
        raise error
    return b"".join(parts)


def stop(signum, frame):
    raise TimeoutError("owner limit signal " + str(signum))


def source_identity(directory, config):
    result = {}
    for name in NAMES:
        raw, identity = read_regular(directory / name, 32768)
        if pin(raw) != config["source_pins"][name]:
            raise ValueError("frozen source mismatch: " + name)
        result[name] = {"pin": pin(raw), "identity": identity}
    return result


def python_identity(config):
    real = os.path.realpath(sys.executable)
    raw, identity = read_regular(real, 32 << 20, allow_hardlinks=True)
    value = {"realpath": real, "version": list(sys.version_info), "pin": pin(raw)}
    if value != config["python"]:
        raise ValueError("current Python profile mismatch")
    return {**value, "identity": identity, "flags": {
        name: getattr(sys.flags, name) for name in ("isolated", "no_site", "dont_write_bytecode", "optimize")}}


def worker(root, config):
    resource.setrlimit(resource.RLIMIT_AS, (512 << 20, 512 << 20))
    resource.setrlimit(resource.RLIMIT_CPU, (60, 70))
    resource.setrlimit(resource.RLIMIT_FSIZE, (1 << 20, 1 << 20))
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
    signal.signal(signal.SIGALRM, stop)
    signal.signal(signal.SIGTERM, stop)
    signal.signal(signal.SIGXCPU, stop)
    signal.alarm(90)
    evidence, state = Evidence(root), {}
    report = {"schema": "hepta.cell-mm.fixed30.worker.v2", "passed": False,
              "first_error": None, "secondary_errors": [], "qualification": None}
    before, module = None, None
    try:
        report["python_observed"] = python_identity(config)
        before = source_identity(root / "sources", config)
        evidence.put("SOURCES.before.json", encode(before))
        import retained_qualification as module
        for name in NAMES[:5]:
            imported = sys.modules[name[:-3]]
            if Path(imported.__file__) != root / "sources" / name:
                raise ValueError("candidate import path mismatch")
        returned = module.run(config["fixed_menu"], evidence, state)
        if returned is not state or state.get("status") != "COMPLETE":
            raise ValueError("qualification state/return contract")
    except BaseException as error:
        report["first_error"] = describe(error)
    finally:
        signal.alarm(0)
        try:
            after = source_identity(root / "sources", config)
            evidence.put("SOURCES.after.json", encode(after))
            if before != after:
                raise ValueError("source identity changed across candidate calls")
        except BaseException as error:
            if report["first_error"] is None:
                report["first_error"] = describe(error)
            else:
                report["secondary_errors"].append(describe(error))
        try:
            report["qualification"] = module.wire(state) if module is not None else state
            report["counts"] = state.get("totals")
            report["qualification_status"] = state.get("status")
            report["writes_before_result"] = evidence.writes
            report["passed"] = (report["first_error"] is None and state.get("status") == "COMPLETE"
                                and state.get("totals") == config["fixed_menu"]["totals"])
            receipt = evidence.put("WORKER_RESULT.json", encode(report))
        except BaseException as error:
            prior = report["first_error"]
            report["passed"] = False
            footer = {"stage": "WORKER_RESULT_retention", "prior_first_error": prior,
                      "retention_error": describe(error), "complete_result_saved": False}
            sys.stderr.buffer.write(encode(footer))
            sys.stderr.flush()
            return 1
    sys.stdout.buffer.write(encode({"worker_passed": report["passed"], "result": receipt}))
    sys.stdout.flush()
    return 0 if report["passed"] else 1


def launch(root, config, config_raw, source_root):
    os.mkdir(root, 0o700)  # Sole launch ownership. Never accept an existing run root.
    for name in ("sources", "calls", "methods"):
        os.mkdir(root / name, 0o700)
    evidence = Evidence(root)
    report = {"schema": "hepta.cell-mm.fixed30.launcher.v2", "passed": False,
              "first_error": None, "secondary_errors": [], "child": None,
              "model_calls": 0, "H_calls": 0, "Rust_calls": 0, "policy_activation": False}
    process, streams = None, []
    python_before = None
    try:
        if os.statvfs(root).f_bavail * os.statvfs(root).f_frsize < 256 << 20:
            raise ValueError("256 MiB actual output filesystem free-space floor")
        evidence.put("CONFIG.original.json", config_raw)
        python_before = python_identity(config)
        evidence.put("PYTHON.before.json", encode(python_before))
        original_sources = source_identity(source_root, config)
        for name in NAMES:
            raw, _ = read_regular(source_root / name, 32768)
            evidence.put("sources/" + name, raw)
        if source_identity(source_root, config) != original_sources:
            raise ValueError("source changed while making private execution copy")
        evidence.put("START.json", encode({"run_id": config["run_id"], "config_pin": pin(config_raw),
            "root": str(root), "pid": os.getpid(), "monotonic": time.monotonic(),
            "original_source_identity": original_sources, "affinity": sorted(os.sched_getaffinity(0))}))
        for name in ("CHILD.stdout", "CHILD.stderr"):
            streams.append(os.open(root / name, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600))
        argv = [sys.executable, "-I", "-B", "-S", str(root / "sources" / "RUN_OWNER.py"),
                "worker", str(root / "CONFIG.original.json"), pin(config_raw)["sha256"]]
        process = subprocess.Popen(argv, cwd=root, stdin=subprocess.DEVNULL,
                                   stdout=streams[0], stderr=streams[1], start_new_session=True, close_fds=True)
        report["child"] = {"pid": process.pid, "argv": argv, "terminal_known": False, "exit_code": None}
        code = process.wait(timeout=105)
        report["child"].update(terminal_known=True, exit_code=code)
        if code != 0:
            raise RuntimeError("fixed-30 worker failed with exit " + str(code))
    except BaseException as error:
        report["first_error"] = describe(error)
    finally:
        if process is not None and process.poll() is None:
            try:
                os.killpg(process.pid, signal.SIGTERM)
                try:
                    process.wait(timeout=3)
                except subprocess.TimeoutExpired:
                    os.killpg(process.pid, signal.SIGKILL)
                    process.wait(timeout=5)
            except BaseException as error:
                report["secondary_errors"].append(describe(error))
        if process is not None and process.poll() is not None:
            report["child"].update(terminal_known=True, exit_code=process.returncode)
        for fd in streams:
            for operation in (os.fsync, os.close):
                try:
                    operation(fd)
                except BaseException as error:
                    if report["first_error"] is None:
                        report["first_error"] = describe(error)
                    else:
                        report["secondary_errors"].append(describe(error))
        try:
            if process is None or not report["child"]["terminal_known"]:
                raise RuntimeError("no quiescent child for final census")
            python_after = python_identity(config)
            evidence.put("PYTHON.after.json", encode(python_after))
            if python_before != python_after:
                raise ValueError("Python executable changed during qualification")
            raw, _ = read_regular(root / "WORKER_RESULT.json", 1 << 20)
            result = json.loads(raw)
            report["worker_result"] = pin(raw)
            report["worker_counts"] = result.get("counts")
            report["census_before_launcher_result"] = evidence.census()
            required = {"sources/" + name for name in NAMES}
            required.update({"CONFIG.original.json", "START.json", "PYTHON.before.json",
                             "PYTHON.after.json", "SOURCES.before.json", "SOURCES.after.json",
                             "WORKER_RESULT.json", "CHILD.stdout", "CHILD.stderr"})
            required.update("calls/%02d.%s.json" % (i, kind) for i in range(30) for kind in ("INPUT", "OUTCOME"))
            required.update("methods/%02d.json" % i for i in range(8))
            if {row["name"] for row in report["census_before_launcher_result"]["files"]} != required:
                raise ValueError("fixed complete evidence inventory mismatch")
            if not result.get("passed") or result.get("qualification_status") != "COMPLETE":
                raise ValueError("worker result does not admit fixed qualification")
            if result.get("counts") != config["fixed_menu"]["totals"]:
                raise ValueError("saved worker counts mismatch")
            if os.statvfs(root).f_bavail * os.statvfs(root).f_frsize < 256 << 20:
                raise ValueError("after-run actual output filesystem free-space floor")
        except BaseException as error:
            if report["first_error"] is None:
                report["first_error"] = describe(error)
            else:
                report["secondary_errors"].append(describe(error))
        report["passed"] = (report["first_error"] is None and not report["secondary_errors"]
                            and report["child"] is not None and report["child"]["terminal_known"]
                            and report["child"]["exit_code"] == 0)
        report["writes_before_result"] = evidence.writes
        try:
            receipt = evidence.put("LAUNCHER_RESULT.json", encode(report))
            final_census = evidence.census() if report["child"] is not None and report["child"]["terminal_known"] else None
        except BaseException as error:
            sys.stderr.buffer.write(encode({"stage": "LAUNCHER_RESULT_retention",
                "prior_first_error": report["first_error"], "retention_error": describe(error),
                "complete_result_saved": False}))
            sys.stderr.flush()
            return 1
    sys.stdout.buffer.write(encode({"passed": report["passed"], "result": receipt,
        "complete_census_files": len(final_census["files"]) if final_census is not None else None,
        "complete_census_bytes": final_census["bytes"] if final_census is not None else None}))
    sys.stdout.flush()
    return 0 if report["passed"] else 1


if __name__ == "__main__":
    os.umask(0o077)
    resource.setrlimit(resource.RLIMIT_AS, (1 << 30, 1 << 30))
    resource.setrlimit(resource.RLIMIT_FSIZE, (1 << 20, 1 << 20))
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
    if len(sys.argv) != 4 or sys.argv[1] not in ("launch", "worker"):
        raise ValueError("exact launch/worker argv required")
    if not (sys.flags.isolated and sys.flags.no_site and sys.flags.dont_write_bytecode) or sys.flags.optimize:
        raise ValueError("normal isolated non-optimized Python flags required")
    mode, config_path, expected = sys.argv[1], Path(sys.argv[2]), sys.argv[3]
    config_raw = bootstrap_read(config_path, 32768)
    if hashlib.sha256(config_raw).hexdigest() != expected:
        raise ValueError("exact config byte pin")
    config = json.loads(config_raw)
    if config["schema"] != "hepta.cell-mm.fixed30.local-config.v2" or tuple(config["source_pins"]) != NAMES:
        raise ValueError("fixed profile/source menu")
    if config["fixed_menu"]["totals"] != {"comparisons": 30, "returns": 15, "refusals": 15,
                                         "core_returns": 13, "core_refusals": 1, "unknown_holds": 2}:
        raise ValueError("fixed30 totals")
    source_root = Path(config["source_root"]) if mode == "launch" else config_path.parent / "sources"
    if Path(__file__) != source_root / "RUN_OWNER.py":
        raise ValueError("entry point path binding")
    for name in NAMES:
        raw = bootstrap_read(source_root / name, 32768)
        if {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()} != config["source_pins"][name]:
            raise ValueError("bootstrap source pin: " + name)
    sys.path.insert(0, str(source_root))
    from qualification_io import Evidence, describe, encode, pin, read_regular
    root = Path(config["output_root"])
    if root != Path(config["source_root"]) / "actual":
        raise ValueError("exclusive output path binding")
    parent = os.lstat(config["source_root"])
    if not stat.S_ISDIR(parent.st_mode) or parent.st_uid != os.geteuid() or stat.S_IMODE(parent.st_mode) != 0o700:
        raise ValueError("private task-owned source parent")
    if config["cpu_id"] not in os.sched_getaffinity(0):
        raise ValueError("frozen CPU outside current allowed affinity")
    os.sched_setaffinity(0, {config["cpu_id"]})
    if mode == "worker":
        os.chdir(root)
        raise SystemExit(worker(root, config))
    resource.setrlimit(resource.RLIMIT_CPU, (15, 70))  # Child can lower to (60, 70).
    signal.signal(signal.SIGXCPU, stop)
    signal.signal(signal.SIGALRM, stop)
    signal.signal(signal.SIGTERM, stop)
    signal.alarm(120)
    try:
        code = launch(root, config, config_raw, source_root)
    finally:
        signal.alarm(0)
    raise SystemExit(code)
