"""Owned fork/wait4 phases inside the official runner's unchanged process group."""
import json
import os
from pathlib import Path
import resource
import signal
import time
import traceback
from cell_admission import FILE_CAP, PARENT_CPU, PARENT_CPU_HARD, PARENT_WALL
from cell_io import encode, save, sync

UNRESOLVED_UPPER = dict(neural_gradients=0, hidden_forwards=0, numerical_solve_calls=2,
    scans=1024, pivots=4096, svds=4096, candidate_head_calls=32,
    candidate_F64_DPs=32, exact_value_certificates=32,
    exact_value_DPs=64, exact_value_occupancy=32)


def cpu_total():
    a, b = resource.getrusage(resource.RUSAGE_SELF), resource.getrusage(resource.RUSAGE_CHILDREN)
    return a.ru_utime + a.ru_stime + b.ru_utime + b.ru_stime


def append(path, value):
    raw = json.dumps(value, default=encode, sort_keys=True, separators=(",", ":"),
                     allow_nan=False).encode() + b"\n"
    if Path(path).stat().st_size + len(raw) > FILE_CAP:
        raise ValueError("bounded phase journal full; no splitting or retry")
    with Path(path).open("ab") as stream:
        stream.write(raw); stream.flush(); os.fsync(stream.fileno())


def child_body(directory, owned, task, original_work, numeric_check):
    started_cpu, started_wall = time.process_time(), time.monotonic()
    resource.setrlimit(resource.RLIMIT_CPU, (int(PARENT_CPU), PARENT_CPU_HARD))
    resource.setrlimit(resource.RLIMIT_FSIZE, (FILE_CAP, FILE_CAP))
    state = dict(stage="PARENT_PHASE_STARTED", work={})
    journal = directory / "WORK.jsonl"
    last = [started_cpu]
    before = dict(original_work)

    def record():
        now_cpu, now_wall = time.process_time(), time.monotonic()
        append(journal, dict(stage=state["stage"], cpu_seconds=now_cpu-started_cpu,
            wall_seconds=now_wall-started_wall, work=state["work"],
            original_work={k: original_work[k]-before[k] for k in before}))
        last[0] = now_cpu

    def budget():
        if time.process_time()-last[0] >= 1.0:
            record()
        if (time.process_time()-started_cpu > PARENT_CPU
                or time.monotonic()-started_wall > PARENT_WALL):
            raise TimeoutError("fixed whole-parent budget; no retry")

    def stage(name):
        state["stage"] = name
        numeric_check()
        record()
        budget()

    try:
        numeric_check()
        record()
        result = task(state["work"], budget, stage)
        budget()
        numeric_check()
        result["phase_completed_within_scientific_budget"] = True
    except BaseException:
        result = dict(status="FAILED_OWNED_PARENT_PHASE", traceback=traceback.format_exc(),
            phase_completed_within_scientific_budget=False, no_retry=True,
            scientific_result_qualified=False)
    result.update(stage=state["stage"], work=state["work"],
        original_work={k: original_work[k]-before[k] for k in before},
        phase_body_cpu_seconds=time.process_time()-started_cpu,
        phase_body_wall_seconds=time.monotonic()-started_wall)
    current = directory.stat()
    if (current.st_dev, current.st_ino) != owned:
        raise RuntimeError("owned parent directory identity changed")
    save(directory / "RESULT.json", result)
    record()
    # Include final evidence-writing cost; a late completion cannot qualify.
    final_cpu, final_wall = time.process_time()-started_cpu, time.monotonic()-started_wall
    within = final_cpu <= PARENT_CPU and final_wall <= PARENT_WALL
    save(directory / "PHASE_CLOSE.json", dict(cpu_seconds=final_cpu, wall_seconds=final_wall,
        complete_before_close=within, result_status=result["status"]))
    return within and result["phase_completed_within_scientific_budget"]


