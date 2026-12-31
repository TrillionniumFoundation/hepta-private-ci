"""Read-only interpreter and stdlib identity; no fixture or candidate import."""
import ctypes
import decimal
import hashlib
import importlib
import json
import os
from pathlib import Path
import platform
import resource
import stat
import sys
import sysconfig
import zlib

def pin(path):
    path = Path(path).resolve(strict=True)
    st = path.stat()
    if not stat.S_ISREG(st.st_mode) or not 0 < st.st_size <= 67108864:
        raise ValueError("BOUNDED_ENVIRONMENT_FILE")
    digest = hashlib.sha256()
    count = 0
    stream = path.open("rb")
    failure = traceback = None
    try:
        while True:
            chunk = stream.read(65536)
            if not chunk:
                break
            count += len(chunk)
            if count > 67108864:
                raise ValueError("ENVIRONMENT_FILE_CAP")
            digest.update(chunk)
    except BaseException as error:
        failure, traceback = error, error.__traceback__
    finally:
        try:
            stream.close()
        except BaseException as error:
            if failure is None:
                failure, traceback = error, error.__traceback__
    if failure is not None:
        raise failure.with_traceback(traceback)
    if count != st.st_size:
        raise ValueError("ENVIRONMENT_SIZE_CHANGED")
    return dict(path=str(path), bytes=count, sha256=digest.hexdigest())

names = ("json", "hashlib", "zipfile", "pathlib", "fractions", "decimal", "ctypes",
         "resource", "signal", "subprocess", "zlib", "_hashlib", "_decimal", "_ctypes")
files = {str(Path(sys.executable).resolve())}
modules = []
for name in names:
    module = importlib.import_module(name)
    source = getattr(module, "__file__", None)
    real = str(Path(source).resolve()) if source else None
    if real:
        files.add(real)
    modules.append(dict(name=name, file=real))
maps = Path("/proc/self/maps").read_text()
for line in maps.splitlines():
    fields = line.split()
    if fields and fields[-1].startswith("/") and any(
            token in fields[-1] for token in ("libpython", "libc.so", "libm.so", "libz.so", "libffi.so")):
        files.add(str(Path(fields[-1]).resolve()))
rows = [pin(path) for path in sorted(files)]
if len(rows) > 64 or sum(row["bytes"] for row in rows) > 134217728:
    raise ValueError("ENVIRONMENT_TOTAL_BOUND")
affinity = sorted(os.sched_getaffinity(0))
if 0 not in affinity or sys.version_info < (3, 11):
    raise ValueError("VERSION_OR_PINNED_CPU")
free = os.statvfs("/tmp")
if free.f_bavail * free.f_frsize < 536870912:
    raise ValueError("TMP_FREE_512_MIB")
libc = ctypes.CDLL(None, use_errno=True)
libc.prctl.argtypes = [ctypes.c_int, ctypes.c_ulong, ctypes.c_ulong, ctypes.c_ulong, ctypes.c_ulong]
libc.prctl.restype = ctypes.c_int
value = ctypes.c_int(0)
if libc.prctl(37, ctypes.addressof(value), 0, 0, 0) != 0:
    raise OSError(ctypes.get_errno(), "PR_GET_CHILD_SUBREAPER")
output = dict(schema="hepta.unsmoothed32.environment-observation.v1",
    python_executable=str(Path(sys.executable).resolve()), python_version=sys.version,
    python_version_tuple=list(sys.version_info[:3]), platform=platform.platform(),
    machine=platform.machine(), os_name=os.name, identity_files=rows, imported_stdlib=modules,
    zlib_version=zlib.ZLIB_VERSION, zlib_runtime_version=zlib.ZLIB_RUNTIME_VERSION,
    libmpdec_version=decimal.__libmpdec_version__, compiler=platform.python_compiler(),
    existing_affinity=affinity, intended_affinity=[0],
    existing_rlimits=dict(address_space=list(resource.getrlimit(resource.RLIMIT_AS)),
                         file_size=list(resource.getrlimit(resource.RLIMIT_FSIZE))),
    actual_enforcement="PER_PROCESS_AS_ONLY_AT_EXECUTION",
    aggregate_owned_cgroup_memory_verified=False, aggregate_owned_cgroup_memory_bytes=None,
    tmp=dict(device=os.stat("/tmp").st_dev, available_bytes=free.f_bavail * free.f_frsize),
    child_subreaper_query_supported=True, current_subreaper=value.value,
    scientific_imports=0, fixture_calls=0, candidate_calls=0, reference_calls=0)
print(json.dumps(output, sort_keys=True, indent=2, allow_nan=False), flush=True)
