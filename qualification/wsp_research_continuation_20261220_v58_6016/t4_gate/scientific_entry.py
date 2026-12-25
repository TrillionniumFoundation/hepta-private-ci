"""Single admitted entry for the fixed T4/C593 phase-I problem; no retries."""
import sys
sys.dont_write_bytecode = True
sys.stderr.write("gate4_entry_reached\n")
sys.stderr.flush()
import hashlib
import json
import os
from pathlib import Path
import resource
import signal
import stat
import time
import traceback
import types
KEY = "wsp601614-gate4-c593-phase-one-separation-20261221-v1"
START_WALL = time.monotonic()
READS = {"files": 0, "bytes": 0}
DENIED = []

def need(ok, message):
    if not ok:
        raise ValueError(message)

def canon(obj):
    return (json.dumps(obj, sort_keys=True, ensure_ascii=True,
                       separators=(",", ":"), allow_nan=False) + "\n").encode("ascii")

def checked(pin, cap=4194304):
    p = Path(pin["path"])
    need(p.is_absolute() and p.resolve() == p and not p.is_symlink(), "bound canonical input")
    fd = os.open(p, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    with os.fdopen(fd, "rb") as f:
        a = os.fstat(f.fileno())
        need(stat.S_ISREG(a.st_mode) and a.st_nlink == 1 and
             a.st_uid == os.getuid() and 0 <= a.st_size <= cap, "owned regular input")
        raw = f.read(a.st_size + 1)
        b = os.fstat(f.fileno())
    fields = ("st_dev", "st_ino", "st_size", "st_mtime_ns", "st_ctime_ns")
    need(len(raw) == a.st_size and all(getattr(a,k) == getattr(b,k) for k in fields),
         "stable input bytes")
    need(len(raw) == pin["bytes"] and hashlib.sha256(raw).hexdigest() == pin["sha256"],
         "complete input SHA")
    READS["files"] += 1
    READS["bytes"] += len(raw)
    return raw

def save(path, obj):
    raw = canon(obj)
    need(len(raw) <= 1048576, "entry per-file one MiB cap")
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
    try:
        done = 0
        while done < len(raw):
            n = os.write(fd, raw[done:])
            need(n > 0, "entry write progress")
            done += n
        os.fsync(fd)
    finally:
        os.close(fd)
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}

def load_source(name, pin):
    need(name not in sys.modules, "no preloaded task module")
    raw = checked(pin)
    # Real bound origins also serve syntax diagnostics; no task pycache lookup.
    module = types.ModuleType(name)
    module.__file__, module.__package__ = pin["path"], ""
    sys.modules[name] = module
    exec(compile(raw, pin["path"], "exec", dont_inherit=True), module.__dict__)
    return module

def deadline():
    need(time.process_time() < 25.0, "cooperative child CPU25")
    need(time.monotonic() - START_WALL < 35.0, "cooperative entry wall35")

def interrupted(signum, frame):
    raise TimeoutError("frozen entry signal " + str(signum))

