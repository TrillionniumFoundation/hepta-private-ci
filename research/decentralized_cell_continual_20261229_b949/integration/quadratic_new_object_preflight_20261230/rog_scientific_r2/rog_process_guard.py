"""One new session, absolute timer, subreaping and observed no-survivor checks.

The frozen entry and its workers do not change session/process group. This is
not a general sandbox for code that deliberately escapes those boundaries.
"""
import ctypes
import os
from pathlib import Path
import resource
import signal
import subprocess
import time

from rog_runtime_common import group_members, proc_identity, require, same_process


class SessionGuard:
    def __init__(self, started_ns, seconds):
        self.started_ns = started_ns
        self.deadline_ns = started_ns + int(seconds * 1_000_000_000)
        self.boot_id = Path("/proc/sys/kernel/random/boot_id").read_text().strip()
        self.root_identity = None
        self.expired = False
        self.signal_number = None
        self.signal_kill_error = None
        self.session_record = None
        self.old_handlers = {}

    def kill_owned_group(self):
        if self.root_identity is None:
            return
        current = proc_identity(self.root_identity["pid"], self.boot_id)
        # WNOWAIT keeps the original leader's PID reserved until group cleanup.
        if not same_process(self.root_identity, current):
            return
        try:
            os.killpg(self.root_identity["pgrp"], signal.SIGKILL)
        except ProcessLookupError:
            pass

    def on_signal(self, number, _frame):
        self.expired = True
        self.signal_number = number
        try:
            self.kill_owned_group()
        except OSError as error:
            self.signal_kill_error = repr(error)

    def arm(self):
        require(self.deadline_ns > time.monotonic_ns(), "deadline exhausted before arming")
        for number in (signal.SIGALRM, signal.SIGTERM, signal.SIGINT):
            self.old_handlers[number] = signal.signal(number, self.on_signal)
        signal.setitimer(signal.ITIMER_REAL,
                         max(0.000001, (self.deadline_ns - time.monotonic_ns()) / 1e9))

    def disarm_after_cleanup(self):
        signal.setitimer(signal.ITIMER_REAL, 0)
        for number, handler in self.old_handlers.items():
            signal.signal(number, handler)

    def check(self):
        require(not self.expired and time.monotonic_ns() < self.deadline_ns,
                "absolute outer deadline or termination signal")

    def enable_subreaper(self):
        libc = ctypes.CDLL(None, use_errno=True)
        libc.prctl.restype = ctypes.c_int
        require(libc.prctl(36, 1, 0, 0, 0) == 0, "PR_SET_CHILD_SUBREAPER failed")
        observed = ctypes.c_int(0)
        require(libc.prctl(37, ctypes.byref(observed), 0, 0, 0) == 0
                and observed.value == 1, "PR_GET_CHILD_SUBREAPER differs")

    def run(self, argv, cwd, stdout, stderr, env):
        self.check()
        self.enable_subreaper()
        record = {"argv": argv, "cwd": str(cwd), "new_session": True,
                  "subreaper_observed": True, "outer_started_ns": self.started_ns,
                  "deadline_ns": self.deadline_ns, "seen_processes": [], "cleanup_errors": []}
        self.session_record = record
        seen, child, wait_observation = {}, None, None
        before = resource.getrusage(resource.RUSAGE_CHILDREN)
        try:
            with Path(stdout).open("xb") as out, Path(stderr).open("xb") as err:
                child = subprocess.Popen(argv, cwd=cwd, env=env, stdout=out, stderr=err,
                                         start_new_session=True, close_fds=True)
                self.root_identity = proc_identity(child.pid, self.boot_id)
                require(self.root_identity is not None and self.root_identity["pgrp"] == child.pid
                        and self.root_identity["session"] == child.pid, "new session identity differs")
                record["leader"] = dict(self.root_identity)
                while True:
                    for row in group_members(child.pid, self.boot_id):
                        seen[(row["pid"], row["start_ticks"])] = row
                    self.check()
                    wait_observation = os.waitid(os.P_PID, child.pid,
                                                 os.WEXITED | os.WNOHANG | os.WNOWAIT)
                    if wait_observation is not None:
                        record["leader_exit_observed_ns"] = time.monotonic_ns()
                        break
                    time.sleep(0.05)
        except BaseException as error:
            record["error_type"], record["error"] = type(error).__name__, str(error)
        finally:
            if child is not None:
                try:
                    members = group_members(child.pid, self.boot_id)
                    for row in members:
                        seen[(row["pid"], row["start_ticks"])] = row
                    record["live_descendants_at_leader_exit"] = [row for row in members
                        if row["pid"] != child.pid and row["state"] not in ("Z", "X")]
                except BaseException as error:
                    record["cleanup_errors"].append(repr(error))
                try:
                    record["kill_requested_ns"] = time.monotonic_ns()
                    self.kill_owned_group()
                    child.wait(timeout=1)
                    record["exit_code"] = child.returncode
                except BaseException as error:
                    record["cleanup_errors"].append(repr(error))
                if child.returncode is not None:
                    self.root_identity = None
                cleanup_until = time.monotonic() + 2
                while time.monotonic() < cleanup_until:
                    try:
                        while os.waitpid(-1, os.WNOHANG)[0] > 0:
                            pass
                    except ChildProcessError:
                        pass
                    remaining = [row for row in seen.values()
                                 if same_process(row, proc_identity(row["pid"], self.boot_id))]
                    if not remaining:
                        break
                    time.sleep(0.02)
                record["survivors_after_cleanup"] = [row for row in seen.values()
                    if same_process(row, proc_identity(row["pid"], self.boot_id))]
                try:
                    record["group_members_after_cleanup"] = group_members(child.pid, self.boot_id)
                except BaseException as error:
                    record["cleanup_errors"].append(repr(error))
                    record["group_members_after_cleanup"] = None
            else:
                record["survivors_after_cleanup"] = []
                record["group_members_after_cleanup"] = []
            after = resource.getrusage(resource.RUSAGE_CHILDREN)
            record.update(seen_processes=sorted(seen.values(), key=lambda row: row["pid"]),
                          expired=self.expired or time.monotonic_ns() >= self.deadline_ns,
                          signal_number=self.signal_number, signal_kill_error=self.signal_kill_error,
                          finished_monotonic_ns=time.monotonic_ns(),
                          reaped_cpu_user_seconds=after.ru_utime-before.ru_utime,
                          reaped_cpu_system_seconds=after.ru_stime-before.ru_stime,
                          reaped_peak_rss_bytes=after.ru_maxrss*1024)
            record["accepted_exit"] = (record.get("exit_code") == 0 and not record["expired"]
                and "error" not in record and not record["cleanup_errors"]
                and not record.get("live_descendants_at_leader_exit")
                and not record["survivors_after_cleanup"]
                and record["group_members_after_cleanup"] == [] and record["signal_kill_error"] is None)
        return record
