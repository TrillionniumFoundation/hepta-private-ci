"""Owned-PID compiler observation: budgets never terminate Rust processes."""
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import time
import traceback

_UNRESOLVED_CHILDREN = []


def file_record(path):
    path = Path(path)
    if not path.is_file() or path.is_symlink():
        raise ValueError("expected regular file:"+str(path))
    before = path.stat()
    raw = path.read_bytes()
    after = path.stat()
    fields = lambda row:(row.st_dev, row.st_ino, row.st_size, row.st_mtime_ns, row.st_ctime_ns)
    if fields(before) != fields(after) or len(raw) != after.st_size:
        raise ValueError("file changed:"+str(path))
    return dict(path=str(path), bytes=len(raw), sha256=hashlib.sha256(raw).hexdigest())


def checked_file(path, expected):
    path = Path(path)
    actual = file_record(path)
    if actual["bytes"] != expected["bytes"] or actual["sha256"] != expected["sha256"]:
        raise ValueError("frozen file changed:"+str(path))
    raw = path.read_bytes()
    if len(raw) != expected["bytes"] or hashlib.sha256(raw).hexdigest() != expected["sha256"]:
        raise ValueError("frozen file changed on read:"+str(path))
    return raw


def write_bytes_new(path, raw):
    path = Path(path)
    with path.open("xb") as handle:
        handle.write(raw)
        handle.flush()
        os.fsync(handle.fileno())
    descriptor = os.open(path.parent, os.O_RDONLY)
    try:
        os.fsync(descriptor)
    finally:
        os.close(descriptor)


def write_json_new(path, value):
    write_bytes_new(path, (json.dumps(value, sort_keys=True, indent=2)+"\n").encode())


def run_owned(argv, cwd, env_overrides, directory, timeout_seconds):
    """Record budget excess, then continue wait4 until natural owned termination.

    No signals, Popen.poll/wait, retries or compiler recovery. An unobservable
    owned PID remains unresolved. Budget excess or any infrastructure error
    fails qualification even when the eventual compiler exit is zero.
    """
    if type(timeout_seconds) is not int or timeout_seconds <= 0:
        raise ValueError("positive_observation_budget")
    directory = Path(directory)
    directory.mkdir(exist_ok=False)
    environment = os.environ.copy()
    environment.update(env_overrides)
    started, started_unix = time.monotonic_ns(), time.time_ns()
    start = dict(argv=list(argv), cwd=str(cwd), env_overrides=env_overrides,
        started_unix_ns=started_unix, timeout_seconds=timeout_seconds,
        automatic_retry=False, timeout_action="record_failure_and_natural_wait",
        usage_scope="wait4 for exact owned PID; host rules govern descendant accounting")
    process, usage, raw_status = None, None, None
    handles, errors = [], []
    launch_attempted = identity_saved = reaped = timed_out = False
    observed_end = observed_unix = None
    budget_event = None
    phase = "start_record"

    def error(where, exc):
        item = dict(phase=where, type=type(exc).__name__, message=str(exc),
                    traceback="".join(traceback.format_exception(exc)))
        errors.append(item)
        try:
            print(json.dumps(dict(natural_owned_error=item,
                pid=None if process is None else process.pid)), file=sys.stderr, flush=True)
        except BaseException:
            pass

    def wait_naturally():
        nonlocal reaped, usage, raw_status, timed_out, budget_event
        nonlocal observed_end, observed_unix
        while not reaped:
            try:
                waited, status, observed_usage = os.wait4(process.pid, os.WNOHANG)
            except InterruptedError as exc:
                error("wait4_interrupted", exc)
                continue
            except BaseException as exc:
                error("wait4_unobservable", exc)
                return
            if waited == process.pid:
                reaped, usage, raw_status = True, observed_usage, status
                process.returncode = os.waitstatus_to_exitcode(status)
                observed_end, observed_unix = time.monotonic_ns(), time.time_ns()
                return
            if waited != 0:
                error("wait4_wrong_identity", RuntimeError("wait4 returned a different PID"))
                return
            now = time.monotonic_ns()
            if not timed_out and now-started >= timeout_seconds*1_000_000_000:
                timed_out = True
                budget_event = dict(pid=process.pid, monotonic_ns=now,
                    elapsed_wall_ns=now-started, process_signals_sent=0,
                    action="continue_natural_wait", qualification_status="failed_budget")
                try:
                    write_json_new(directory/"BUDGET_EXCEEDED.json", budget_event)
                except BaseException as exc:
                    error("budget_event_persistence", exc)
            try:
                time.sleep(0.01)
            except BaseException as exc:
                error("natural_wait_interrupted", exc)

    try:
        write_json_new(directory/"command.start.json", start)
        phase = "stdout_open"
        stdout = (directory/"stdout.log").open("xb")
        handles.append(stdout)
        phase = "stderr_open"
        stderr = (directory/"stderr.log").open("xb")
        handles.append(stderr)
        phase = "popen"
        launch_attempted = True
        process = subprocess.Popen(argv, cwd=cwd, env=environment, stdout=stdout,
                                   stderr=stderr, start_new_session=True)
        phase = "child_identity"
        write_json_new(directory/"child.json", dict(pid=process.pid))
        identity_saved = True
        phase = "natural_wait4"
        wait_naturally()
    except BaseException as exc:
        error(phase, exc)
    finally:
        if process is not None and not reaped:
            if not any(row["phase"] in ("wait4_unobservable", "wait4_wrong_identity")
                       for row in errors):
                wait_naturally()
            if not reaped:
                _UNRESOLVED_CHILDREN.append(process)
        if observed_end is None:
            observed_end, observed_unix = time.monotonic_ns(), time.time_ns()
        if observed_end-started >= timeout_seconds*1_000_000_000:
            timed_out = True
        for handle in handles:
            try:
                handle.flush()
                os.fsync(handle.fileno())
            except BaseException as exc:
                error("output_sync", exc)
            finally:
                try:
                    handle.close()
                except BaseException as exc:
                    error("output_close", exc)
    logs = {}
    for name in ("stdout", "stderr"):
        try:
            path = directory/(name+".log")
            logs[name] = file_record(path) if path.is_file() else None
        except BaseException as exc:
            error("output_binding", exc)
            logs[name] = None
    result = dict(**start, pid=None if process is None else process.pid,
        launch_attempted=launch_attempted, child_identity_saved=identity_saved,
        terminal_confirmed=reaped, natural_termination_observed=reaped,
        termination_state=("reaped_owned_child" if reaped else "owned_child_unresolved"
            if process is not None else "launch_unresolved_without_handle"
            if launch_attempted else "not_started"),
        raw_wait_status=raw_status, ended_unix_ns=observed_unix,
        collection_ended_unix_ns=time.time_ns(), elapsed_wall_ns=observed_end-started,
        exit_code=process.returncode if reaped else None,
        timed_out=timed_out, budget_event=budget_event,
        child_user_cpu_seconds=None if usage is None else usage.ru_utime,
        child_system_cpu_seconds=None if usage is None else usage.ru_stime,
        child_maxrss_kernel_raw=None if usage is None else usage.ru_maxrss,
        maxrss_units="raw host wait4 units; no subtraction or normalization",
        child_inblock=None if usage is None else usage.ru_inblock,
        child_oublock=None if usage is None else usage.ru_oublock,
        infrastructure_errors=errors, signals=[], **logs)
    try:
        write_json_new(directory/"command.finish.json", result)
    except BaseException as exc:
        error("terminal_publication", exc)
        result["terminal_receipt_saved"] = False
    else:
        result["terminal_receipt_saved"] = True
    return result
