"""One frozen R2 qualification process. No subprocess, retry, or model call."""
import argparse
import contextlib
import hashlib
import json
import os
from pathlib import Path
import resource
import signal
import sys
import threading
import time
import traceback
import types

LIMIT = 16 << 20

def pin(path):
    body = path.read_bytes()
    return {"bytes": len(body), "sha256": hashlib.sha256(body).hexdigest()}

def save(path, value):
    body = (json.dumps(value, ensure_ascii=False, indent=2, allow_nan=False) + "\n").encode()
    with path.open("xb") as handle:
        handle.write(body)
        handle.flush()
        os.fsync(handle.fileno())

def checked_inputs(root, plan):
    observed = []
    seen = set()
    for item in plan["inputs"]:
        relative = Path(item["path"])
        if relative.is_absolute() or ".." in relative.parts or item["path"] in seen:
            raise ValueError("invalid or repeated frozen input path")
        seen.add(item["path"])
        path = root / relative
        if path.is_symlink() or not path.is_file():
            raise ValueError("frozen input must be a regular file")
        actual = pin(path)
        if actual != {"bytes": item["bytes"], "sha256": item["sha256"]}:
            raise ValueError("frozen input identity: " + item["path"])
        observed.append({"path": item["path"], **actual})
    required = {"run_once_r2.py", "qualify_reader_r2.py", "independent_byte_oracle_r2.py",
                "source/reader.py", "source/artifacts.py", "inputs/MODEL0.npz", "inputs/MODEL1.npz"}
    if seen != required:
        raise ValueError("exact seven-input source/data closure required")
    return observed

