"""Source-only current-executor profile for the frozen paired W/G control.

No scientific imports at module load. The admitted entry applies process
limits before calling this module. This revision uses a Python audit boundary,
not a new seccomp or container guarantee. Arrow may create ordinary in-process
threads; actual process CPU includes all of them.
"""
from __future__ import annotations
import ctypes
import hashlib
import json
import os
from pathlib import Path
import struct
import sys

PREFIXES = ("numpy", "pandas", "scipy", "pyarrow", "threadpoolctl")
THREAD_ENV = ("OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS", "MKL_NUM_THREADS",
              "NUMEXPR_NUM_THREADS", "NUMEXPR_MAX_THREADS",
              "VECLIB_MAXIMUM_THREADS", "BLIS_NUM_THREADS")
MAX_IMAGE = 128 * 1024 * 1024
MAX_IMAGES = 4000
MAX_IMAGE_TOTAL = 512 * 1024 * 1024

def need(ok, message):
    if not ok:
        raise RuntimeError(message)

def image(path):
    p = Path(path)
    need(p.is_absolute() and p.is_file(), "missing absolute runtime image")
    before = p.stat()
    need(0 <= before.st_size <= MAX_IMAGE, "runtime image size")
    digest = hashlib.sha256()
    amount = 0
    with p.open("rb") as stream:
        while True:
            block = stream.read(1024 * 1024)
            if not block:
                break
            amount += len(block)
            need(amount <= MAX_IMAGE, "runtime image streaming size")
            digest.update(block)
    after = p.stat()
    need((before.st_dev, before.st_ino, before.st_size, before.st_mtime_ns) ==
         (after.st_dev, after.st_ino, after.st_size, after.st_mtime_ns)
         and amount == before.st_size, "runtime image changed while reading")
    return {"path": str(p), "bytes": amount, "sha256": digest.hexdigest()}

def verify_files(metadata, checkpoint):
    need(metadata.get("schema") == "corewsp-current-real-control-runtime-files-v1"
         and metadata.get("metadata_complete") is True
         and metadata.get("errors") == [], "runtime metadata incomplete")
    files = metadata["file_pins"]
    need(0 < len(files) <= MAX_IMAGES, "runtime file count")
    seen, total, compact = set(), 0, hashlib.sha256()
    for expected in files:
        checkpoint()
        need(expected["path"] not in seen, "duplicate runtime path")
        seen.add(expected["path"])
        got = image(expected["path"])
        need(got == {k: expected[k] for k in ("path", "bytes", "sha256")},
             "runtime image digest mismatch: " + expected["path"])
        total += got["bytes"]
        need(total <= MAX_IMAGE_TOTAL, "runtime complete byte bound")
        compact.update(json.dumps(got, sort_keys=True, separators=(",", ":")).encode())
        compact.update(b"\n")
    need(len(files) == metadata["file_count"]
         and total == metadata["total_image_bytes"], "runtime manifest totals")
    return {"all_pinned_files_equal": True, "file_count": len(files),
            "total_bytes": total, "ordered_actual_records_sha256": compact.hexdigest(),
            "scope": "pinned package RECORD files except bytecode, private site, selected images",
            "full_OS_or_transitive_native_closure_claimed": False}

