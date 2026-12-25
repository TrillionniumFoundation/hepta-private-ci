"""Linux x86_64 Landlock ABI >=4: owned-tree writes plus verified null device; no TCP."""
import ctypes
import os
import platform
import stat

WRITE_MASK = (1 << 1) | sum(1 << bit for bit in range(4, 15))
NULL_WRITE_ACCESS = 1 << 1


class Ruleset(ctypes.Structure):
    _fields_ = [("handled_access_fs", ctypes.c_uint64), ("handled_access_net", ctypes.c_uint64)]


class PathRule(ctypes.Structure):
    _pack_ = 1
    _fields_ = [("allowed_access", ctypes.c_uint64), ("parent_fd", ctypes.c_int32)]


def checked_null_device():
    path = "/dev/null"
    if os.path.realpath(path, strict=True) != path:
        raise ValueError("NULL_DEVICE_NOT_CANONICAL")
    before = os.lstat(path)
    if stat.S_ISLNK(before.st_mode):
        raise ValueError("NULL_DEVICE_SYMLINK")
    descriptor = os.open(path, os.O_PATH | os.O_NOFOLLOW | os.O_CLOEXEC)
    try:
        opened = os.fstat(descriptor)
        if not stat.S_ISCHR(opened.st_mode) or opened.st_rdev != os.makedev(1, 3):
            raise ValueError("NULL_DEVICE_IDENTITY")
        after = os.lstat(path)
        fields = ("st_dev", "st_ino", "st_mode", "st_rdev")
        if any(getattr(before, key) != getattr(opened, key)
                or getattr(after, key) != getattr(opened, key) for key in fields):
            raise ValueError("NULL_DEVICE_CHANGED_DURING_OPEN")
        return descriptor, dict(path=path, kind="character_device", major=1, minor=3,
            st_dev=opened.st_dev, st_ino=opened.st_ino, st_rdev=opened.st_rdev,
            canonical_non_symlink_verified=True, fd_flags="O_PATH|O_NOFOLLOW|O_CLOEXEC",
            allowed_access=NULL_WRITE_ACCESS, access_name="LANDLOCK_ACCESS_FS_WRITE_FILE")
    except BaseException:
        os.close(descriptor)
        raise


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
    null_descriptor = None
    try:
        null_descriptor, null_identity = checked_null_device()
        rule = PathRule(WRITE_MASK, directory)
        if libc.syscall(445, ruleset, 1, ctypes.byref(rule), 0) != 0:
            raise OSError(ctypes.get_errno(), "LANDLOCK_RULE_FAILED")
        null_rule = PathRule(NULL_WRITE_ACCESS, null_descriptor)
        if libc.syscall(445, ruleset, 1, ctypes.byref(null_rule), 0) != 0:
            raise OSError(ctypes.get_errno(), "LANDLOCK_NULL_DEVICE_RULE_FAILED")
        libc.prctl.argtypes = [ctypes.c_int, ctypes.c_ulong, ctypes.c_ulong, ctypes.c_ulong, ctypes.c_ulong]
        if libc.prctl(38, 1, 0, 0, 0) != 0:
            raise OSError(ctypes.get_errno(), "NO_NEW_PRIVS_FAILED")
        if libc.syscall(446, ruleset, 0) != 0:
            raise OSError(ctypes.get_errno(), "LANDLOCK_RESTRICT_FAILED")
    finally:
        if null_descriptor is not None:
            os.close(null_descriptor)
        os.close(directory)
        os.close(ruleset)
    return dict(abi=abi, handled_fs_mask=WRITE_MASK, writable_tree=str(root),
        write_exceptions=[null_identity], write_permissions_expanded_by_device_exception=True,
        denied_tcp_bind_connect=True, original_source_content_writes_denied=True,
        unhandled_metadata_operations=["chmod", "chown", "setxattr", "utime"],
        syscall_source="fixed actual ROG linux/landlock.h and asm/unistd_64.h")
