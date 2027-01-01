"""Linux ownership for this sequential Actions runner only; no remote processes."""
import ctypes
import os
from pathlib import Path
import signal
import time

SELF = os.getpid()

def children():
    raw = Path("/proc/self/task/%d/children" % SELF).read_text("ascii")
    values = [int(x) for x in raw.split()]
    if len(values) > 32 or any(x <= 0 for x in values):
        raise RuntimeError("OWNED_CHILD_COUNT")
    return values

def enable():
    if children():
        raise RuntimeError("PREEXISTING_CHILDREN")
    libc = ctypes.CDLL(None, use_errno=True)
    if libc.prctl(36, 1, 0, 0, 0) != 0:
        raise OSError(ctypes.get_errno(), "SUBREAPER")
    value = ctypes.c_int(0)
    if libc.prctl(37, ctypes.byref(value), 0, 0, 0) != 0 or value.value != 1:
        raise RuntimeError("SUBREAPER_VERIFY")
    if not hasattr(os, "pidfd_open") or not hasattr(signal, "pidfd_send_signal"):
        raise RuntimeError("PIDFD_UNAVAILABLE")
    return {"subreaper": True, "preexisting_children": 0, "pidfd_required": True}

def identity(pid):
    raw = Path("/proc/%d/stat" % pid).read_text("ascii")
    end = raw.rfind(")")
    if end < 0:
        raise RuntimeError("PROC_STAT")
    parts = raw[end + 2:].split()
    if len(parts) < 20:
        raise RuntimeError("PROC_STAT_FIELDS")
    return int(parts[1]), int(parts[19])

def signal_direct(pid, sig, record):
    fd = None
    try:
        before = identity(pid)
        if before[0] != SELF:
            raise RuntimeError("NOT_DIRECT_OWNED_CHILD")
        fd = os.pidfd_open(pid, 0)
        after = identity(pid)
        if after != before or after[0] != SELF:
            raise RuntimeError("CHILD_IDENTITY_CHANGED")
        signal.pidfd_send_signal(fd, sig, None, 0)
        record.setdefault("signals", []).append({"pid": pid, "signal": sig,
            "starttime_ticks": before[1], "parent_verified": True, "pidfd": True})
    except ProcessLookupError:
        record.setdefault("signal_races", []).append({"pid": pid, "kind": "exited"})
    except FileNotFoundError:
        record.setdefault("signal_races", []).append({"pid": pid, "kind": "proc_missing"})
    finally:
        if fd is not None:
            os.close(fd)

def retain_wait(record, waited, origin):
    pid, status, ru = waited
    if pid == 0:
        return False
    record.setdefault("wait4", []).append({"pid": pid, "status": status,
        "exit_code": os.waitstatus_to_exitcode(status), "origin": origin,
        "user_seconds": ru.ru_utime, "system_seconds": ru.ru_stime,
        "peak_rss_kib": ru.ru_maxrss, "minor_faults": ru.ru_minflt,
        "major_faults": ru.ru_majflt, "input_blocks": ru.ru_inblock,
        "output_blocks": ru.ru_oublock, "voluntary_switches": ru.ru_nvcsw,
        "involuntary_switches": ru.ru_nivcsw})
    if pid == record.get("pid"):
        record["primary_terminal_received"] = True
        record["primary_exit_code"] = os.waitstatus_to_exitcode(status)
    return True

def reap_ready(record, origin):
    for _ in range(32):
        try:
            waited = os.wait4(-1, os.WNOHANG)
        except ChildProcessError:
            return
        if not retain_wait(record, waited, origin):
            return
    raise RuntimeError("WAIT4_BATCH_CAP")

def cleanup(record, process, seconds=5.0):
    """Kill only direct children of this verified subreaper, including newly adopted ones."""
    deadline = time.monotonic() + seconds
    record.setdefault("cleanup_errors", [])
    signaled = set()
    for _ in range(128):
        reap_ready(record, "cleanup")
        pids = children()
        if not pids:
            reap_ready(record, "cleanup_final")
            record["owned_tree_empty"] = not children()
            break
        for pid in pids:
            try:
                # SIGKILL avoids a second unbounded graceful interval; process stage failed already.
                if pid not in signaled:
                    signal_direct(pid, signal.SIGKILL, record)
                    signaled.add(pid)
            except BaseException as error:
                record["cleanup_errors"].append({"type": type(error).__name__})
        if time.monotonic() >= deadline:
            break
        time.sleep(0.02)
    else:
        record["cleanup_errors"].append({"type": "CleanupPollCap"})
    reap_ready(record, "cleanup_last")
    record["owned_tree_empty"] = not children()
    if process is not None and record.get("primary_terminal_received"):
        process.returncode = record["primary_exit_code"]
    if not record["owned_tree_empty"]:
        record["cleanup_errors"].append({"type": "OwnedChildrenRemain"})
    if record.get("start_attempted") and not record.get("handle_returned"):
        record["terminal_unknown"] = True
    elif process is not None and not record.get("primary_terminal_received"):
        record["terminal_unknown"] = True
    else:
        record["terminal_unknown"] = not record["owned_tree_empty"]
    raw = record.get("wait4", [])
    record["raw_wait4_cpu_sum_seconds"] = sum(r["user_seconds"] + r["system_seconds"] for r in raw)
    record["raw_wait4_peak_rss_max_kib"] = max((r["peak_rss_kib"] for r in raw), default=None)
    record["complete_owned_cost_available"] = (record.get("primary_terminal_received", False) and
        record["owned_tree_empty"] and not record["terminal_unknown"] and not record["cleanup_errors"])
    record["whole_owned_cpu_seconds"] = (record["raw_wait4_cpu_sum_seconds"]
        if record["complete_owned_cost_available"] else None)
    record["cost_scope"] = ("Owner wait4 records only; do not add inner scientific wait4 again. "
        "Maximum RSS is a maximum of recorded process-tree high-water marks, not simultaneous aggregate RSS. "
        "No-handle launches remain UNKNOWN even when no child is subsequently observed.")