def audit_boundary(work, preparation, private_site, denied):
    writable = Path(work).resolve()
    readonly = [Path(preparation).resolve(), Path(private_site).resolve(),
                Path(sys.prefix).resolve(), Path("/usr"), Path("/lib"),
                Path("/lib64"), Path("/etc"), Path("/sys/devices/system/cpu"),
                Path("/proc/self").resolve(), Path("/proc/self")]
    def within(path, root):
        return path == root or root in path.parents
    def deny(event, detail):
        if len(denied) < 128:
            denied.append({"event": event, "detail": str(detail)[:512]})
        raise PermissionError("paired control audit denial: " + event)
    def path_ok(value, writing, event):
        if isinstance(value, int):
            return
        try:
            p = Path(os.fsdecode(value)).resolve()
        except (TypeError, ValueError):
            deny(event, "non-path argument")
        if within(p, writable):
            return
        if not writing and any(within(p, root) for root in readonly):
            return
        deny(event, str(p))
    def hook(event, args):
        if event == "open":
            value, mode, flags = args
            writing = (isinstance(mode, str) and any(c in mode for c in "wax+"))
            if isinstance(flags, int):
                writing = writing or bool(flags & (os.O_WRONLY | os.O_RDWR |
                              os.O_CREAT | os.O_TRUNC | os.O_APPEND))
            path_ok(value, writing, event)
        elif event in ("os.listdir", "os.scandir"):
            if args and args[0] is not None:
                path_ok(args[0], False, event)
        elif event in ("os.remove", "os.rmdir", "os.mkdir", "os.chmod",
                       "os.chown", "os.utime", "os.truncate"):
            path_ok(args[0], True, event)
        elif event in ("os.rename", "os.link", "os.symlink"):
            path_ok(args[0], True, event)
            path_ok(args[1], True, event)
        elif (event == "subprocess.Popen" or event.startswith("socket.")
              or event in ("os.system", "os.exec", "os.posix_spawn",
                           "os.spawn", "os.fork", "os.forkpty", "pty.spawn")):
            deny(event, "process or network request")
    sys.addaudithook(hook)
    return {"type": "Python audit events plus independent process resource limits",
            "writes_only_under": str(writable), "input_files_read_only": True,
            "subprocess_and_socket_audit_events_denied": True,
            "kernel_syscall_filter_installed": False,
            "native_thread_creation_kernel_blocked": False,
            "not_a_container_or_native_syscall_security_claim": True}

def thread_snapshot(expected_affinity):
    directory = Path("/proc/self/task")
    tids = sorted(int(p.name) for p in directory.iterdir() if p.name.isdigit())
    need(len(tids) <= 128, "thread observation bound")
    alive, vanished = [], []
    for tid in tids:
        try:
            affinity = sorted(os.sched_getaffinity(tid))
        except ProcessLookupError:
            vanished.append(tid)
            continue
        need(affinity == expected_affinity, "observed thread affinity differs")
        alive.append({"tid": tid, "affinity": affinity})
    return {"observed_threads": alive, "vanished_during_snapshot": vanished,
            "snapshot_only_not_hard_thread_limit": True}

def before_import(metadata, expected_cpu, checkpoint):
    need(sys.version == metadata["python"]["version"], "Python version")
    need(image(Path(sys.executable).resolve()) ==
         {k: metadata["python"][k] for k in ("path", "bytes", "sha256")},
         "Python executable")
    need(sys.byteorder == "little" and struct.calcsize("d") == 8
         and struct.calcsize("P") == 8, "required little-endian 64-bit image")
    uname = os.uname()
    need(uname.machine == "x86_64", "current native image architecture")
    affinity = sorted(os.sched_getaffinity(0))
    need(affinity == [expected_cpu], "single CPU affinity")
    for name in THREAD_ENV:
        need(os.environ.get(name) == "1", "thread environment: " + name)
    need(os.environ.get("PYTHONHASHSEED") == "0", "requested hash environment")
    need(sys.dont_write_bytecode, "bytecode disabled")
    preexisting = sorted(n for n in sys.modules if n.split(".")[0] in PREFIXES)
    need(not preexisting, "scientific modules imported before runtime gate")
    complete = verify_files(metadata, checkpoint)
    libm = ctypes.CDLL(metadata["runtime_images"]["libm"]["path"],
                      mode=os.RTLD_LOCAL | os.RTLD_NOW)
    libm.fegetround.argtypes = []
    libm.fegetround.restype = ctypes.c_int
    need(libm.fegetround() == 0, "FE_TONEAREST required")
    profile = {"uname": dict(zip(("sysname", "nodename", "release", "version", "machine"), uname)),
               "python": metadata["python"], "affinity": affinity,
               "byteorder": sys.byteorder, "FE_TONEAREST": True,
               "thread_environment": {n: os.environ[n] for n in THREAD_ENV},
               "hash_seed_environment_requested": os.environ.get("PYTHONHASHSEED"),
               "ignore_environment_flag": sys.flags.ignore_environment,
               "actual_hash_seed_zero_claimed": False,
               "hash_environment_is_ignored_under_isolated_mode": bool(sys.flags.ignore_environment),
               "runtime_files_before": complete,
               "private_site": metadata["private_site"],
               "whole_image_parity_with_previous_Colab_claimed": False,
               "full_MXCSR_or_subnormal_domain_qualification_claimed": False}
    return {"metadata": metadata, "libm": libm, "affinity": affinity,
            "profile": profile, "cache_integrated": False,
            "arrow_thread_configuration_calls": 0}

