"""Bound one approved historical-consumer phase and preserve owned cleanup."""
from pathlib import Path
import hashlib
import json
import os
import resource
import signal
import subprocess
import sys
import time
import traceback

ROOT = Path(__file__).resolve().parent
PLAN = ROOT / "RUN_PLAN_V1.json"
OUT = None


def pin(path):
    path = Path(path)
    if not path.is_file() or path.is_symlink():
        raise ValueError("ordinary fixed file required: " + str(path))
    raw = path.read_bytes()
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}


def retain(name, value):
    raw = (json.dumps(value, indent=2, allow_nan=False) + "\n").encode()
    if len(raw) > 16 * 1024**2:
        raise ValueError("parent output too large")
    with (OUT / name).open("xb") as handle:
        handle.write(raw)
        handle.flush()
        os.fsync(handle.fileno())


def limits():
    resource.setrlimit(resource.RLIMIT_AS, (1024**3, 1024**3))
    resource.setrlimit(resource.RLIMIT_CPU, (40, 45))
    resource.setrlimit(resource.RLIMIT_FSIZE, (16 * 1024**2, 16 * 1024**2))
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
    resource.setrlimit(resource.RLIMIT_NOFILE, (256, 256))
    os.sched_setaffinity(0, {min(os.sched_getaffinity(0))})
    os.nice(15)


def group_empty(pgid):
    try:
        os.killpg(pgid, 0)
    except ProcessLookupError:
        return True
    return False


def stop_group(pgid, sent, reason):
    if group_empty(pgid):
        return
    try:
        os.killpg(pgid, signal.SIGTERM)
        sent.append({"signal": "SIGTERM", "reason": reason})
    except ProcessLookupError:
        return
    deadline = time.monotonic() + 1
    while time.monotonic() < deadline and not group_empty(pgid):
        time.sleep(0.02)
    if not group_empty(pgid):
        try:
            os.killpg(pgid, signal.SIGKILL)
            sent.append({"signal": "SIGKILL", "reason": reason})
        except ProcessLookupError:
            pass


