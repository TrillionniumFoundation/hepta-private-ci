"""Own-child cleanup only; no attach, shared-service action or external PID input."""
import ctypes
import errno
import os
import signal
import time


class CleanupFailure(Exception):
    def __init__(self, code):
        self.code = code
        super().__init__(code)


def bounded_proc(path, cap):
    fd = os.open(path, os.O_RDONLY | os.O_CLOEXEC | os.O_NOFOLLOW)
    try:
        data = os.read(fd, cap + 1)
    finally:
        os.close(fd)
    if len(data) > cap:
        raise CleanupFailure("proc_metadata_limit")
    return data


class OwnedChildren:
    def __init__(self):
        self.parent = os.getpid()
        self.tracer = None
        self.rows = []
        self.reaped = set()
        self.signalled = set()
        self.errors = []
        self.work = dict(proc_reads=0, wait4_attempted=0, wait4_completed=0,
                         signals_attempted=0, signals_sent=0,
                         children_reaped=0, descendant_records=0)
        self.no_children = False
        self.enabled = False
        self.cleanup_attempted = False
        self.cleanup_completed = False
        self.local_terminal_confirmed = False

    def enable(self):
        # Linux PR_SET_CHILD_SUBREAPER / PR_GET_CHILD_SUBREAPER.
        libc = ctypes.CDLL(None, use_errno=True)
        value = ctypes.c_int(0)
        if libc.prctl(36, 1, 0, 0, 0) != 0:
            raise CleanupFailure("subreaper_set_failed")
        if libc.prctl(37, ctypes.byref(value), 0, 0, 0) != 0 or value.value != 1:
            raise CleanupFailure("subreaper_get_failed")
        if not hasattr(os, "pidfd_open") or not hasattr(signal, "pidfd_send_signal"):
            raise CleanupFailure("pidfd_unavailable")
        fd = os.pidfd_open(self.parent, 0)
        try:
            signal.pidfd_send_signal(fd, 0, None, 0)
        finally:
            os.close(fd)
        self.enabled = True

    def children(self):
        self.work["proc_reads"] += 1
        data = bounded_proc("/proc/self/task/%d/children" % self.parent, 8192)
        words = data.split()
        if len(words) > 128 or any(not x.isdigit() for x in words):
            raise CleanupFailure("child_inventory_limit")
        values = [int(x) for x in words]
        if len(values) != len(set(values)):
            raise CleanupFailure("child_inventory_duplicate")
        return values

    def child_identity(self, pid):
        self.work["proc_reads"] += 1
        data = bounded_proc("/proc/%d/stat" % pid, 4096)
        pos = data.rfind(b") ")
        if pos < 0:
            raise CleanupFailure("child_stat_format")
        fields = data[pos + 2:].split()
        if len(fields) < 20 or not fields[1].isdigit() or not fields[19].isdigit():
            raise CleanupFailure("child_stat_format")
        if int(fields[1]) != self.parent:
            return None
        return int(fields[19])

    def signal_child(self, pid, sig):
        fd = None
        try:
            before = self.child_identity(pid)
            if before is None:
                return
            key = (pid, before, sig)
            if key in self.signalled:
                return
            if len(self.signalled) >= 256:
                raise CleanupFailure("signal_inventory_limit")
            fd = os.pidfd_open(pid, 0)
            if self.child_identity(pid) != before:
                raise CleanupFailure("child_identity_changed")
            self.work["signals_attempted"] += 1
            signal.pidfd_send_signal(fd, sig, None, 0)
            self.work["signals_sent"] += 1
            self.signalled.add(key)
        except ProcessLookupError:
            return
        finally:
            if fd is not None:
                os.close(fd)

    def reap(self):
        for _ in range(129):
            self.work["wait4_attempted"] += 1
            try:
                pid, status, usage = os.wait4(-1, os.WNOHANG)
            except ChildProcessError:
                self.no_children = True
                return
            self.work["wait4_completed"] += 1
            if pid == 0:
                self.no_children = False
                return
            if pid in self.reaped or len(self.reaped) >= 128:
                raise CleanupFailure("reap_inventory_limit")
            self.reaped.add(pid)
            self.rows.append({
                "role": "tracer" if pid == self.tracer else "adopted_descendant",
                "exit_code": os.waitstatus_to_exitcode(status),
                "user_cpu_seconds": usage.ru_utime,
                "system_cpu_seconds": usage.ru_stime,
                "max_rss_kib": usage.ru_maxrss,
            })
            self.work["children_reaped"] += 1
            self.work["descendant_records"] += int(pid != self.tracer)
        raise CleanupFailure("reap_loop_limit")

    def tracer_exit(self):
        for row in self.rows:
            if row["role"] == "tracer":
                return row["exit_code"]
        return None

    def settled(self):
        self.reap()
        live = self.children()
        complete = self.no_children and not live
        if complete and self.tracer is not None:
            complete = self.tracer in self.reaped
        return complete

    def cleanup(self):
        self.cleanup_attempted = True
        try:
            if not self.enabled:
                self.local_terminal_confirmed = self.tracer is None
                self.cleanup_completed = self.local_terminal_confirmed
                return
            # setsid changes PGID/SID, not the subreaper's descendant ownership.
            # Exiting the fixed tracer also applies EXITKILL to its tracees.
            for sig, seconds in ((signal.SIGTERM, 2.0), (signal.SIGKILL, 8.0)):
                deadline = time.monotonic() + seconds
                while True:
                    if self.settled():
                        self.local_terminal_confirmed = True
                        self.cleanup_completed = True
                        return
                    for pid in self.children():
                        self.signal_child(pid, sig)
                    if time.monotonic() >= deadline:
                        break
                    time.sleep(0.02)
            self.local_terminal_confirmed = self.settled()
            self.cleanup_completed = self.local_terminal_confirmed
        except BaseException as exc:
            self.errors.append(getattr(exc, "code", type(exc).__name__))
            self.cleanup_completed = False
            self.local_terminal_confirmed = False

    def public(self):
        # Raw wait4 scopes are retained; do not sum them as a de-duplicated tree cost.
        return {"subreaper_enabled": self.enabled,
                "cleanup_attempted": self.cleanup_attempted,
                "cleanup_completed": self.cleanup_completed,
                "local_terminal_confirmed": self.local_terminal_confirmed,
                "terminal_unknown": not self.local_terminal_confirmed,
                "work": dict(self.work), "wait4_records": list(self.rows),
                "errors": list(self.errors),
                "cost_scope": "raw own-child wait4; not independent provider/service cost"}