def inventory(root):
    entries = []
    for path in sorted(root.rglob("*")):
        if path.is_symlink():
            raise ValueError("unexpected output symlink")
        if path.is_file():
            entries.append({"path": str(path.relative_to(root)), **pin(path)})
    total = sum(item["bytes"] for item in entries)
    if total > LIMIT:
        raise ValueError("post-write directory acceptance cap")
    return {"files": entries, "total_bytes": total}

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--plan", type=Path, required=True)
    parser.add_argument("--plan-sha256", required=True)
    parser.add_argument("--attempt-dir", type=Path, required=True)
    args = parser.parse_args()
    root = args.plan.parent.resolve()
    plan_bytes = args.plan.read_bytes()
    if hashlib.sha256(plan_bytes).hexdigest() != args.plan_sha256:
        raise ValueError("frozen plan identity")
    plan = json.loads(plan_bytes)
    attempt = args.attempt_dir
    if not attempt.is_absolute() or attempt.parent.resolve() != root or attempt.name != "actual-r2-once":
        raise ValueError("fixed attempt directory")
    attempt.mkdir(exist_ok=False)
    started = time.monotonic_ns()
    save(attempt / "INTENT.json", {
        "schema": "a053.pinned-reader.r2-once.intent.v1",
        "argv": sys.argv, "pid": os.getpid(), "plan_sha256": args.plan_sha256,
        "candidate_executions_at_intent": 0,
        "limits": {"cpu_seconds": [15,18], "address_space_per_process_bytes": 1 << 30,
                   "wall_signal_seconds": 30, "single_file_bytes": LIMIT,
                   "directory_postwrite_acceptance_bytes": LIMIT, "cpu_count": 1},
        "scope": "One process; one bounded daemon test thread; no network or subprocess.",
        "timeout_rule": "SIGALRM uses the OS default. Hard timeout may leave only partial evidence; authoritative tool exit is separate.",
    })
    signal.signal(signal.SIGALRM, signal.SIG_DFL)
    signal.alarm(30)
    resource.setrlimit(resource.RLIMIT_AS, (1 << 30, 1 << 30))
    resource.setrlimit(resource.RLIMIT_CPU, (15, 18))
    resource.setrlimit(resource.RLIMIT_FSIZE, (LIMIT, LIMIT))
    cpu = min(os.sched_getaffinity(0))
    os.sched_setaffinity(0, {cpu})
    for name in ("OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS", "MKL_NUM_THREADS",
                 "NUMEXPR_NUM_THREADS", "VECLIB_MAXIMUM_THREADS"):
        os.environ[name] = "1"
    failure = None
    summary = None
    before = None
    after = None
    after_error = None
    outputs = None
    code = 1
    try:
        before = checked_inputs(root, plan)
        save(attempt / "INPUTS_BEFORE.json", before)
        save(attempt / "ENVIRONMENT.json", {
            "python": sys.version, "executable": sys.executable,
            "python_executable_pin": pin(Path(sys.executable)),
            "affinity": sorted(os.sched_getaffinity(0)),
            "RLIMIT_AS": list(resource.getrlimit(resource.RLIMIT_AS)),
            "RLIMIT_CPU": list(resource.getrlimit(resource.RLIMIT_CPU)),
            "RLIMIT_FSIZE": list(resource.getrlimit(resource.RLIMIT_FSIZE)),
            "native_tasks_before": len(list(Path("/proc/self/task").iterdir())),
            "blas_thread_configuration": 1, "isolated_interpreter": bool(sys.flags.isolated),
        })
        name = "a053_fixed_reader_r2_qualifier"
        if name in sys.modules:
            raise RuntimeError("qualifier already imported")
        module = types.ModuleType(name)
        module.__file__ = str(root / "qualify_reader_r2.py")
        sys.modules[name] = module
        source = (root / "qualify_reader_r2.py").read_bytes()
        with (attempt / "STDOUT.txt").open("x") as stdout, (attempt / "STDERR.txt").open("x") as stderr:
            with contextlib.redirect_stdout(stdout), contextlib.redirect_stderr(stderr):
                exec(compile(source, module.__file__, "exec"), module.__dict__)
                summary = module.run(root, attempt / "outputs", plan)
        if summary["failure"] is not None or summary["groups_passed"] != 8:
            raise RuntimeError("qualification did not complete all eight groups")
        after = checked_inputs(root, plan)
        save(attempt / "INPUTS_AFTER.json", after)
        if before != after:
            raise RuntimeError("frozen inputs changed")
        outputs = inventory(attempt)
        code = 0
    except BaseException as exc:
        failure = {"type": type(exc).__name__, "message": str(exc),
                   "traceback": traceback.format_exc()}
        save(attempt / "FAILURE.json", failure)
    finally:
        if after is None:
            try:
                after = checked_inputs(root, plan)
                save(attempt / "INPUTS_AFTER.json", after)
            except BaseException as exc:
                after_error = {"type": type(exc).__name__, "message": str(exc)}
        remaining = [t.name for t in threading.enumerate() if t is not threading.current_thread()]
        native_tasks = len(list(Path("/proc/self/task").iterdir()))
        elapsed = time.monotonic_ns() - started
        usage = resource.getrusage(resource.RUSAGE_SELF)
        if remaining or native_tasks != 1 or elapsed > 30_000_000_000 or after_error:
            code = 1
        result = {
            "schema": "a053.pinned-reader.r2-once.result.v1",
            "returncode_before_final_stores": code, "failure": failure,
            "summary": summary, "inputs_identical": before is not None and before == after,
            "input_after_error": after_error, "elapsed_ns_before_final_stores": elapsed,
            "remaining_python_threads": remaining, "native_tasks_after": native_tasks,
            "usage": {"user_seconds": usage.ru_utime, "system_seconds": usage.ru_stime,
                      "maxrss_kib": usage.ru_maxrss},
            "output_inventory_before_final_stores": outputs,
            "new_subprocesses": 0, "network_calls": 0, "model_calls": 0,
            "memory_scope": "Per-process virtual address space. Not a machine-wide memory quota.",
            "directory_scope": "Post-write acceptance bound. Not a filesystem quota.",
        }
        save(attempt / "RUNNER_RESULT.json", result)
        post = inventory(attempt)
        save(attempt / "POST_FINAL_OBSERVATION.json", {
            "elapsed_ns_before_own_store": time.monotonic_ns() - started,
            "observed_inventory": post, "returncode_before_own_store": code,
        })
        final_inventory = inventory(attempt)
        terminal = {"returncode": code, "elapsed_ns_after_final_stores": time.monotonic_ns() - started,
                    "runner_result": pin(attempt / "RUNNER_RESULT.json"),
                    "post_final_observation": pin(attempt / "POST_FINAL_OBSERVATION.json"),
                    "final_output_bytes": final_inventory["total_bytes"],
                    "final_output_files": len(final_inventory["files"]),
                    "candidate_retry_count": 0, "attempt_dir": str(attempt)}
        if terminal["elapsed_ns_after_final_stores"] > 30_000_000_000:
            code = terminal["returncode"] = 1
        print(json.dumps(terminal, sort_keys=True), flush=True)
        if remaining:
            os._exit(code or 1)
        signal.alarm(0)
    return code

if __name__ == "__main__":
    raise SystemExit(main())

