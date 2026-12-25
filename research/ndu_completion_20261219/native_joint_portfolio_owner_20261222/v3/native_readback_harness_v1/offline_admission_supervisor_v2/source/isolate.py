"""Linux x86_64 Landlock ABI >=4: owned-tree content writes only; no TCP."""
import ctypes
import os
import platform

WRITE_MASK = (1 << 1) | sum(1 << bit for bit in range(4, 15))


class Ruleset(ctypes.Structure):
    _fields_ = [("handled_access_fs", ctypes.c_uint64), ("handled_access_net", ctypes.c_uint64)]


class PathRule(ctypes.Structure):
    _pack_ = 1
    _fields_ = [("allowed_access", ctypes.c_uint64), ("parent_fd", ctypes.c_int32)]


def restrict_to(root):
    if platform.machine() != "x86_64":
        raise RuntimeError("LANDLOCK_ARCH_NOT_PINNED")
    libc = ctypes.CDLL(None, use_errno=True)
    libc.syscall.restype = ctypes.c_long
    abi = libc.syscall(444, ctypes.c_void_p(0), ctypes.c_size_t(0), ctypes.c_uint(1))
    if abi < 4:
        raise RuntimeError("LANDLOCK_ABI4_REQUIRED:" + str(abi) + ":" + str(ctypes.get_errno()))
    attr = Ruleset(WRITE_MASK, 3)
    ruleset = libc.syscall(444, ctypes.byref(attr), ctypes.sizeof(attr), 0)
    if ruleset < 0:
        raise OSError(ctypes.get_errno(), "LANDLOCK_CREATE_FAILED")
    directory = os.open(root, os.O_PATH | os.O_DIRECTORY | os.O_CLOEXEC)
    try:
        rule = PathRule(WRITE_MASK, directory)
        if libc.syscall(445, ruleset, 1, ctypes.byref(rule), 0) != 0:
            raise OSError(ctypes.get_errno(), "LANDLOCK_RULE_FAILED")
        libc.prctl.argtypes = [ctypes.c_int, ctypes.c_ulong, ctypes.c_ulong, ctypes.c_ulong, ctypes.c_ulong]
        if libc.prctl(38, 1, 0, 0, 0) != 0:
            raise OSError(ctypes.get_errno(), "NO_NEW_PRIVS_FAILED")
        if libc.syscall(446, ruleset, 0) != 0:
            raise OSError(ctypes.get_errno(), "LANDLOCK_RESTRICT_FAILED")
    finally:
        os.close(directory)
        os.close(ruleset)
    return dict(abi=abi, handled_fs_mask=WRITE_MASK, writable_tree=str(root),
        denied_tcp_bind_connect=True, original_source_content_writes_denied=True,
        unhandled_metadata_operations=["chmod", "chown", "setxattr", "utime"],
        syscall_source="fixed actual ROG linux/landlock.h and asm/unistd_64.h")