def main():
    global OUT
    if len(sys.argv) != 2 or sys.argv[1] not in ("controls", "consume", "verify"):
        raise ValueError("one explicit phase: controls, consume or verify")
    phase = sys.argv[1]
    OUT = ROOT / "actual-v1" / phase
    OUT.parent.mkdir(exist_ok=True)
    if OUT.exists() or OUT.is_symlink():
        raise ValueError("unique actual directory already exists; no retry")
    OUT.mkdir()
    began = time.monotonic_ns()
    child = None
    code = None
    sent = []
    timed_out = False
    errors = []
    unchanged = []
    report = None
    try:
        plan_raw = PLAN.read_bytes()
        plan_pin = pin(PLAN)
        with (OUT / "PLAN.original.json").open("xb") as handle:
            handle.write(plan_raw)
            handle.flush()
            os.fsync(handle.fileno())
        plan = json.loads(plan_raw)
        if (plan["scope"] != "one fixed readonly historical consumer and independent reconciliation"
                or plan["retained_rows"] != 1536
                or plan["numerical_consumer_calls"] != 1
                or plan["software_controls"] != 8
                or plan["score_bit_identity_required"] is not True
                or plan["automatic_retry"] is not False
                or plan["automatic_adoption"] is not False):
            raise ValueError("frozen qualification scope")
        if pin(Path(sys.executable).resolve()) != plan["interpreter"]["pin"]:
            raise ValueError("fixed interpreter bytes")
        if tuple(sys.version_info[:3]) != tuple(plan["runtime"]["python"]):
            raise ValueError("fixed interpreter version")
        if not all(pin(ROOT / item["path"]) == item["pin"] for item in plan["inputs"]):
            raise ValueError("complete frozen source and input identities")
        if os.statvfs(ROOT).f_bavail * os.statvfs(ROOT).f_frsize < 32 * 1024**2:
            raise ValueError("32 MiB free output gate")
        candidate = ROOT / "candidate/tools/hcsn/chain_history_budget_20261229_a053/history_readout_loader_v1/consume_saved_history.py"
        consume = [sys.executable, "-I", "-B", str(candidate),
                   "--task-archive", str(ROOT / "inputs/TASK_EDIT_RESULTS.zip"),
                   "--field-archive", str(ROOT / "inputs/V32_FIELDS.npz"),
                   "--selection", str(ROOT / "inputs/V34_SELECTION.json"),
                   "--reference-rows", str(ROOT / "inputs/V36_ROWS.published.json.gz"),
                   "--output", str(ROOT / "actual-v1/consume/consumption.json")]
        expected = {
            "controls": [sys.executable, "-I", "-B", str(ROOT / "guard_controls_v1.py")],
            "consume": consume,
            "verify": [sys.executable, "-I", "-B", str(ROOT / "verify_consumer_v1.py")],
        }[phase]
        argv = plan["phases"][phase]["argv"]
        if argv != expected:
            raise ValueError("exact approved phase argv")
        prerequisites = {"controls": (), "consume": ("controls",),
                         "verify": ("controls", "consume")}[phase]
        for previous_phase in prerequisites:
            previous = json.loads((ROOT / "actual-v1" / previous_phase / "TERMINAL.json").read_bytes())
            if not (previous["phase"] == previous_phase
                    and previous["execution_complete"] is True
                    and previous["exit_code"] == 0 and previous["group_empty"] is True):
                raise ValueError("complete original prerequisite phase required: " + previous_phase)
        if phase != "controls":
            controls = json.loads((ROOT / "actual-v1/controls/RESULTS.json").read_bytes())
            if not (controls["qualification_pass"] is True and controls["software_controls"] == 8
                    and controls["numerical_readout_calls"] == 0):
                raise ValueError("original pre-numerical controls required")
        env = {
            "PATH": "/usr/bin:/bin", "LANG": "C.UTF-8", "LC_ALL": "C.UTF-8",
            "OPENBLAS_NUM_THREADS": "1", "OMP_NUM_THREADS": "1",
            "MKL_NUM_THREADS": "1", "NUMEXPR_NUM_THREADS": "1",
            "PYTHONDONTWRITEBYTECODE": "1",
        }
        retain("DISPATCH_INTENT.json", {
            "argv": argv, "cwd": str(ROOT), "environment": env,
            "child_wall_timeout_seconds": 60, "cpu_soft_hard_seconds": [40, 45],
            "child_address_space_bytes": 1024**3, "file_size_bytes": 16 * 1024**2,
            "descriptor_limit": 256, "core_dump_bytes": 0,
            "one_cpu_affinity": True, "blas_threads": 1, "nice": 15,
            "cleanup_grace_per_attempt_seconds": 6,
            "strict_end_to_end_wall_bound_claimed": False,
            "aggregate_cgroup_memory_claimed": False, "automatic_retry": False,
        })
        with (OUT / "stdout.log").open("xb") as stdout, (OUT / "stderr.log").open("xb") as stderr:
            child = subprocess.Popen(argv, cwd=ROOT, env=env, stdout=stdout, stderr=stderr,
                                     start_new_session=True, preexec_fn=limits)
            retain("STARTED.json", {"pid": child.pid, "process_group": child.pid,
                                     "monotonic_ns": time.monotonic_ns(), "retry": False})
            try:
                code = child.wait(timeout=60)
            except subprocess.TimeoutExpired:
                timed_out = True
                stop_group(child.pid, sent, "child wall timeout")
                code = child.wait(timeout=5)
            finally:
                if child.poll() is None or not group_empty(child.pid):
                    stop_group(child.pid, sent, "post-child owned group cleanup")
                if child.poll() is None:
                    code = child.wait(timeout=5)
            stdout.flush()
            stderr.flush()
            os.fsync(stdout.fileno())
            os.fsync(stderr.fileno())
        for item in plan["inputs"]:
            after = pin(ROOT / item["path"])
            unchanged.append({"path": item["path"], "before": item["pin"],
                              "after": after, "unchanged": item["pin"] == after})
        unchanged.append({"path": "RUN_PLAN_V1.json", "before": plan_pin,
                          "after": pin(PLAN), "unchanged": plan_pin == pin(PLAN)})
    except BaseException as error:
        errors.append({"type": type(error).__name__, "error": str(error),
                       "traceback": traceback.format_exc()})
    finally:
        if child is not None and (child.poll() is None or not group_empty(child.pid)):
            try:
                stop_group(child.pid, sent, "parent failure cleanup")
                if child.poll() is None:
                    code = child.wait(timeout=5)
            except BaseException as error:
                errors.append({"cleanup_type": type(error).__name__, "cleanup_error": str(error)})
        outputs = []
        for path in sorted(OUT.rglob("*")):
            if path.is_file():
                outputs.append({"path": str(path.relative_to(OUT)), "pin": pin(path)})
        reaped = child is not None and child.poll() is not None
        empty = child is not None and group_empty(child.pid)
        report = {
            "schema": "a053.readonly-consumer.bounded-actual.v1", "phase": phase, "exit_code": code,
            "direct_child_started": child is not None, "direct_child_reaped": reaped,
            "group_empty": empty, "timed_out": timed_out, "signals": sent,
            "errors": errors, "elapsed_seconds": (time.monotonic_ns() - began) / 1e9,
            "input_checks": unchanged, "outputs_before_terminal": outputs,
            "automatic_retry": False, "automatic_adoption": False,
            "numerical_acceptance_is_separate": True,
        }
        report["execution_complete"] = (
            code == 0 and reaped and empty and not timed_out and not sent and not errors
            and bool(unchanged) and all(item["unchanged"] for item in unchanged))
        retain("TERMINAL.json", report)
    print(json.dumps({key: report[key] for key in (
        "execution_complete", "exit_code", "group_empty", "elapsed_seconds", "timed_out")}), flush=True)
    return 0 if report["execution_complete"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
