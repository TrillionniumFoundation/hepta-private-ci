"""Explicit target Linux seal constants for Python builds omitting macros.

Observed installed UAPI: linux/fcntl.h uses F_LINUX_SPECIFIC_BASE+9/+10;
asm-generic/fcntl.h defines that base as 1024. The x86_64 glibc header
independently lists 1033/1034 and the same four seal bits. Header hashes and
exact lines are retained in PREDECESSOR_FAILURE.json. This uses the existing
fcntl.fcntl interface; every kernel error remains an execution failure.
"""
import fcntl
import platform

UAPI = {
    "F_ADD_SEALS": 1033,
    "F_GET_SEALS": 1034,
    "F_SEAL_SEAL": 0x0001,
    "F_SEAL_SHRINK": 0x0002,
    "F_SEAL_GROW": 0x0004,
    "F_SEAL_WRITE": 0x0008,
}


def checked_seal_constants():
    if platform.system() != "Linux" or platform.machine() != "x86_64":
        raise ValueError("These constants belong to the admitted Linux x86_64 UAPI")
    for name, expected in UAPI.items():
        if hasattr(fcntl, name):
            actual = getattr(fcntl, name)
            if type(actual) is not int or actual != expected:
                raise ValueError("An exported fcntl constant contradicts the frozen target UAPI")
    return dict(UAPI)
