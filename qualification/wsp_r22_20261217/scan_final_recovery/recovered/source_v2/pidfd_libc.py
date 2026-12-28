# Copyright 2026 Muvon Un Limited
# SPDX-License-Identifier: Apache-2.0
"""Linux libc pidfd adapter for this owner only; no general signal endpoint."""
from __future__ import annotations

import ctypes
import errno
import os
import signal
import sys


class PidfdBridge:
    """Use public libc wrappers, not guessed syscall numbers.

    open_process is used only for self in preflight or for a PID read from this
    subreaper's direct-children file. The caller must recheck its PPID before kill.
    """

    def __init__(self):
        if sys.platform != "linux":
            raise RuntimeError("Linux pidfd interfaces are required")
        self._libc = ctypes.CDLL(None, use_errno=True)
        try:
            self._open = self._libc.pidfd_open
            self._signal = self._libc.pidfd_send_signal
        except AttributeError as error:
            raise RuntimeError("public libc pidfd symbols are required") from error
        self._open.argtypes = (ctypes.c_int, ctypes.c_uint)
        self._open.restype = ctypes.c_int
        self._signal.argtypes = (ctypes.c_int, ctypes.c_int, ctypes.c_void_p, ctypes.c_uint)
        self._signal.restype = ctypes.c_int

    @staticmethod
    def _error(operation):
        number = ctypes.get_errno() or errno.EIO
        raise OSError(number, operation + ": " + os.strerror(number))

    def open_process(self, pid):
        if type(pid) is not int or not 0 < pid <= 0x7fffffff:
            raise ValueError("positive Linux pid_t required")
        ctypes.set_errno(0)
        fd = self._open(pid, 0)
        if fd < 0:
            self._error("pidfd_open")
        return fd

    def _send(self, fd, signum):
        if type(fd) is not int or not 0 <= fd <= 0x7fffffff:
            raise ValueError("open pidfd integer required")
        if type(signum) is not int or signum not in (0, int(signal.SIGKILL)):
            raise ValueError("only self-check signal0 or owned-child SIGKILL")
        ctypes.set_errno(0)
        result = self._signal(fd, signum, None, 0)
        if result < 0:
            self._error("pidfd_send_signal")
        if result != 0:
            raise RuntimeError("unexpected libc pidfd_send_signal return")

    def kill_owned(self, fd):
        # Only reap_remaining calls this, after its original PPID ownership check.
        self._send(fd, int(signal.SIGKILL))

    def self_check(self):
        fd = self.open_process(os.getpid())
        try:
            if os.get_inheritable(fd):
                raise RuntimeError("pidfd must be close-on-exec")
            self._send(fd, 0)
        finally:
            os.close(fd)
        return {
            "schema": "hepta.weightcode_scan.libc_pidfd_selfcheck_v1",
            "implementation": "process-linked libc public symbols via ctypes",
            "python_os_pidfd_open_present": hasattr(os, "pidfd_open"),
            "python_signal_pidfd_send_signal_present": hasattr(signal, "pidfd_send_signal"),
            "open_flags": 0,
            "send_flags": 0,
            "siginfo": None,
            "self_pid": os.getpid(),
            "self_open_returned": True,
            "self_signal0_returned_zero": True,
            "self_fd_close_on_exec": True,
            "self_fd_closed": True,
            "children_started": 0,
            "model_calls": 0,
        }
