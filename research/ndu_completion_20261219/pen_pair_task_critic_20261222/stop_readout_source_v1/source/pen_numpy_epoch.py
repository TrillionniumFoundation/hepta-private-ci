"""New PEN NumPy-only epoch. Reuses the frozen Reader and loaded-set accounting; no old epoch admission."""
import hashlib
import os
from pathlib import Path
import sys
import time
import ctypes
import re
import recovered_runtime as old

MAP_CAP = 1 << 20
BYTE_CAP, CALL_CAP, OPEN_CAP = 2 << 30, 16384, 4100
FILE_CAP, MODULE_CAP = 2048, 4096
READER_FILE_CAP, READER_CAP = 512, 8
PROFILE_SCHEMA = "hepta.pen-pair.numpy-runtime-profile.v1"
NUMPY_VERSION = "2.3.5"
THREAD_ENV = {name: "1" for name in ("OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS",
    "MKL_NUM_THREADS", "NUMEXPR_NUM_THREADS", "VECLIB_MAXIMUM_THREADS")}
MODULE_ROLES = ("numpy", "numpy._core._multiarray_umath", "numpy.linalg._umath_linalg")
PROFILE_FIELDS = {"schema", "actual", "numpy_version", "executable", "prefix",
    "exec_prefix", "python_version", "site_packages", "boot_paths", "allowed_roots",
    "files", "module_files", "blas_libraries", "thread_queries"}


def validate_profile(p, discovery=False):
    need(type(p) is dict and set(p) == PROFILE_FIELDS and p["schema"] == PROFILE_SCHEMA
         and p["actual"] is True and p["numpy_version"] == NUMPY_VERSION,
         "actual_new_NumPy_profile_not_historical_epoch")
    for key in ("executable", "prefix", "exec_prefix", "site_packages"):
        value = p[key]
        need(type(value) is str and Path(value).is_absolute(), "absolute_profile_" + key)
    need(type(p["python_version"]) is str and p["python_version"] == sys.version
         and sys.executable == p["executable"] and sys.prefix == p["prefix"]
         and sys.exec_prefix == p["exec_prefix"] and sys.version_info[:2] == (3, 14),
         "new_actual_python_identity")
    need(p["boot_paths"] == ["/usr/lib/python314.zip", "/usr/lib/python3.14",
                            "/usr/lib/python3.14/lib-dynload"], "fixed_314_stdlib_paths")
    roots = p["allowed_roots"]
    need(type(roots) is list and 1 <= len(roots) <= 8 and len(set(roots)) == len(roots),
         "bounded_new_runtime_roots")
    for root in roots:
        need(type(root) is str and Path(root).is_absolute() and root != "/"
             and Path(root).resolve(strict=True) == Path(root) and Path(root).is_dir(),
             "canonical_explicit_runtime_root")
    site = Path(p["site_packages"])
    need(site.resolve(strict=True) == site and site.is_dir()
         and any(site.is_relative_to(Path(root)) for root in roots), "new_site_packages")
    files = p["files"]
    need(type(files) is dict and 3 <= len(files) <= 128 and p["executable"] in files,
         "bounded_current_critical_files")
    for name, row in files.items():
        need(type(name) is str and type(row) is dict and
             set(row) == {"path", "resolved", "links", "bytes", "sha256", "natural"}
             and row["path"] == name and Path(name).is_absolute()
             and type(row["bytes"]) is int and 0 < row["bytes"] <= 512 << 20
             and type(row["sha256"]) is str and re.fullmatch("[0-9a-f]{64}", row["sha256"])
             and type(row["natural"]) is dict, "full_new_critical_row")
    need(type(p["module_files"]) is dict and set(p["module_files"]) == set(MODULE_ROLES)
         and all(name in files for name in p["module_files"].values()),
         "three_actual_NumPy_module_files")
    libraries = p["blas_libraries"]
    need(type(libraries) is list and (0 if discovery else 1) <= len(libraries) <= 4
         and len(set(libraries)) == len(libraries) and all(name in files for name in libraries),
         "actual_bounded_BLAS_libraries")
    queries = p["thread_queries"]
    need(type(queries) is list and len(queries) == len(libraries), "one_query_per_BLAS_library")
    seen = set()
    for query in queries:
        need(type(query) is dict and set(query) == {"library", "symbol", "abi", "expected"}
             and query["library"] in libraries and query["library"] not in seen
             and type(query["symbol"]) is str
             and re.fullmatch("[A-Za-z_][A-Za-z_0-9]{0,127}", query["symbol"])
             and query["abi"] == "int(void)" and type(query["expected"]) is int
             and query["expected"] == 1, "actual_thread_query_abi_not_a_guessed_symbol")
        seen.add(query["library"])
    need(seen == set(libraries), "complete_declared_BLAS_thread_query_set")
    return p



