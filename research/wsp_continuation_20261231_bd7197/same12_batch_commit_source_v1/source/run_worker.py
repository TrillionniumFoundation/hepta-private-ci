"""Fresh single worker. Activated only through the Root-admitted once owner."""
import argparse
import hashlib
import importlib
import os
from pathlib import Path
import resource
import signal
import sys
import threading
import time
import traceback
import types

def load_control(package, expected):
    path = Path(package)/"source/control.py"
    fd = os.open(path, os.O_RDONLY|os.O_NOFOLLOW)
    try:
        raw = b""
        while True:
            part = os.read(fd, 65536)
            if not part: break
            raw += part
            if len(raw) > 65536: raise ValueError("CONTROL_SIZE")
    finally:
        os.close(fd)
    if hashlib.sha256(raw).hexdigest() != expected: raise ValueError("CONTROL_PIN")
    module = types.ModuleType("same12_control")
    module.__file__ = str(path); sys.modules[module.__name__] = module
    exec(compile(raw, str(path), "exec"), module.__dict__)
    return module

def limits(C, started):
    def exit_now(signum, frame):
        os._exit(124 if signum == signal.SIGALRM else 152 if signum == signal.SIGXCPU else 143)
    for sig in (signal.SIGALRM, signal.SIGXCPU, signal.SIGTERM):
        signal.signal(sig, exit_now)
    def lower_exact(kind, requested):
        current = resource.getrlimit(kind)
        C.need(all(old == resource.RLIM_INFINITY or old >= new for old, new in zip(current, requested)),
               "INHERITED_EXTERNAL_LIMIT_TOO_SMALL")
        resource.setrlimit(kind, requested)
    lower_exact(resource.RLIMIT_CPU, (C.RESOURCE["worker_cpu_soft"], C.RESOURCE["worker_cpu_hard"]))
    lower_exact(resource.RLIMIT_AS, (C.RESOURCE["worker_as_bytes"], C.RESOURCE["worker_as_bytes"]))
    lower_exact(resource.RLIMIT_FSIZE, (C.RESOURCE["file_bytes"], C.RESOURCE["file_bytes"]))
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
    limits = resource.getrlimit(resource.RLIMIT_NOFILE)
    lowered = tuple(64 if v == resource.RLIM_INFINITY else min(64, v) for v in limits)
    C.need(min(lowered) >= 16, "INHERITED_NOFILE_MINIMUM")
    resource.setrlimit(resource.RLIMIT_NOFILE, lowered)
    current = os.getpriority(os.PRIO_PROCESS, 0)
    if current < C.RESOURCE["minimum_nice"]:
        os.nice(C.RESOURCE["minimum_nice"] - current)
    signal.setitimer(signal.ITIMER_REAL, max(.001, started+C.RESOURCE["worker_exit_observation_seconds"]-time.monotonic()))
    signal.pthread_sigmask(signal.SIG_UNBLOCK, {signal.SIGALRM, signal.SIGXCPU, signal.SIGTERM})

def load_module(C, package, freeze, name, relative):
    raw = C.read(Path(package)/relative, freeze["files"][relative])
    module = types.ModuleType(name); module.__file__ = str(Path(package)/relative)
    sys.modules[name] = module
    exec(compile(raw, module.__file__, "exec"), module.__dict__)
    return module

