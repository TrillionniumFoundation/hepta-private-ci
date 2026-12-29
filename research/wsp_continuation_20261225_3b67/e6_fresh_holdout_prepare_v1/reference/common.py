"""Bounded immutable artifacts; this module performs no sampling or fitting."""
from pathlib import Path
from fractions import Fraction as F
import hashlib
import json
import os
import stat
import time

MAX_BITS = 16384
DIRECT = "spectral_lsq159"
ADAM = "adam_lsq159"
POLICIES = ("e6", "zero159", DIRECT, ADAM)
THREAD_KEYS = ("OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS", "MKL_NUM_THREADS",
               "NUMEXPR_NUM_THREADS", "VECLIB_MAXIMUM_THREADS", "BLIS_NUM_THREADS")

def require(ok, code):
    if not ok:
        raise ValueError(code)

def identity(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}

def wire(value):
    return (json.dumps(value, sort_keys=True, separators=(",", ":"),
                       allow_nan=False, ensure_ascii=False) + "\n").encode()

def bounded(value):
    require(abs(value.numerator).bit_length() <= MAX_BITS
            and value.denominator.bit_length() <= MAX_BITS, "FRACTION_BIT_CAP")
    return value

def read(path, pin=None, maximum=16 << 20):
    path = Path(path)
    fd = os.open(path, os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0))
    try:
        a = os.fstat(fd)
        require(stat.S_ISREG(a.st_mode) and a.st_nlink == 1
                and 0 <= a.st_size <= maximum, "BOUNDED_SINGLE_LINK_INPUT")
        with os.fdopen(fd, "rb", closefd=False) as stream:
            raw = stream.read(maximum + 1)
        b = os.fstat(fd)
        fields = lambda s: (s.st_dev, s.st_ino, s.st_size, s.st_mtime_ns, s.st_ctime_ns)
        require(fields(a) == fields(b) and len(raw) <= maximum, "INPUT_STABLE")
    finally:
        os.close(fd)
    if pin is not None:
        require(identity(raw) == pin, "INPUT_PIN:" + path.name)
    return raw

def write_new(path, raw):
    path = Path(path)
    require(type(raw) is bytes, "BYTE_OUTPUT")
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("xb") as stream:
        stream.write(raw)
        stream.flush()
        os.fsync(stream.fileno())
    fd = os.open(path.parent, os.O_RDONLY | getattr(os, "O_DIRECTORY", 0))
    try:
        os.fsync(fd)
    finally:
        os.close(fd)
    return identity(raw)

def write_json(path, value):
    return write_new(path, wire(value))

def safe_relative(name):
    p = Path(name)
    require(type(name) is str and not p.is_absolute() and p.parts
            and all(v not in ("", ".", "..") for v in p.parts), "SAFE_RELATIVE")
    return p

def verify_map(root, pins):
    return {name: read(Path(root) / safe_relative(name), pin)
            for name, pin in sorted(pins.items())}

def manifest(root, relative_paths):
    return {name: identity(read(Path(root) / safe_relative(name)))
            for name in sorted(relative_paths)}

def exact_norm2(np, delta):
    require(delta.shape == (3, 53) and delta.dtype == np.dtype("<f8")
            and np.isfinite(delta).all(), "FINITE_159")
    return bounded(sum((F(float(x)) ** 2 for x in delta.reshape(-1)), F()))

def numeric_profile(np):
    import threadpoolctl
    dependency_path=Path(threadpoolctl.__file__)
    dependency_pin=identity(read(dependency_path,maximum=1<<18))
    require(dependency_path.resolve()==Path(__file__).with_name("threadpoolctl.py").resolve()
            and threadpoolctl.__version__=="3.6.0"
            and dependency_pin=={"bytes":50722,"sha256":"12fb9526b6a74d2e686b7ec148dc165c3587999b14fa86984aa180e10802400b"},
            "PINNED_TASK_PRIVATE_THREADPOOLCTL")
    require(all(os.environ.get(k) == "1" for k in THREAD_KEYS), "SINGLE_THREAD_ENV")
    pools = threadpoolctl.threadpool_info()
    require(pools and all(x["num_threads"] == 1 for x in pools), "SINGLE_THREAD_POOLS")
    import platform
    core = Path(np._core._multiarray_umath.__file__)
    return {
        "python": platform.python_version(), "numpy": np.__version__,
        "machine": platform.machine(),
        "threadpoolctl": {"version":threadpoolctl.__version__,"source":dependency_pin},
        "numpy_core": identity(read(core, maximum=64 << 20)),
        "threadpools": [{
            k: x.get(k) for k in ("user_api", "internal_api", "num_threads",
                                  "prefix", "version", "threading_layer", "architecture")
        } for x in pools],
        "thread_env": {k: os.environ[k] for k in THREAD_KEYS},
    }

def duration(start):
    return {"wall_seconds": time.monotonic() - start[0],
            "process_cpu_seconds": time.process_time() - start[1]}
