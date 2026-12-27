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