def static_field(value, name, default=None):
    data = vars(value)
    if name in data:
        return data[name]
    for kind in type(value).__mro__:
        if name in vars(kind):
            return vars(kind)[name]
    return default


def need(ok, why):
    if not ok:
        raise ValueError(why)


class ReaderBook(dict):
    """Keep old.Reader's local gates and reserve each actual request globally first."""
    def __init__(self, values, owner):
        self.owner = owner
        super().__init__(values)

    def __setitem__(self, key, value):
        if key in ("reserved_bytes", "read_calls", "opens"):
            delta = value - self.get(key, 0)
            need(type(delta) is int and delta >= 0, "monotone_reader_account")
            self.owner._actual_reserve(delta if key == "reserved_bytes" else 0,
                                       delta if key == "read_calls" else 0,
                                       delta if key == "opens" else 0)
        super().__setitem__(key, value)


class NumpyEpoch:
    def __init__(self, source, output, profile, work_deadline, final_deadline, *, discovery=False):
        need(type(discovery) is bool, "explicit_discovery_mode")
        self.discovery = discovery
        self.source, self.output, self.profile = source, output, validate_profile(profile, discovery)
        self.deadline, self.final_deadline = work_deadline, final_deadline
        self.allowed = (source,) + tuple(Path(root) for root in profile["allowed_roots"])
        self._thread_functions = []
        self._process_handle = None
        self.expected, self.logical = {}, {}
        self._active_reader = None
        self.obs = dict(discovery=discovery, reserved_bytes=0, returned_bytes=0, reserved_calls=0, returned_calls=0,
                        opens=0, maps_reads=0, readers=[], preflight={}, snapshots={},
                        profile_metadata_drift=[], settings={}, cleanup_errors=[], reader_file_cap=READER_FILE_CAP,
                        reader_cap=READER_CAP,
                        actual_IO_reservations=dict(bytes=0, calls=0, opens=0))

    def _reserve(self, size, calls, opens=1):
        need(time.monotonic() < self.deadline, "current_epoch_deadline")
        need(0 <= size and self.obs["reserved_bytes"] + size <= BYTE_CAP
             and self.obs["reserved_calls"] + calls <= CALL_CAP
             and self.obs["opens"] + opens <= OPEN_CAP, "current_epoch_total_IO")
        self.obs["reserved_bytes"] += size
        self.obs["reserved_calls"] += calls
        self.obs["opens"] += opens

    def _actual_reserve(self, size, calls, opens):
        book = self.obs["actual_IO_reservations"]
        need(time.monotonic() < self.deadline and book["bytes"] + size <= BYTE_CAP
             and book["calls"] + calls <= CALL_CAP and book["opens"] + opens <= OPEN_CAP,
             "current_epoch_actual_pre_IO_cap")
        book["bytes"] += size; book["calls"] += calls; book["opens"] += opens

    def _target(self, path):
        need(path.is_absolute(), "absolute_loaded_member")
        target = path.resolve(strict=True)
        need(any(target.is_relative_to(root) for root in self.allowed), "loaded_member_outside_roots")
        need(target.parent.resolve(strict=True) == target.parent, "canonical_loaded_parent")
        return target

    def _reader(self):
        if self._active_reader is None or self._active_reader.obs["opens"] >= READER_FILE_CAP:
            need(len(self.obs["readers"]) < READER_CAP, "current_epoch_reader_shard_cap")
            self._active_reader = old.Reader()
            self._active_reader.obs = ReaderBook(self._active_reader.obs, self)
            self.obs["readers"].append(self._active_reader.obs)
