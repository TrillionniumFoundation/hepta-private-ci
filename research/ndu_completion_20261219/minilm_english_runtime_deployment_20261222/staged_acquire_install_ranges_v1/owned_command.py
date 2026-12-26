"""Original bounded command owner with Linux subreaper/group-reap completion."""
from hashlib import sha256
from pathlib import Path
import errno
import ctypes
import sys
import threading
import os
import selectors
import signal
import subprocess
import time

from byte_inputs import check_time, require, write_json, write_new

DISK_INTERVAL_NS = 10_000_000_000

SUBREAPER_GRACE_SECONDS = 5.0
SUBREAPER_POLL_SECONDS = 0.01
SUBREAPER_WAIT_CAP = 1024
SUBREAPER_REAP_CAP = 128
_SUBREAPER_LOCK = threading.Lock()


class _LinuxSubreaper:
    """One serialized owner; wait only its session leader's original PGID."""
    def __init__(self):
        self.libc = self.prctl = None
        self.locked = self.enabled = False
        self.record = {"schema": "hepta.owner.linux-subreaper.v1",
            "owner_pid": os.getpid(), "prior_flag": None, "restored_flag": None,
            "enabled_before_spawn": False, "restored": False, "prctl": [],
            "waitpid_scope": "negative_original_Popen_pid_after_direct_wait",
            "scope_excludes_processes_that_leave_original_process_group": True,
            "grace_seconds": SUBREAPER_GRACE_SECONDS,
            "poll_seconds": SUBREAPER_POLL_SECONDS,
            "wait_calls_per_phase_cap": SUBREAPER_WAIT_CAP,
            "reaped_per_phase_cap": SUBREAPER_REAP_CAP, "phases": {}}

    def _call(self, option, value):
        require(len(self.record["prctl"]) < 8, "subreaper_prctl_call_cap")
        row = {"option": option, "returned": None, "errno": None}
        self.record["prctl"].append(row)
        ctypes.set_errno(0)
        result = self.prctl(option, value, 0, 0, 0)
        row["returned"], row["errno"] = result, ctypes.get_errno()
        if result != 0:
            raise OSError(row["errno"], "owned_subreaper_prctl")
        return row

    def _get(self):
        value = ctypes.c_int(-1)
        row = self._call(37, ctypes.addressof(value))  # PR_GET_CHILD_SUBREAPER
        row["observed_flag"] = value.value
        require(value.value in (0, 1), "subreaper_boolean_flag")
        return value.value

    def enter(self, deadline):
        check_time(deadline)
        require(sys.platform == "linux" and
                ctypes.sizeof(ctypes.c_ulong) == ctypes.sizeof(ctypes.c_void_p),
                "linux_subreaper_abi")
        require(threading.current_thread() is threading.main_thread() and
                threading.active_count() == 1 and
                signal.getsignal(signal.SIGCHLD) == signal.SIG_DFL,
                "single_thread_owner_default_SIGCHLD")
        require(_SUBREAPER_LOCK.acquire(blocking=False), "one_subreaper_owner_at_a_time")
        self.locked = True
        self.libc = ctypes.CDLL(None, use_errno=True)
        self.prctl = self.libc.prctl
        self.prctl.restype = ctypes.c_int
        self.prctl.argtypes = [ctypes.c_int] + [ctypes.c_ulong] * 4
        self.record["prior_flag"] = self._get()
        if self.record["prior_flag"] == 0:
            self._call(36, 1)  # PR_SET_CHILD_SUBREAPER
        require(self._get() == 1, "subreaper_enabled_before_Popen")
        self.enabled = self.record["enabled_before_spawn"] = True

    def settle(self, pid, limit, phase, pulse=None):
        require(self.enabled and type(pid) is int and pid > 1 and
                pid != os.getpgrp() and phase in ("natural", "cleanup") and
                phase not in self.record["phases"], "owned_group_wait_scope")
        row = {"started_ns": time.monotonic_ns(), "finished_ns": None,
            "deadline": limit, "wait_calls": 0, "group_probes": 0,
            "ECHILD_observations": 0, "zero_returns": 0, "sleep_calls": 0,
            "reaped": [], "complete": False, "deadline_reached": False, "first_error": None}
        self.record["phases"][phase] = row
        try:
            # One final nonblocking round remains possible after pipe cleanup used the grace.
            while True:
                require(row["wait_calls"] < SUBREAPER_WAIT_CAP and
                        len(row["reaped"]) < SUBREAPER_REAP_CAP,
                        "bounded_owned_group_wait")
                if pulse is not None:
                    pulse()
                row["wait_calls"] += 1
                try:
                    child_pid, status = os.waitpid(-pid, os.WNOHANG)
                except ChildProcessError:
                    child_pid = 0
                    row["ECHILD_observations"] += 1
                else:
                    if child_pid:
                        item = {"pid": child_pid, "raw_wait_status": status,
                            "exited": os.WIFEXITED(status), "signaled": os.WIFSIGNALED(status)}
                        row["reaped"].append(item)
                        require(child_pid != pid and (item["exited"] or item["signaled"]),
                                "direct_child_already_waited_and_terminal_descendant")
                        item["exit_code"] = os.waitstatus_to_exitcode(status)
                    else:
                        row["zero_returns"] += 1
                row["group_probes"] += 1
                if group_absent(pid):
                    row["complete"] = True
                    return True
                remaining = limit - time.monotonic()
                if remaining <= 0:
                    row["deadline_reached"] = True
                    return False
                if not child_pid:
                    row["sleep_calls"] += 1
                    time.sleep(min(SUBREAPER_POLL_SECONDS, remaining))
        except BaseException as exc:
            row["first_error"] = {"type": type(exc).__name__, "message": str(exc)}
            raise
        finally:
            row["finished_ns"] = time.monotonic_ns()

    def leave(self):
        try:
            previous = self.record["prior_flag"]
            if previous is not None:
                if self._get() != previous:
                    self._call(36, previous)
                self.record["restored_flag"] = self._get()
                require(self.record["restored_flag"] == previous, "subreaper_prior_flag_restored")
            self.record["restored"] = True
        finally:
            if self.locked:
                self.locked = False
                _SUBREAPER_LOCK.release()


def group_absent(pid):
    try:
        os.killpg(pid, 0)
    except ProcessLookupError:
        return True
    return False


def owned_bytes(root):
    total = 0
    for directory, dirs, files in os.walk(root, followlinks=False):
        require(not any((Path(directory) / name).is_symlink() for name in dirs), "owned_directory_symlink")
        for name in files:
            path = Path(directory) / name
