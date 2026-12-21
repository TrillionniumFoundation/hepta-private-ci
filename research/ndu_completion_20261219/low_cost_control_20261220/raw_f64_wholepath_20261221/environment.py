"""Actual new numerical environment and bounded load observations; no tuning."""
import contextlib
import ctypes as C
import io
import os
from pathlib import Path
import platform
import sys

from common import THREADS, PYTHON_SHA, identity, require


def load_observation():
    cgroup_lines = Path("/proc/self/cgroup").read_text().splitlines()
    unified = [x.split(":", 2)[2] for x in cgroup_lines if x.startswith("0::")]
    cgroup = {}
    if len(unified) == 1:
        root = Path("/sys/fs/cgroup") / unified[0].lstrip("/")
        for name in ("cpu.max", "cpu.stat", "memory.max", "memory.current", "pids.current"):
            file = root / name
            cgroup[name] = file.read_text().strip() if file.is_file() else None
    stat = next(line for line in Path("/proc/stat").read_text().splitlines() if line.startswith("cpu "))
    return dict(load_average=list(os.getloadavg()), aggregate_cpu_ticks=[int(v) for v in stat.split()[1:]],
                own_cgroup=cgroup, affinity=sorted(os.sched_getaffinity(0)),
                concurrency_proved_absent=False)


def snapshot():
    import numpy as np
    require(platform.system() == "Linux" and platform.machine() == "x86_64" and sys.byteorder == "little",
            "New fixed Linux x86_64 little-endian runtime")
    require(platform.python_version() == "3.14.4" and np.__version__ == "2.3.5"
            and identity(sys.executable)["sha256"] == PYTHON_SHA, "New interpreter and NumPy identity")
    require(Path(np.__file__).resolve().is_relative_to(Path(sys.prefix).resolve())
            and sys.prefix != sys.base_prefix, "Existing isolated NumPy installation")
    require(all(os.environ.get(name) == "1" for name in THREADS), "Fixed single-thread environment")
    libm = C.CDLL("libm.so.6")
    libm.fegetround.argtypes, libm.fegetround.restype = [], C.c_int
    require(libm.fegetround() == 0, "Linux FE_TONEAREST; do not mutate caller floating-point state")
    libraries = sorted({line.split()[-1] for line in Path("/proc/self/maps").read_text().splitlines()
                        if "/" in line and "openblas" in line.lower() and ".so" in line})
    require(len(libraries) == 1, "Exactly one observed NumPy OpenBLAS library")
    blas = C.CDLL(libraries[0], mode=os.RTLD_LOCAL | os.RTLD_NOW)
    names = ("scipy_openblas_get_num_threads64_", "openblas_get_num_threads64_",
             "scipy_openblas_get_num_threads", "openblas_get_num_threads")
    getter_name = next((name for name in names if hasattr(blas, name)), None)
    require(getter_name is not None, "Declared C thread getter must exist; unknown is a prerequisite failure")
    getter = getattr(blas, getter_name)
    getter.argtypes, getter.restype = [], C.c_int
    threads = int(getter())
    require(threads == 1, "Actual OpenBLAS thread count must be one")
    configuration, runtime = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(configuration):
        np.show_config()
    with contextlib.redirect_stdout(runtime):
        np.show_runtime()
    cpu_model = next((line.split(":", 1)[1].strip() for line in Path("/proc/cpuinfo").read_text().splitlines()
                      if line.startswith("model name")), None)
    return dict(python=platform.python_version(), executable=sys.executable, numpy=np.__version__,
        numpy_file=np.__file__, platform=platform.platform(), machine=platform.machine(),
        cpu_model=cpu_model, logical_cpus=os.cpu_count(), byteorder=sys.byteorder,
        thread_environment={key: os.environ[key] for key in THREADS},
        fegetround=0, openblas_path=libraries[0], openblas_identity=identity(libraries[0]),
        openblas_thread_getter=getter_name, openblas_threads=threads,
        numpy_configuration=configuration.getvalue(), numpy_runtime=runtime.getvalue(),
        load=load_observation())