def forbid_extra_work(output):
    root = Path(output).resolve()
    def hook(event, args):
        if event in ("subprocess.Popen", "os.system", "os.fork", "os.forkpty", "os.posix_spawn",
                     "os.exec", "socket.__new__", "socket.connect", "socket.bind"):
            raise RuntimeError("NO_WORKER_SUBPROCESS_OR_NETWORK")
        if event == "open" and type(args[0]) in (str, bytes):
            mode = args[1] if len(args) > 1 else None
            flags = args[2] if len(args) > 2 and type(args[2]) is int else 0
            writing = (type(mode) is str and any(c in mode for c in "wax+")) or bool(flags & (os.O_WRONLY|os.O_RDWR|os.O_CREAT|os.O_TRUNC))
            if writing:
                name = os.fsdecode(args[0])
                candidate = Path(name).absolute()
                if candidate != root and root not in candidate.parents:
                    raise RuntimeError("NO_WORKER_WRITE_OUTSIDE_ACTUAL_ONCE")
    sys.addaudithook(hook)

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--package", required=True)
    parser.add_argument("--config-sha", required=True)
    parser.add_argument("--control-sha", required=True)
    args = parser.parse_args()
    started = time.monotonic()
    C = load_control(args.package, args.control_sha)
    limits(C, started)
    package = C.safe_path(args.package)
    out = package/"actual_once"
    control_out = out/"control"
    science_out = out/"science"
    C.need(control_out.is_dir() and not science_out.exists(), "OWNER_CREATED_FRESH_NAMESPACE")
    science_out.mkdir(mode=0o700); C.fsync_dir(out)
    counters, imports, evidence = {}, [], None
    metrics, performance_descriptor = None, None
    cfg = inputs = freeze = runtime = runtime_before = source_before = entry_before = R = None
    status, error, result = "FAILED", None, None
    post_ok = False
    try:
        C.need(threading.active_count() == 1, "FRESH_SINGLE_PYTHON_THREAD")
        cfg, inputs, freeze, source_before, admission, runtime = C.bind(package, args.config_sha)
        entry_before = C.read(cfg["entry_path"], {"bytes": cfg["entry_source_bytes"], "sha256": cfg["entry_source_sha256"]},
                              262144)
        C.read(__file__, freeze["files"]["source/run_worker.py"])
        C.create(control_out/"WORKER_INTENT.private.json", C.json_bytes({
            "schema": "hepta.same12.worker-intent.v5", "execution_id": C.KEY,
            "configuration_sha256": args.config_sha, "pid": os.getpid(),
            "source_freeze_sha256": cfg["source_freeze_sha256"],
            "root_admission": C.digest(inputs["ROOT_ADMISSION.json"]),
            "worker_start_monotonic": started, "input_bytes_hashed_before_task_import": True,
            "storage_at_worker_read": C.storage_observation(package)}))
        R = load_module(C, package, freeze, "same12_runtime_probe", "source/runtime_probe.py")
        runtime_before = R.capture(C, runtime, package, check_identity=False)
        C.create(control_out/"RUNTIME_BEFORE.private.json", C.json_bytes(runtime_before))
        C.need(runtime_before["files_equal"] and runtime_before["identity_equal"]
               and not runtime_before["unfrozen_file_origins"]
               and not runtime_before["unfrozen_dynamic_modules"], "RUNTIME_BEFORE_QUALIFIED")
        C.create(control_out/"SOURCE_BEFORE.private.json", C.json_bytes(source_before))
        forbid_extra_work(out)
        loader = C.TaskLoader(package, freeze, imports)
        sys.meta_path.insert(0, loader)
        a_module = importlib.import_module("same12pkg.rational")
        codec = importlib.import_module("same12pkg.evidence_codec")
        instrumentation = importlib.import_module("same12pkg.phase_metrics")
        metrics = instrumentation.PhaseMetrics()
        evidence = codec.DurableTokenEvidence(C, science_out, a_module.wire, metrics)
        science = importlib.import_module("same12pkg.science")
        result = science.run(inputs["ORIGINAL_STAGE_A.zip"],
                             started+C.RESOURCE["worker_work_seconds"],
                             evidence, counters)
        C.need(time.monotonic() < started+C.RESOURCE["worker_work_seconds"], "WORKER_WORK_TIME_GATE")
        evidence.save("RESULT.private.json", result)
        C.need(result["both_fixed_arms_resolved"] is True, "TWO_FIXED_ARM_RESOLUTION")
        status = "SUCCEEDED"
    except Exception as exc:
        error = {"type": type(exc).__name__, "message": str(exc)[:4096],
                 "traceback": traceback.format_exc()[-24576:],
                 "counts": dict(counters), "status": "FAILED_NO_RETRY"}
        try:
            C.create(control_out/"FAILURE.private.json", C.json_bytes(error))
        except Exception:
            pass
    finally:
        evidence_summary = None
        try:
            if evidence is not None:
                evidence_summary = evidence.close()
        except Exception as exc:
            status = "FAILED"; error = error or {"type": type(exc).__name__, "message": str(exc)[:4096]}
            # No IO/retry in this prefix report. The failed final commit cannot
            # erase the last acknowledged checkpoint or promote a partial tail.
            if evidence is not None:
                try:
                    evidence_summary = evidence.failure_state()
                except Exception as prefix_error:
                    evidence_summary = {"authoritative_success": False,
                        "prefix_report_unavailable": type(prefix_error).__name__[:80],
                        "complete_and_durable_frontiers_unknown": True}
        if metrics is not None:
            try:
                performance_raw = C.json_bytes(metrics.snapshot())
                C.need(len(performance_raw) <= 65536, "FINAL_PERFORMANCE_SNAPSHOT_CAP")
                performance_descriptor = C.create(
                    control_out/"PERFORMANCE_FINAL.private.json", performance_raw, maximum=65536)
            except Exception as exc:
                status = "FAILED"
                error = error or {"type": type(exc).__name__, "message": str(exc)[:4096]}
        if cfg is not None and runtime is not None and R is not None:
            try:
                after = R.capture(C, runtime, package, check_identity=False)
                # Persist actual AFTER and differences before any identity rejection.
                C.create(control_out/"RUNTIME_AFTER.private.json", C.json_bytes(after))
                runtime_diff = {k: {"before": runtime_before.get(k) if runtime_before else None, "after": after[k]}
                                for k in ("stable_identity", "observed_file_manifest")
                                if runtime_before is None or runtime_before.get(k) != after[k]}
                C.create(control_out/"RUNTIME_DIFF.private.json", C.json_bytes(runtime_diff))
                source_after = C.source_check(package, freeze, verify=False)
                C.create(control_out/"SOURCE_AFTER.private.json", C.json_bytes(source_after))
                input_after = {n: C.digest(C.read(cfg["private_input_root"]+"/"+n)) for n in C.INPUT_NAMES}
                C.create(control_out/"INPUTS_AFTER.private.json", C.json_bytes(input_after))
                entry_after = C.read(cfg["entry_path"], maximum=262144)
                self_after = C.read(__file__)
                entry_report = {"entry": C.digest(entry_after), "worker": C.digest(self_after),
                    "entry_bytes_equal": entry_after == entry_before,
                    "worker_bytes_equal": C.digest(self_after) == freeze["files"]["source/run_worker.py"]}
                C.create(control_out/"ENTRY_AFTER.private.json", C.json_bytes(entry_report))
                C.need(after["files_equal"] and after["identity_equal"]
                       and not after["unfrozen_file_origins"] and not after["unfrozen_dynamic_modules"]
                       and not runtime_diff, "RUNTIME_AFTER_IDENTITY")
                C.need(source_after == source_before and input_after == cfg["inputs"]
                       and entry_report["entry_bytes_equal"] and entry_report["worker_bytes_equal"],
                       "SOURCE_INPUT_ENTRY_AFTER_IDENTITY")
                post_ok = True
            except Exception as exc:
                status = "FAILED"
                try:
                    C.create(control_out/"POSTCHECK_FAILURE.private.json",
                        C.json_bytes({"type": type(exc).__name__, "message": str(exc)[:4096],
                                      "partial_after_files_retained": True}))
                except Exception:
                    pass
        else:
            status = "FAILED"
        terminal = {"schema": "hepta.same12.worker-terminal.v5", "execution_id": C.KEY,
            "status": status, "intended_exit_code": 0 if status == "SUCCEEDED" and post_ok else 1,
            "counts": dict(counters), "task_imports": imports, "post_identity_pass": post_ok,
            "evidence": evidence_summary, "performance_final": performance_descriptor,
            "performance_snapshot_precedes_its_own_write_and_postcheck": True,
            "elapsed_before_terminal_seconds": time.monotonic()-started,
            "cpu_before_terminal_seconds": time.process_time(),
            "terminal_is_not_authoritative_external_exit": True,
            "hard_signal_exit_may_omit_this_file": True}
        C.create(control_out/"WORKER_TERMINAL.private.json", C.json_bytes(terminal))
        C.fsync_dir(control_out); C.fsync_dir(science_out); C.fsync_dir(out)
    return terminal["intended_exit_code"]

if __name__ == "__main__":
    raise SystemExit(main())