def launch_owned(directory, task, original_work, numeric_check):
    if signal.getsignal(signal.SIGCHLD) != signal.SIG_DFL:
        raise RuntimeError("single owner must retain ordinary SIGCHLD wait semantics")
    directory.mkdir(mode=0o700, exist_ok=False)
    st = directory.stat(); owned = st.st_dev, st.st_ino
    journal = directory / "WORK.jsonl"
    with journal.open("xb") as stream:
        stream.flush(); os.fsync(stream.fileno())
    save(directory / "STARTED.json", dict(attempt_started=True,
        process_group=os.getpgrp(), parent_pid=os.getpid(), no_retry=True))
    sync(journal)
    cpu, wall = cpu_total(), time.monotonic()
    try:
        pid = os.fork()
    except BaseException:
        receipt = dict(state="FAILED", attempt_started=True, child_reaped=True, cleanup_certain=True, child_created=False,
            traceback=traceback.format_exc(), cpu_seconds=cpu_total()-cpu,
            wall_seconds=time.monotonic()-wall, scientific_result_qualified=False)
        save(directory / "PROCESS_RECEIPT.json", receipt)
        return receipt
    if pid == 0:
        try:
            okay = child_body(directory, owned, task, original_work, numeric_check)
        except BaseException:
            try:
                save(directory / "CHILD_FAILURE.json", dict(traceback=traceback.format_exc()))
            except BaseException:
                pass
            os._exit(2)
        os._exit(0 if okay else 1)
    timed_out, status, usage, pidfd, wait_error = False, None, None, None, None
    cleanup_certain = True
    try:
        pidfd = os.pidfd_open(pid)
        while status is None:
            found, raw, used = os.wait4(pid, os.WNOHANG)
            if found:
                status, usage = raw, used
                break
            if time.monotonic()-wall > PARENT_WALL:
                timed_out = True
                try:
                    signal.pidfd_send_signal(pidfd, signal.SIGKILL)
                except ProcessLookupError:
                    pass
                _, status, usage = os.wait4(pid, 0)
                break
            time.sleep(.02)
    except BaseException:
        wait_error = traceback.format_exc()
        # A nonblocking wait proves ownership before the pid fallback is used.
        # Ordinary SIGCHLD semantics keep an exited child's PID unreusable until wait.
        try:
            found, raw, used = os.wait4(pid, os.WNOHANG)
            if not found:
                if pidfd is None:
                    os.kill(pid, signal.SIGKILL)
                else:
                    signal.pidfd_send_signal(pidfd, signal.SIGKILL)
                _, raw, used = os.wait4(pid, 0)
            status, usage = raw, used
        except BaseException:
            wait_error += "\ncleanup: " + traceback.format_exc()
            if pidfd is not None:
                try:
                    signal.pidfd_send_signal(pidfd, signal.SIGKILL)
                except ProcessLookupError:
                    pass
                except BaseException:
                    cleanup_certain = False
                    wait_error += "\npidfd cleanup unresolved: " + traceback.format_exc()
    finally:
        if pidfd is not None:
            try:
                os.close(pidfd)
            except BaseException:
                cleanup_certain = False
                wait_error = (wait_error or "") + "\npidfd close unresolved: " + traceback.format_exc()
    if status is None:
        receipt = dict(state="UNKNOWN", attempt_started=True, child_created=True, pid=pid,
            child_reaped=False, cleanup_certain=False, wait_error=wait_error, scientific_result_qualified=False,
            waited_child_cpu_seconds=None, unresolved_upper_if_incomplete=UNRESOLVED_UPPER)
        save(directory / "PROCESS_RECEIPT.json", receipt)
        return receipt
    elapsed_cpu, elapsed_wall = cpu_total()-cpu, time.monotonic()-wall
    child_cpu = usage.ru_utime + usage.ru_stime
    code = os.waitstatus_to_exitcode(status)
    close = result = None
    errors = []
    for name in ("RESULT.json", "PHASE_CLOSE.json"):
        try:
            raw = (directory / name).read_bytes()
            if len(raw) > FILE_CAP:
                raise ValueError("child record cap")
            value = json.loads(raw)
            if name == "RESULT.json":result = value
            else:close = value
        except Exception:
            errors.append(dict(file=name, traceback=traceback.format_exc()))
    qualified = bool(code == 0 and not timed_out and wait_error is None and child_cpu <= PARENT_CPU
        and elapsed_cpu <= PARENT_CPU and elapsed_wall <= PARENT_WALL
        and close and close["complete_before_close"] and result
        and result["phase_completed_within_scientific_budget"] and not errors)
    receipt = dict(state="UNKNOWN" if not cleanup_certain else "FINISHED" if qualified else "FAILED", attempt_started=True,
        child_created=True, child_reaped=True, cleanup_certain=cleanup_certain,
        pid=pid, exit_code=code, wall_timeout=timed_out,
        wait_error=wait_error,
        waited_child_cpu_seconds=child_cpu, waited_child_maxrss_kib=usage.ru_maxrss,
        complete_observed_phase_cpu_seconds=elapsed_cpu, wall_seconds=elapsed_wall,
        scientific_result_qualified=qualified, readback_errors=errors,
        unresolved_upper_if_incomplete=None if qualified else UNRESOLVED_UPPER,
        cost_scope="Owned child has no subprocess launches; wait4 includes its CPU. Fork/parent overhead separately included in whole-job CPU.")
    save(directory / "PROCESS_RECEIPT.json", receipt)
    return receipt
