# Copyright 2026 TrillionniumFoundation
# SPDX-License-Identifier: Apache-2.0
"""Whole-method host locking; an advisory protocol, not hardware CAS."""
from functools import wraps
from pathlib import Path
import fcntl
import os
import stat
from host_backend import require


def open_lock(database):
    path = Path(database)
    require(path.is_absolute() and path.resolve() == path, "E_F64_DATABASE_PATH")
    if path.exists():
        info = path.lstat()
        require(stat.S_ISREG(info.st_mode) and info.st_nlink == 1
                and info.st_uid == os.geteuid() and info.st_mode & 0o022 == 0,
                "E_F64_DATABASE_FILE")
    lock = path.with_name(path.name + ".f64-owner-lock")
    fd = os.open(lock, os.O_RDWR | os.O_CREAT | os.O_NOFOLLOW | os.O_CLOEXEC, 0o600)
    try:
        info = os.fstat(fd)
        require(stat.S_ISREG(info.st_mode) and info.st_nlink == 1
                and info.st_uid == os.geteuid() and info.st_mode & 0o077 == 0,
                "E_F64_LOCK_FILE")
        return fd
    except BaseException:
        os.close(fd)
        raise


def serialized(method):
    @wraps(method)
    def call(self, *args, **kwargs):
        require(not self._method_active, "E_F64_REENTRANT")
        try:
            fcntl.flock(self._lock_fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            require(False, "E_F64_HOST_BUSY")
        self._method_active = True
        try:
            return method(self, *args, **kwargs)
        finally:
            self._method_active = False
            fcntl.flock(self._lock_fd, fcntl.LOCK_UN)
    return call
