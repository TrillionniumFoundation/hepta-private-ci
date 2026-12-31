"""Proposed lifecycle for a future separately approved source call.

No request, CLI, child program, qualification or execution is supplied.
preflight/postflight and the no-descendant child are trusted reviewed Python.
This is not an authorization or a sandbox against malicious callbacks.
"""
import ctypes
import hashlib
import json
import os
from pathlib import Path
import resource
import signal
import subprocess
import time

from wire_process_cleanup_v2 import cleanup_child, observe_terminal

WALL_SECONDS = 40.0
CLEANUP_SECONDS = 5.0
RECEIPT_BYTES = 65536
OLD_ENTRIES = {"check_source_dual_gap.py", "run_source_once.py"}


def need(value, message):
    if not value:
        raise ValueError(message)


def error(record, stage, exc):
    record["errors_total"] = record.get("errors_total", 0) + 1
    try:
        message = str(exc)[:512]
    except BaseException:
        message = "exception text unavailable"
    if len(record["errors"]) < 32:
        record["errors"].append({"stage": stage, "type": type(exc).__name__,
                                 "message": message})
    else:
        record["errors_omitted"] = record.get("errors_omitted", 0) + 1


def record_once(path, value):
    data = (json.dumps(value, sort_keys=True, ensure_ascii=True,
                       allow_nan=False, indent=2) + "\n").encode("ascii")
    need(len(data) <= RECEIPT_BYTES, "receipt cap")
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    with os.fdopen(fd, "wb") as stream:
        need(stream.write(data) == len(data), "short receipt write")
        stream.flush()
        os.fsync(stream.fileno())
    return {"bytes": len(data), "sha256": hashlib.sha256(data).hexdigest()}


def identity(pid):
    words = (Path("/proc") / str(pid) / "stat").read_text().rsplit(")", 1)[1].split()
    return tuple(int(words[i]) for i in (1, 2, 3, 19))


def direct_cleanup(process, r):
    """Fallback when group identity was not admitted: only the owned child."""
    r.update(direct_cleanup=True, cleanup_completed=False, direct_wait_attempted=0,
             direct_wait_returned=0, direct_kill_attempted=0, direct_kill_sent=0)
    deadline = time.monotonic() + CLEANUP_SECONDS
    try:
        r["direct_wait_attempted"] += 1
        waited = os.wait4(process.pid, os.WNOHANG)
        r["direct_wait_returned"] += 1
        if observe_terminal(process, r, waited, "direct_initial"):
            r["cleanup_completed"] = True
            return
    except ChildProcessError as exc:
        error(r, "direct_initial_no_owned_child", exc)
        r["terminal_unknown"] = True
        return
    except BaseException as exc:
        error(r, "direct_initial", exc)
    try:
        r["direct_kill_attempted"] += 1
        os.kill(process.pid, signal.SIGKILL)
        r["direct_kill_sent"] += 1
    except ProcessLookupError:
        r["direct_child_missing"] = True
    except BaseException as exc:
        error(r, "direct_kill", exc)
    while not r.get("child_terminal_received"):
        if time.monotonic() >= deadline or r["direct_wait_attempted"] >= 1000:
            break
        try:
            r["direct_wait_attempted"] += 1
            waited = os.wait4(process.pid, os.WNOHANG)
            r["direct_wait_returned"] += 1
            observe_terminal(process, r, waited, "direct_reap")
        except BaseException as exc:
            error(r, "direct_reap", exc)
        if not r.get("child_terminal_received"):
            time.sleep(min(0.02, max(0.0, deadline - time.monotonic())))
    r["cleanup_completed"] = bool(r.get("child_terminal_received"))
    r["terminal_unknown"] = not r["cleanup_completed"]