def main():
    need(len(sys.argv) == 4, "protocol path, SHA and execution root")
    protocol_path, expected_sha, root_arg = sys.argv[1:]
    p = Path(protocol_path)
    need(p.is_file() and p.stat().st_size <= 1048576, "small protocol")
    raw_protocol = p.read_bytes()
    need(hashlib.sha256(raw_protocol).hexdigest() == expected_sha, "frozen protocol SHA")
    protocol = json.loads(raw_protocol)
    need(protocol["key"] == KEY and protocol["schema"] == "hepta.gate4.execution-protocol.v4",
         "fixed new problem identity")
    root = Path(root_arg)
    need(root_arg == protocol["execution_root"] and root.resolve() == root and
         root.is_dir() and not root.is_symlink(), "fixed execution root")
    entry_root, scientific = root/"entry", root/"scientific"
    for d in (entry_root, scientific):
        s = os.lstat(d)
        need(stat.S_ISDIR(s.st_mode) and s.st_uid == os.getuid() and
             stat.S_IMODE(s.st_mode) == 0o700, "private output subdirectories")
    signal.signal(signal.SIGALRM, interrupted)
    signal.signal(signal.SIGXCPU, interrupted)
    signal.alarm(44)
    result, errors, stages = None, [], []
    store = state = runtime = None
    ending_ok = False
    finish_attempted = False
    counters = {"parent_or_child_additional_processes": 0,
                "model_Actor_DP_training_checkpoint_calls": 0}
    save(entry_root/"ENTRY_BEFORE.json", {
        "key": KEY, "protocol_sha256": expected_sha, "pid": os.getpid(),
        "limits": {n: list(resource.getrlimit(getattr(resource,n))) for n in
                   ("RLIMIT_CPU","RLIMIT_AS","RLIMIT_FSIZE","RLIMIT_CORE","RLIMIT_NOFILE")},
        "entry_wall_clock_start": START_WALL, "child_CPU_already_used": time.process_time(),
        "new_mathematical_work_not_assumed_zero": True})
    try:
        deadline()
        need(checked(protocol["entry"]) == Path(__file__).read_bytes(), "actual entry bytes")
        source_names = ("gate_runtime", "bounded_evidence", "exact_gate_posterior",
                        "phase_one_proposal", "bind_saved_gate_inputs", "fixed_gate_problem")
        need(set(protocol["sources"]) == set(source_names), "exact six task sources")
        for name in source_names:
            checked(protocol["sources"][name])
        metadata = json.loads(checked(protocol["runtime_metadata"], cap=2097152))
        problem = json.loads(checked(protocol["problem_spec"]))
        need(problem["problem_key"] == KEY and problem["targets"] == [330,333,336,339] and
             problem["input_bytes"] == 869830 and problem["LP_calls_max"] == 1,
             "unchanged fixed scientific problem")
        for pin in problem["inputs"].values():
            checked(pin)
        stages.append("all_task_and_data_pins_before")
        runtime = load_source("gate_runtime", protocol["sources"]["gate_runtime"])
        state = runtime.before_import(metadata, deadline)
        boundary = runtime.audit_boundary(str(root), str(p.parent),
                    sorted({str(Path(x["path"]).parent) for x in problem["inputs"].values()}),
                    metadata, DENIED)
        stages.append("runtime_files_before_and_audit")
        sys.path.insert(0, metadata["site_packages"])
        import numpy as np
        import scipy
        from scipy.optimize import linprog
        import threadpoolctl
        numeric = (np, scipy, threadpoolctl)
        loaded = runtime.loaded_profile(state, *numeric, deadline, first=True)
        loaded["audit_boundary"] = boundary
        save(entry_root/"PROFILE_BEFORE.json", loaded)
        stages.append("numerical_profile_before")
        sink_module = load_source("bounded_evidence", protocol["sources"]["bounded_evidence"])
        for name in ("exact_gate_posterior", "phase_one_proposal", "bind_saved_gate_inputs"):
            load_source(name, protocol["sources"][name])
        worker = load_source("fixed_gate_problem", protocol["sources"]["fixed_gate_problem"])
        proposal = sys.modules["phase_one_proposal"]
        need(proposal.OPTIONS == protocol["solver_options"] and
             proposal.OPTIONS == problem["options"], "declared one-solver options")
        store = sink_module.EvidenceStore(str(scientific), KEY, expected_sha)
        store.event("PROBLEM_ENTER", {"rows":597,"dimension":86,"targets":[330,333,336,339]})
        deadline()
        result = worker.run_fixed_problem(problem, checked, np, linprog, deadline, store)
        stages.append("fixed_problem_returned")
        ending_profile = runtime.ending(state, numeric, deadline)
        save(entry_root/"PROFILE_AFTER.json", ending_profile)
        for pin in protocol["sources"].values():
            checked(pin)
        for pin in problem["inputs"].values():
            checked(pin)
        checked(protocol["entry"])
        checked(protocol["problem_spec"])
        checked(protocol["runtime_metadata"], cap=2097152)
        need(hashlib.sha256(p.read_bytes()).hexdigest() == expected_sha, "protocol unchanged")
        need(not DENIED, "zero audit denials")
        deadline()
        ending_ok = True
        stages.append("all_ending_guards_passed")
        result.update(key=KEY, protocol_sha256=expected_sha, ending_guards_passed=True,
                      execution_completed=True, before_after_same_input_and_source=True,
                      child_self_CPU_snapshot=time.process_time(),
                      entry_wall_elapsed=time.monotonic()-START_WALL,
                      resource_scope="child self snapshot; parent independent wait4 is separate")
        finish_attempted = True
        store.finish(result, "completed")
    except BaseException as exc:
        errors.append({"type":type(exc).__name__,"message":str(exc)[:4000],
                       "traceback":traceback.format_exc()[-16000:]})
        if store is not None:
            try:
                if not store.progress_saved:
                    store.save_final_progress({"reason":"entry failed outside worker finalizer",
                                               "complete_mathematical_counter_snapshot_available":False})
                if not store.poisoned and not finish_attempted:
                    finish_attempted = True
                    store.finish({"key":KEY,"status":"EXECUTION_FAILED_OR_INCOMPLETE",
                                  "proved":False,"errors":errors,"ending_guards_passed":False,
                                  "partial_result":result}, "failed")
            except BaseException as close_exc:
                errors.append({"stage":"sink_closeout","type":type(close_exc).__name__,
                               "message":str(close_exc)[:2000]})
    finally:
        closure = None if store is None else store.abort_close()
        signal.alarm(0)
        record = {"schema":"hepta.gate4.entry-result.v4","key":KEY,
                  "protocol_sha256":expected_sha,"overall_passed":ending_ok and not errors,
                  "mathematical_status":None if result is None else result.get("status"),
                  "mathematical_proved":None if result is None else result.get("proved"),
                  "completed_stages":stages,"errors":errors,"audit_denials":DENIED,
                  "reads":dict(READS),"writer_closeout":closure,
                  "child_self_CPU_snapshot":time.process_time(),
                  "entry_wall_elapsed":time.monotonic()-START_WALL,
                  "cost_scope":"whole child CPU snapshot, not independent wait4",
                  "zero_model_budgets":counters}
        save(entry_root/"ENTRY_RESULT.json", record)
        print(json.dumps({"key":KEY,"overall_passed":record["overall_passed"],
                          "mathematical_status":record["mathematical_status"]},sort_keys=True),flush=True)
    return 0 if ending_ok and not errors else 2

if __name__ == "__main__":
    raise SystemExit(main())