def loaded_profile(state, np, pd, scipy, pa, threadpoolctl, checkpoint, first=False):
    metadata = state["metadata"]
    modules = {"numpy": np, "pandas": pd, "scipy": scipy, "pyarrow": pa,
               "threadpoolctl": threadpoolctl}
    for name, module in modules.items():
        need(module.__version__ == metadata["distributions"][name]["version"],
             "loaded distribution version: " + name)
    allowed = {row["path"]: row for row in metadata["file_pins"]}
    if first:
        need(not state["cache_integrated"], "one libc cache integration")
        controller = threadpoolctl.ThreadpoolController
        need(threadpoolctl.__version__ == "3.6.0"
             and isinstance(controller._system_libraries, dict),
             "pinned threadpoolctl cache shape")
        need("libc" not in controller._system_libraries,
             "unexpected preexisting libc cache")
        libc = ctypes.CDLL(metadata["runtime_images"]["libc"]["path"],
                          mode=os.RTLD_NOLOAD | os.RTLD_LOCAL)
        need(hasattr(libc, "dl_iterate_phdr"), "already loaded libc inventory entry")
        controller._system_libraries["libc"] = libc
        state["cache_integrated"] = True
        state["libc_cache_handle"] = libc
        pa.set_cpu_count(1)
        pa.set_io_thread_count(1)
        state["arrow_thread_configuration_calls"] = 2
    need(state["cache_integrated"], "libc cache integration missing")
    need(pa.cpu_count() == 1 and pa.io_thread_count() == 1, "Arrow pool configuration")
    checkpoint()
    pools = threadpoolctl.threadpool_info()
    need(bool(pools), "no observed BLAS pool")
    for pool in pools:
        need(pool["num_threads"] == 1, "actual thread pool count")
        path = str(Path(pool["filepath"]).resolve())
        need(path in allowed, "BLAS image outside pinned runtime files")
        need(image(path) == {k: allowed[path][k] for k in ("path", "bytes", "sha256")},
             "BLAS image changed")
    loaded, other_numeric = [], []
    for name, module in sorted(sys.modules.items()):
        if name.split(".")[0] not in PREFIXES:
            if name.split(".")[0] in ("numexpr", "bottleneck"):
                other_numeric.append(name)
            continue
        file = getattr(module, "__file__", None)
        if not file:
            continue
        path = str(Path(file).resolve())
        need(path in allowed, "loaded numeric source outside pinned file manifest: " + path)
        loaded.append({"module": name, "path": path, "sha256": allowed[path]["sha256"]})
    need(not other_numeric, "unexpected optional numerical engine imported")
    need(state["libm"].fegetround() == 0, "rounding changed")
    profile = dict(state["profile"])
    profile.update(loaded_distribution_versions={n: m.__version__ for n,m in modules.items()},
                   loaded_numeric_modules=loaded, actual_threadpool_info=pools,
                   thread_snapshot=thread_snapshot(state["affinity"]),
                   arrow_cpu_count=pa.cpu_count(), arrow_io_thread_count=pa.io_thread_count(),
                   arrow_thread_configuration_calls=state["arrow_thread_configuration_calls"],
                   libc_cache_integration={
                     "scope": "this process ThreadpoolController._system_libraries['libc']",
                     "method": "pinned already-loaded libc via RTLD_NOLOAD before ordinary threadpool_info",
                     "installed_threadpoolctl_source_modified": False,
                     "actual_call_path_integration_explicit": True})
    return profile

def after(state, modules, checkpoint):
    result = loaded_profile(state, *modules, checkpoint, first=False)
    result["runtime_files_after"] = verify_files(state["metadata"], checkpoint)
    need(result["runtime_files_after"] ==
         state["profile"]["runtime_files_before"], "runtime complete image changed")
    result["all_before_after_runtime_images_unchanged"] = True
    return result

