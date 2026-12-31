#!/usr/bin/env python3
"""Linux owned-child lifecycle helper; no build or subprocess launch on import."""
import ctypes
import os
import signal
import sys
import time


def need(value, message):
    if not value:
        raise RuntimeError(message)


def child_witness():
    """Empty only on ECHILD; a nonempty return is not an exhaustive PID list."""
    try:
        item = os.waitid(os.P_ALL, 0, os.WEXITED | os.WNOHANG | os.WNOWAIT)
    except ChildProcessError:
        return []
    if item is None:
        return [{"state": "live child exists", "pid": None}]
    return [{"state": "unreaped terminated child", "pid": item.si_pid,
             "status": item.si_status}]


class OwnedChildren:
    def __init__(self):
        need(sys.platform == "linux", "Linux subreaper required")
        need(not child_witness(), "fresh controller already has children")
        libc = ctypes.CDLL(None, use_errno=True)
        libc.prctl.argtypes = [ctypes.c_int, ctypes.c_ulong, ctypes.c_ulong,
                              ctypes.c_ulong, ctypes.c_ulong]
        libc.prctl.restype = ctypes.c_int
        before = ctypes.c_int()
        need(libc.prctl(37, ctypes.addressof(before), 0, 0, 0) == 0,
             "cannot read task subreaper state")
        need(libc.prctl(36, 1, 0, 0, 0) == 0,
             "cannot enable task subreaper")
        after = ctypes.c_int()
        need(libc.prctl(37, ctypes.addressof(after), 0, 0, 0) == 0
             and after.value == 1, "subreaper readback mismatch")
        self.identity = {"controller_pid": os.getpid(), "before": before.value,
                         "after": after.value, "scope": "this controller only"}

    @staticmethod
    def group_exists(process):
        try:
            os.killpg(process.pid, 0)
            return True
        except ProcessLookupError:
            return False

    @staticmethod
    def reap_group(process):
        rows = []
        process.poll()
        while True:
            try:
                pid, status = os.waitpid(-process.pid, os.WNOHANG)
            except ChildProcessError:
                break
            if pid == 0:
                break
            code = os.waitstatus_to_exitcode(status)
            if pid == process.pid:
                process.returncode = code
            rows.append({"pid": pid, "wait_status": status, "exit_code": code})
        return rows

    def settle(self, process, original_deadline, force=False):
        """Only a Popen created by this controller with start_new_session=True.

        Check the group even if its leader exited. Subreaper adoption makes
        orphaned same-group descendants waitable here. All signals target only
        that new group. Unexpected live descendants cause stage failure even
        if they can be cleaned up. An escaped live child is an incomplete
        cleanup, never a success; this helper does not claim an OS sandbox.
        """
        began = time.monotonic()
        reaped = self.reap_group(process)
        leader_returncode_before_cleanup = process.returncode
        group_alive = self.group_exists(process)
        unexpected_residual = leader_returncode_before_cleanup is not None and group_alive
        row = {"owned_session_and_group": process.pid, "signals": [], "errors": [],
               "reaped": reaped,
               "leader_returncode_before_cleanup": leader_returncode_before_cleanup,
               "unexpected_residual_after_leader_exit": unexpected_residual}
        # Cleanup is separately bounded to 2+5 seconds. Exceeding the original
        # work deadline always remains failure, even if cleanup later succeeds.
        if force or leader_returncode_before_cleanup is None or group_alive:
            for sig, duration in ((signal.SIGTERM, 2.0), (signal.SIGKILL, 5.0)):
                if not self.group_exists(process):
                    break
                try:
                    os.killpg(process.pid, sig)
                    row["signals"].append(int(sig))
                except ProcessLookupError:
                    break
                except OSError as exc:
                    row["errors"].append({"class": type(exc).__name__,
                                          "message": str(exc)})
                stop = time.monotonic() + duration
                while self.group_exists(process) and time.monotonic() < stop:
                    row["reaped"].extend(self.reap_group(process))
                    time.sleep(min(0.01, max(0, stop - time.monotonic())))
        row["reaped"].extend(self.reap_group(process))
        row.update({"returncode": process.returncode,
                    "direct_child_reaped": process.returncode is not None,
                    "group_empty": not self.group_exists(process),
                    "remaining_child_witness": child_witness(),
                    "elapsed_seconds": time.monotonic() - began,
                    "within_original_work_deadline": time.monotonic() < original_deadline})
        row["cleanup_complete"] = (row["direct_child_reaped"] and row["group_empty"]
                                   and not row["remaining_child_witness"])
        row["normal_stage_may_succeed"] = (row["cleanup_complete"]
                                          and not unexpected_residual
                                          and not force
                                          and row["returncode"] == 0
                                          and row["within_original_work_deadline"])
        return row
