"""Authenticate local source closure and observe the fixed numerical profile."""
import ctypes
import hashlib
import importlib
import importlib.util
import json
import math
import os
from pathlib import Path
import resource
import signal
import sys
import time

FILE_CAP = 32 << 20


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def read_pin(path, expected, size=None):
    with Path(path).open("rb") as stream:
        raw = stream.read(FILE_CAP + 1)
    if len(raw) > FILE_CAP or digest(raw) != expected or (size is not None and len(raw) != size):
        raise ValueError("complete bounded bytes differ: " + Path(path).name)
    return raw


def inside(root, relative):
    path = Path(relative)
    if path.is_absolute() or ".." in path.parts:
        raise ValueError("relative authenticated source path required")
    resolved = (Path(root) / path).resolve()
    resolved.relative_to(Path(root).resolve())
    return resolved


def authenticate(root, pinned, protocol):
    """Check the entire closure before importing any numerical/research module."""
    locations = {}
    for group, base in (("local_sources", root), ("original_sources", pinned),
                        ("research_dependencies", Path(root).parent)):
        for name, spec in protocol[group].items():
            path = inside(base, spec["path"])
            read_pin(path, spec["sha256"])
            if name in locations:
                raise ValueError("duplicate module identity")
            locations[name] = (path, spec["sha256"])
    return locations


def import_verified(locations):
    """Reject foreign preloads and resolve the WHOLE closure before any import."""
    directories = sorted({str(path.parent) for path, _ in locations.values()})
    sys.path[:0] = directories
    research = {name: item for name, item in locations.items() if not name.startswith("_")}
    for name, (path, expected) in research.items():
        if not name.isidentifier():
            raise ValueError("flat authenticated module identity required")
        loaded = sys.modules.get(name)
        if loaded is not None:
            if (name != __name__ or loaded is not sys.modules[__name__]
                    or Path(loaded.__file__).resolve() != path):
                raise ValueError("preloaded module/source identity differs: " + name)
        spec = importlib.util.find_spec(name)
        if (spec is None or spec.origin is None or Path(spec.origin).resolve() != path
                or digest(path.read_bytes()) != expected):
            raise ValueError("pre-import module/source identity differs: " + name)
    modules = {}
    for name, (path, expected) in research.items():
        module = importlib.import_module(name)
        if Path(module.__file__).resolve() != path or digest(path.read_bytes()) != expected:
            raise ValueError("imported module/source identity differs: " + name)
        modules[name] = module
    return modules


def numeric_profile(modules, control_path, control_sha):
    np, fresh = importlib.import_module("numpy"), modules["fresh_io"]
    if np.__version__ != "2.3.5" or not sys.dont_write_bytecode:
        raise ValueError("fixed NumPy2.3.5 and no bytecode writes required")
    for key in ("OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS", "MKL_NUM_THREADS", "NUMEXPR_NUM_THREADS"):
        if os.environ.get(key) != "1":
            raise ValueError("single numerical thread environment required")
    if (len(os.sched_getaffinity(0)) != 1 or signal.getsignal(signal.SIGCHLD) != signal.SIG_DFL
            or not hasattr(os, "fork") or not hasattr(os, "pidfd_open")
            or not hasattr(signal, "pidfd_send_signal")):
        raise ValueError("original-group single-owner Linux numerical profile required")
    soft, hard = resource.getrlimit(resource.RLIMIT_CPU)
    if any(v != resource.RLIM_INFINITY and v < 125 for v in (soft, hard)):
        raise ValueError("parent CPU envelope exceeds inherited profile")
    read_pin(control_path, control_sha, 15024)
    capsule = fresh.runtime_record(control_path, control_sha)
    control = ctypes.CDLL(str(Path(control_path).resolve()))
    control.hepta_read_mxcsr.argtypes = []
    control.hepta_read_mxcsr.restype = ctypes.c_uint

    def check_mode():
        if int(control.hepta_read_mxcsr()) & 0xe040:
            raise ValueError("RN/gradual numeric mode changed")
    check_mode()
    return capsule, check_mode


def same_runtime(a, b):
    # Exception sticky flags vary with arithmetic; mode bits are checked explicitly.
    return {k: v for k, v in a.items() if k != "mxcsr_hex"} == {
        k: v for k, v in b.items() if k != "mxcsr_hex"}


def process_cpu():
    a, b = resource.getrusage(resource.RUSAGE_SELF), resource.getrusage(resource.RUSAGE_CHILDREN)
    return a.ru_utime + a.ru_stime + b.ru_utime + b.ru_stime


def verify_origin(origin):
    if (type(origin.get("monotonic")) not in (int, float)
            or type(origin.get("cpu_before_download")) not in (int, float)
            or type(origin.get("pid")) is not int or origin["pid"] != os.getpid()
            or not math.isfinite(origin["monotonic"]) or origin["monotonic"] > time.monotonic()
            or origin["monotonic"] < 0 or not math.isfinite(origin["cpu_before_download"])
            or not 0 <= origin["cpu_before_download"] <= process_cpu()):
        raise ValueError("same-process origin before first transfer required")


def verify_input_objects(root, transport):
    if transport is None:
        raise ValueError("transport objects not frozen; no real execution")
    records = []
    for spec in transport["objects"]:
        raw = read_pin(inside(root, spec["path"]), spec["sha256"], spec["bytes"])
        records.append(dict(path=spec["path"], bytes=len(raw), sha256=digest(raw)))
    if not records or len({row["path"] for row in records}) != len(records):
        raise ValueError("complete unique transport objects required")
    return records
