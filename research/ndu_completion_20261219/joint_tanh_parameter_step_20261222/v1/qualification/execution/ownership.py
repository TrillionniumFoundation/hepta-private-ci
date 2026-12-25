"""Own one leader/group; require kernel ECHILD to confirm final emptiness."""
import ctypes as C
import errno
import os
import platform
import signal
import subprocess
import time
from pathlib import Path

WAIT = os.WEXITED | os.WNOHANG | os.WNOWAIT
TERMINAL = {os.CLD_EXITED, os.CLD_KILLED, os.CLD_DUMPED}


def info_dict(info):
    return None if info is None else {name: getattr(info, name) for name in
        ("si_pid", "si_uid", "si_signo", "si_status", "si_code")}


def namespace_identity():
    return {name: os.readlink("/proc/self/ns/" + name) for name in ("pid", "pid_for_children")}


class SigSet(C.Structure):
    _fields_ = [("words", C.c_ulong * 16)]


class SigAction(C.Structure):
    _fields_ = [("handler", C.c_void_p), ("mask", SigSet), ("flags", C.c_int), ("restorer", C.c_void_p)]


class Owner:
    def __init__(self, emit):
        self.emit, self.process, self.group_attempted, self.reaped = emit, None, False, False
        self.namespace = None

    def prepare(self):
        assert platform.system() == "Linux" and platform.machine().lower() in {"x86_64", "amd64"}
        assert platform.libc_ver()[0] == "glibc" and C.sizeof(C.c_void_p) == 8
        assert C.sizeof(SigSet) == 128 and C.sizeof(SigAction) == 152
        assert SigAction.flags.offset == 136 and SigAction.restorer.offset == 144
        assert signal.getsignal(signal.SIGCHLD) == signal.SIG_DFL
        libc = C.CDLL(None, use_errno=True)
        libc.sigaction.argtypes = [C.c_int, C.POINTER(SigAction), C.POINTER(SigAction)]
        libc.sigaction.restype = C.c_int
        disposition = SigAction()
        if libc.sigaction(signal.SIGCHLD, None, C.byref(disposition)) != 0:
            raise OSError(C.get_errno(), "SIGCHLD disposition cannot be read")
        assert disposition.handler is None and not disposition.flags & 2  # SA_NOCLDWAIT
        status = Path("/proc/self/status").read_text().splitlines()
        assert int(next(line.split()[1] for line in status if line.startswith("Threads:"))) == 1
        self.namespace = namespace_identity()
        assert self.namespace["pid"] == self.namespace["pid_for_children"]
        try:
            unexpected = os.waitid(os.P_ALL, 0, WAIT)
        except ChildProcessError as error:
            assert error.errno == errno.ECHILD
        else:
            raise RuntimeError("fresh owner already has children: " + str(info_dict(unexpected)))
        libc.prctl.argtypes = [C.c_int, C.c_ulong, C.c_ulong, C.c_ulong, C.c_ulong]
        libc.prctl.restype = C.c_int
        if libc.prctl(36, 1, 0, 0, 0) != 0:
            raise OSError(C.get_errno(), "cannot enable own subreaper")
        enabled = C.c_int()
        if libc.prctl(37, C.addressof(enabled), 0, 0, 0) != 0 or enabled.value != 1:
            raise RuntimeError("subreaper setting not confirmed")
        self.emit({"event": "owner_prepared", "pid_from_getpid": os.getpid(), "namespace": self.namespace,
                   "sigchld_flags": disposition.flags, "initial_waitid": "ECHILD", "subreaper": True})

    def launch(self, command, stdout, stderr):
        assert self.process is None and self.namespace is not None
        assert namespace_identity() == self.namespace
        self.process = subprocess.Popen(command, stdout=stdout, stderr=stderr, start_new_session=True)
        self.emit({"event": "leader_created", "pid_from_popen": self.process.pid,
                   "pid_coordinate_source": "OS child-creation result in this owner's PID namespace"})

    def observe_leader(self):
        assert self.process is not None and not self.reaped
        assert namespace_identity() == self.namespace
        info = os.waitid(os.P_PID, self.process.pid, WAIT)
        if info is not None:
            assert info.si_pid == self.process.pid and info.si_code in TERMINAL
        return info

    def wait_leader(self, seconds):
        deadline, polls = time.monotonic() + seconds, 0
        while True:
            info = self.observe_leader()
            polls += 1
            if info is not None or time.monotonic() >= deadline:
                self.emit({"event": "leader_observed_unreaped", "polls": polls,
                           "info": info_dict(info), "timed_out": info is None})
                return info is None
            time.sleep(min(0.01, max(0, deadline-time.monotonic())))

    def terminate_group_once(self):
        assert not self.group_attempted and not self.reaped
        assert namespace_identity() == self.namespace
        info = self.observe_leader()  # ECHILD is an ownership failure, never ignored.
        pid = self.process.pid
        assert os.getpgid(pid) == pid and os.getsid(pid) == pid
        self.emit({"event": "group_signal_precondition", "leader_pid_from_popen": pid,
                   "group_from_getpgid": pid, "session_from_getsid": pid,
                   "leader_unreaped": True, "info": info_dict(info), "namespace": self.namespace})
        self.group_attempted = True
        self.emit({"event": "group_signal_attempt", "signal": "SIGKILL", "pgid": pid})
        try:
            os.killpg(pid, signal.SIGKILL)
        except ProcessLookupError:
            if info is None:
                raise RuntimeError("live owned leader has no confirmed process group")
            self.emit({"event": "group_signal_result", "result": "ESRCH_after_terminal_leader"})
        else:
            self.emit({"event": "group_signal_result", "result": "syscall_success"})

    def reap_leader(self):
        assert not self.reaped
        self.observe_leader()  # ECHILD must not become a guessed Popen exit status.
        code = self.process.wait(timeout=5)
        self.reaped = True
        self.emit({"event": "leader_reaped", "exit_code": code})
        return code

    def drain_adopted(self):
        assert self.reaped
        deadline, rows, live_polls = time.monotonic()+5, [], 0
        while True:
            try:
                info = os.waitid(os.P_ALL, 0, WAIT)
            except ChildProcessError as error:
                if error.errno != errno.ECHILD:
                    raise
                result = {"complete": True, "final_waitid": "ECHILD", "observed": rows, "live_polls": live_polls}
                self.emit({"event": "adopted_final", **result})
                return result
            if info is not None:
                assert info.si_pid > 0 and info.si_code in TERMINAL
                self.emit({"event": "adopted_terminal_unreaped", "info": info_dict(info),
                           "pid_coordinate_source": "waitid result in this owner's PID namespace"})
                reaped = os.waitid(os.P_PID, info.si_pid, os.WEXITED | os.WNOHANG)
                assert info_dict(reaped) == info_dict(info)
                rows.append(info_dict(reaped))
                self.emit({"event": "adopted_reaped", "info": info_dict(reaped)})
            else:
                live_polls += 1
            if time.monotonic() >= deadline:
                result = {"complete": False, "cleanup_incomplete": True, "final_waitid": "not_ECHILD",
                          "observed": rows, "live_polls": live_polls,
                          "reason": "live or changing adopted children remain; no unproven PID is signalled"}
                self.emit({"event": "adopted_final", **result})
                return result
            time.sleep(0.01)
