"""Durable create-only records and an observed numerical capsule for the fixed run."""
import ctypes
import hashlib
import json
import os
from pathlib import Path
import platform
import sys


def sync_directory(path):
    fd = os.open(path, os.O_RDONLY | os.O_DIRECTORY | os.O_CLOEXEC)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)


def sync_ancestors(path):
    for directory in (Path(path), *Path(path).parents):
        sync_directory(directory)


def sync_file(path):
    with Path(path).open("rb") as stream:
        os.fsync(stream.fileno())


def write(path, value):
    path = Path(path)
    with path.open("x") as stream:
        json.dump(value, stream, sort_keys=True, allow_nan=False, separators=(",", ":"))
        stream.write("\n")
        stream.flush()
        os.fsync(stream.fileno())
    sync_directory(path.parent)


def runtime_record(control_path, control_sha):
    import numpy as np
    digest = lambda path: hashlib.sha256(Path(path).read_bytes()).hexdigest()
    if digest(control_path) != control_sha:
        raise ValueError("original pinned MXCSR reader changed")
    control = ctypes.CDLL(str(Path(control_path).resolve()))
    control.hepta_read_mxcsr.argtypes = []
    control.hepta_read_mxcsr.restype = ctypes.c_uint
    csr = int(control.hepta_read_mxcsr())
    if csr & 0xe040:
        raise ValueError("round-to-nearest and gradual underflow required before entropy/evaluation")
    return dict(python=platform.python_version(), python_executable_sha256=digest(sys.executable),
        numpy_version=np.__version__, numpy_extension_sha256=digest(np._core._multiarray_umath.__file__),
        dispatch=np.lib.introspect.opt_func_info(
            func_name="^(exp|add|subtract|multiply|divide)$", signature="float64"),
        mxcsr_hex=hex(csr), mxcsr_mode_bits=csr & 0xe040, round_to_nearest=True,
        flush_to_zero=False, denormals_are_zero=False, numeric_reader_sha256=control_sha,
        cpu_affinity=sorted(os.sched_getaffinity(0)),
        scope="Observed current interpreter/NumPy/dispatch/MXCSR; not the original CPU7 numeric-admission capsule.")