def supervise_future_call(preflight, postflight, output_dir, trace=None):
    """Reviewed future driver supplies bounded callbacks, never the old suite.

    preflight() returns exactly command and source_identity.
    command is [absolute interpreter, "-B", absolute new entry, "--output", RESULT].
    postflight() returns source_bookends_match/result_validated plus evidence.
    The future driver must pin these callbacks, validate the actual result schema
    and all byte caps, and use this returned status for its process exit.
    """
    need(trace is None or type(trace) is dict and not trace, "empty exact trace")
    r = {} if trace is None else trace
    r.update(schema="pft.source-dual.future-lifecycle.v1", status="entered", errors=[],
             spawn_attempted=0, spawn_completed=0, monitor_wait4_attempted=0,
             monitor_wait4_returned=0, preflight_attempted=0, preflight_completed=0,
             postflight_attempted=0, postflight_completed=0, child_terminal_received=False,
             child_exit_code=None, terminal_unknown=False, timed_out=False,
             late_terminal_observation=False, terminal_observed_within_budget=False,
             source_bookends_match=None, result_validated=False,
             complete_child_cost_available=False, whole_child_cpu_seconds=None,
             waited_process_peak_rss_kib=None, receipt_persisted=None,
             parent_wall_seconds=None, parent_cpu_seconds=None)
    process = stdout = stderr = None
    group_admitted = output_created = preflight_completed = False
    begin = cpu_begin = child_begin = usage_before = None
    out = None
    try:
        begin, cpu_begin = time.monotonic(), time.process_time()
        need(callable(preflight) and callable(postflight), "reviewed callbacks required")
        out = Path(output_dir)
        need(out.is_absolute(), "absolute create-only output")
        r["preflight_attempted"] = 1
        spec = preflight()
        need(type(spec) is dict and set(spec) == {"command", "source_identity"}, "preflight schema")
        command = spec["command"]
        need(type(command) is list and len(command) == 5 and
             all(type(s) is str and 0 < len(s) <= 4096 for s in command), "bounded command")
        need(Path(command[0]).is_absolute() and command[1] == "-B" and
             Path(command[2]).is_absolute() and Path(command[2]).suffix == ".py" and
             Path(command[2]).name not in OLD_ENTRIES and command[3] == "--output" and
             command[4] == str(out / "RESULT.json"), "new approved source call only")
        need(type(spec["source_identity"]) is dict, "source identity mapping")
        # Validate bounded JSON before launch; PID/identity add only a small fixed amount.
        need(len(json.dumps(spec, sort_keys=True, ensure_ascii=True, allow_nan=False).encode()) <= 32768,
             "preflight receipt size")
        preflight_completed = True
        r["preflight_completed"] = 1
        need(signal.getsignal(signal.SIGCHLD) == signal.SIG_DFL, "external reaper forbidden")
        out.mkdir(mode=0o700, exist_ok=False)
        output_created = True
        stdout = (out / "STDOUT.txt").open("xb")
        stderr = (out / "STDERR.txt").open("xb")
        parent, cpu = os.getpid(), min(os.sched_getaffinity(0))

        def limits():
            if os.getppid() != parent:
                os._exit(120)
            libc = ctypes.CDLL(None, use_errno=True)
            libc.prctl.argtypes = [ctypes.c_int] + [ctypes.c_ulong] * 4
            libc.prctl.restype = ctypes.c_int
            if libc.prctl(1, int(signal.SIGKILL), 0, 0, 0) != 0 or os.getppid() != parent:
                os._exit(121)
            for key, value in ((resource.RLIMIT_CPU, (20, 25)),
                               (resource.RLIMIT_AS, (256 << 20, 256 << 20)),
                               (resource.RLIMIT_FSIZE, (1 << 20, 1 << 20)),
                               (resource.RLIMIT_NOFILE, (64, 64)), (resource.RLIMIT_CORE, (0, 0))):
                resource.setrlimit(key, value)
            os.sched_setaffinity(0, {cpu})
            os.setpriority(os.PRIO_PROCESS, 0, 15)

        usage_before = resource.getrusage(resource.RUSAGE_CHILDREN)
        child_begin = time.monotonic()
        deadline = child_begin + WALL_SECONDS
        r["spawn_attempted"] = 1
        # All operations after the returned handle are inside this try/finally.
        process = subprocess.Popen(command, stdin=subprocess.DEVNULL, stdout=stdout, stderr=stderr,
                                   start_new_session=True, preexec_fn=limits,
                                   env={"PATH": "/usr/bin:/bin", "LANG": "C.UTF-8",
                                        "PYTHONDONTWRITEBYTECODE": "1"})
        r["spawn_completed"] = 1
        ident = identity(process.pid)
        need(ident[:3] == (parent, process.pid, process.pid), "owned session identity")
        group_admitted = True
        r.update(pid=process.pid, identity=list(ident), affinity=[cpu])
        record_once(out / "PROCESS_START.private.json", {"pid": process.pid, "identity": list(ident),
                                                       "spec": spec, "wall_seconds": WALL_SECONDS})
        while not r["child_terminal_received"]:
            if time.monotonic() >= deadline:
                r["timed_out"] = True
                break
            need(r["monitor_wait4_attempted"] < 4096, "monitor poll cap")
            r["monitor_wait4_attempted"] += 1
            waited = os.wait4(process.pid, os.WNOHANG)
            r["monitor_wait4_returned"] += 1
            terminal = observe_terminal(process, r, waited, "monitor")
            # First retain a returned terminal/usage; a later clock exception must not erase it.
            after_poll = time.monotonic()
            if terminal:
                r["terminal_observed_within_budget"] = after_poll < deadline
                r["late_terminal_observation"] = after_poll >= deadline
                break
            if after_poll >= deadline:
                r["timed_out"] = True
                break
            time.sleep(min(0.02, max(0.0, deadline - after_poll)))
    except BaseException as exc:
        error(r, "preflight_or_owned_run", exc)
    finally:
        if process is not None:
            try:
                if r["child_terminal_received"]:
                    r.update(cleanup_attempted=False, cleanup_completed=True)
                elif group_admitted:
                    cleanup_child(process, r)
                else:
                    direct_cleanup(process, r)
            except BaseException as exc:
                error(r, "owned_cleanup", exc)
                r["terminal_unknown"] = not r["child_terminal_received"]
        elif r["spawn_attempted"]:
            r["spawn_without_returned_handle_unknown"] = True
            r["terminal_unknown"] = True
        else:
            r["cleanup_completed"] = True
        try:
            r["owned_child_wall_with_cleanup_seconds"] = (
                None if child_begin is None else time.monotonic() - child_begin)
        except BaseException as exc:
            error(r, "child_wall", exc)
        for stream, stage in ((stdout, "stdout_close"), (stderr, "stderr_close")):
            if stream is not None:
                try:
                    stream.close()
                except BaseException as exc:
                    error(r, stage, exc)
        try:
            after = resource.getrusage(resource.RUSAGE_CHILDREN)
            r["observed_reaped_child_usage"] = None if usage_before is None else {
                "user_cpu_seconds": after.ru_utime - usage_before.ru_utime,
                "system_cpu_seconds": after.ru_stime - usage_before.ru_stime,
                "cumulative_peak_rss_kib": after.ru_maxrss}
        except BaseException as exc:
            error(r, "observed_reaped_usage", exc)
        if r["child_terminal_received"]:
            usage = r["observed_wait4_usage"]
            r.update(complete_child_cost_available=True,
                     whole_child_cpu_seconds=usage["cpu_user_seconds"] + usage["cpu_system_seconds"],
                     waited_process_peak_rss_kib=usage["peak_rss_kib"])
        elif not r["spawn_attempted"]:
            r.update(complete_child_cost_available=True, whole_child_cpu_seconds=0.0)
        if output_created:
            r["log_bytes_read"] = 0
            for name in ("STDOUT.txt", "STDERR.txt"):
                try:
                    with (out / name).open("rb") as stream:
                        data = stream.read((1 << 20) + 1)
                        r["log_bytes_read"] += len(data)
                    need(len(data) <= 1 << 20, "log byte cap")
                    r[name.lower() + "_identity"] = {
                        "bytes": len(data), "sha256": hashlib.sha256(data).hexdigest()}
                except BaseException as exc:
                    error(r, "log_after", exc)
        if preflight_completed:
            try:
                r["postflight_attempted"] = 1
                post = postflight()
                need(type(post) is dict and set(post) ==
                     {"source_bookends_match", "result_validated", "evidence"}, "postflight schema")
                need(type(post["source_bookends_match"]) is bool and
                     type(post["result_validated"]) is bool, "explicit postflight gates")
                need(len(json.dumps(post, sort_keys=True, ensure_ascii=True,
                                    allow_nan=False).encode()) <= 32768, "postflight receipt cap")
                r.update(postflight_completed=1, **post)
            except BaseException as exc:
                error(r, "postflight", exc)
        try:
            r["parent_wall_seconds"] = None if begin is None else time.monotonic() - begin
            r["parent_cpu_seconds"] = None if cpu_begin is None else time.process_time() - cpu_begin
        except BaseException as exc:
            error(r, "parent_cost_before_final_serialization", exc)
        passed = (not r["errors"] and r["child_terminal_received"] and r["child_exit_code"] == 0 and
                  r["terminal_observed_within_budget"] and not r["timed_out"] and
                  not r["late_terminal_observation"] and r.get("cleanup_completed") is True and
                  r["source_bookends_match"] is True and r["result_validated"] is True)
        r["status"] = "completed_passed" if passed else "failed_or_unknown"
        r["parent_cost_cutoff"] = "before final receipt serialization/write, not process exit"
        r["cost_scope"] = "owned direct child; no-descendants is reviewed source contract only"
        if output_created:
            try:
                r["receipt_write_attempted"] = True
                # The persisted snapshot cannot attest to its own successful close.
                # Returned receipt_persisted/artifact are later observations; the
                # future driver must also expose its authoritative nonzero exit.
                artifact = record_once(out / "PROCESS_STATUS.private.json", r)
                r.update(receipt_persisted=True, receipt_artifact=artifact)
            except BaseException as exc:
                error(r, "final_receipt_write", exc)
                r["receipt_persisted"] = False
                r["status"] = "failed_or_unknown"
    return r

