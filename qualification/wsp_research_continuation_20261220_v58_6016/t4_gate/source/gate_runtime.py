"""Frozen current-executor profile for one T4/C593 numerical proposal.

The audit boundary and process resource limits are explicit. This is not a
seccomp/container claim, a full OS closure, or BLAS/HiGHS bit reproducibility.
No numerical dependency is imported by this module.
"""
import ctypes
import hashlib
import json
import os
from pathlib import Path
import resource
import struct
import sys

NUMERIC_PREFIXES = ("numpy", "scipy", "threadpoolctl")
THREAD_ENV = ("OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS", "MKL_NUM_THREADS",
              "NUMEXPR_NUM_THREADS", "VECLIB_MAXIMUM_THREADS", "BLIS_NUM_THREADS")
MAX_IMAGE = 64 * 1024 * 1024
MAX_IMAGES = 4000
MAX_TOTAL = 384 * 1024 * 1024


def need(ok, message):
    if not ok:
        raise RuntimeError(message)


def image(path):
    p = Path(path)
    need(p.is_absolute() and p.is_file(), "absolute existing runtime image")
    before = p.stat()
    need(0 <= before.st_size <= MAX_IMAGE, "runtime image cap")
    h, amount = hashlib.sha256(), 0
    with p.open("rb") as f:
        while True:
            block = f.read(1024 * 1024)
            if not block:
                break
            amount += len(block)
            need(amount <= MAX_IMAGE, "runtime image streaming cap")
            h.update(block)
    after = p.stat()
    need((before.st_dev, before.st_ino, before.st_size, before.st_mtime_ns) ==
         (after.st_dev, after.st_ino, after.st_size, after.st_mtime_ns) and
         amount == before.st_size, "runtime image stable during read")
    return {"path": str(p), "bytes": amount, "sha256": h.hexdigest()}


def verify_images(metadata, deadline):
    need(metadata["schema"] == "hepta.gate4.current-runtime.v4" and
         metadata["errors"] == [], "complete metadata")
    pins = metadata["file_pins"]
    need(0 < len(pins) <= MAX_IMAGES, "runtime count cap")
    seen, total, h = set(), 0, hashlib.sha256()
    for pin in pins:
        deadline()
        need(pin["path"] not in seen, "unique runtime path")
        seen.add(pin["path"])
        got = image(pin["path"])
        need(got == pin, "runtime image differs: " + pin["path"])
        total += got["bytes"]
        need(total <= MAX_TOTAL, "runtime total cap")
        h.update(json.dumps(got, sort_keys=True, separators=(",", ":")).encode("ascii") + b"\n")
    need(total == metadata["total_bytes"] and len(pins) == metadata["file_count"],
         "runtime manifest totals")
    return {"count": len(pins), "bytes": total, "ordered_sha256": h.hexdigest(),
            "scope": metadata["file_scope"], "full_OS_or_native_transitive_closure": False}


def audit_boundary(work, preparation, input_roots, metadata, denied):
    work = Path(work).resolve()
    readable = [Path(preparation).resolve(), Path(sys.prefix).resolve(),
                Path(metadata["site_packages"]).resolve(), Path("/usr"), Path("/lib"),
                Path("/lib64"), Path("/etc"), Path("/sys/devices/system/cpu"),
                Path("/proc/self"), Path("/proc/self").resolve()]
    readable.extend(Path(p).resolve() for p in input_roots)
    def inside(p, r):
        return p == r or r in p.parents
    def deny(event, detail):
        if len(denied) < 128:
            denied.append({"event": event, "detail": str(detail)[:512]})
        raise PermissionError("gate4 audit denial: " + event)
    def check(value, writing, event):
        if isinstance(value, int):
            return
        try:
            p = Path(os.fsdecode(value)).resolve()
        except (TypeError, ValueError):
            deny(event, "invalid path")
        if inside(p, work):
            return
        if not writing and any(inside(p, r) for r in readable):
            return
        deny(event, str(p))
    def hook(event, args):
        if event == "open":
            value, mode, flags = args
            writing = isinstance(mode, str) and any(c in mode for c in "wax+")
            if isinstance(flags, int):
                writing |= bool(flags & (os.O_WRONLY | os.O_RDWR | os.O_CREAT |
                                         os.O_TRUNC | os.O_APPEND))
            check(value, writing, event)
        elif event in ("os.listdir", "os.scandir"):
            if args and args[0] is not None:
                check(args[0], False, event)
        elif event in ("os.remove", "os.rmdir", "os.mkdir", "os.chmod",
                       "os.chown", "os.utime", "os.truncate"):
            check(args[0], True, event)
        elif event in ("os.rename", "os.link", "os.symlink"):
            check(args[0], True, event)
            check(args[1], True, event)
        elif (event.startswith("socket.") or event == "subprocess.Popen" or
              event in ("os.system", "os.exec", "os.posix_spawn", "os.spawn",
                        "os.fork", "os.forkpty", "pty.spawn")):
            deny(event, "process or network operation")
    sys.addaudithook(hook)
    return {"boundary": "Python audit events and separate process resource limits",
            "writes_only_under": str(work), "network_or_child_process_audit_denied": True,
            "kernel_syscall_filter": False, "native_syscall_security_claim": False}


def thread_snapshot(affinity):
    observed, vanished = [], []
    tids = sorted(int(p.name) for p in Path("/proc/self/task").iterdir() if p.name.isdigit())
    need(len(tids) <= 128, "bounded thread observation")
    for tid in tids:
        try:
            got = sorted(os.sched_getaffinity(tid))
        except ProcessLookupError:
            vanished.append(tid)
            continue
        need(got == affinity, "observed thread outside one CPU affinity")
        observed.append({"tid": tid, "affinity": got})
    return {"observed": observed, "vanished": vanished,
            "snapshot_only_not_hard_thread_count": True}


def before_import(metadata, deadline):
    need(sys.version == metadata["python"]["version"], "Python version")
    need(image(Path(sys.executable).resolve()) ==
         {k: metadata["python"][k] for k in ("path", "bytes", "sha256")}, "Python bytes")
    need(sys.byteorder == "little" and struct.calcsize("d") == 8 and
         struct.calcsize("P") == 8 and os.uname().machine == "x86_64", "binary64/x86_64 image")
    need(resource.getrlimit(resource.RLIMIT_CPU) == (30, 31) and
         resource.getrlimit(resource.RLIMIT_AS) == (536870912, 536870912) and
         resource.getrlimit(resource.RLIMIT_FSIZE) == (4194304, 4194304) and
         resource.getrlimit(resource.RLIMIT_CORE) == (0, 0), "frozen child resource limits")
    affinity = sorted(os.sched_getaffinity(0))
    need(affinity == [0] and os.getpriority(os.PRIO_PROCESS, 0) >= 15, "CPU0/nice15")
    need(sys.dont_write_bytecode and sys.flags.isolated and sys.flags.no_site,
         "isolated no-site bytecode-disabled interpreter")
    for key in THREAD_ENV:
        need(os.environ.get(key) == "1", "thread environment: " + key)
    need(not any(n.split(".")[0] in NUMERIC_PREFIXES for n in sys.modules),
         "numeric import before profile")
    complete = verify_images(metadata, deadline)
    libm = ctypes.CDLL(metadata["runtime_images"]["libm"]["path"],
                      mode=os.RTLD_LOCAL | os.RTLD_NOW)
    libm.fegetround.argtypes, libm.fegetround.restype = [], ctypes.c_int
    need(libm.fegetround() == 0, "FE_TONEAREST")
    return {"metadata": metadata, "libm": libm, "affinity": affinity,
            "before": complete, "cache_integrated": False}


def loaded_profile(state, np, scipy, threadpoolctl, deadline, first=False):
    meta = state["metadata"]
    modules = {"numpy": np, "scipy": scipy, "threadpoolctl": threadpoolctl}
    allowed = {p["path"]: p for p in meta["file_pins"]}
    for name, module in modules.items():
        need(module.__version__ == meta["distributions"][name]["version"],
             "loaded version: " + name)
    if first:
        need(not state["cache_integrated"], "one ordinary libc cache integration")
        cache = threadpoolctl.ThreadpoolController._system_libraries
        need(type(cache) is dict and "libc" not in cache and threadpoolctl.__version__ == "3.6.0",
             "pinned threadpoolctl cache")
        libc = ctypes.CDLL(meta["runtime_images"]["libc"]["path"],
                          mode=os.RTLD_NOLOAD | os.RTLD_LOCAL)
        need(hasattr(libc, "dl_iterate_phdr"), "already loaded libc inventory")
        cache["libc"] = libc
        state["cache_integrated"], state["libc"] = True, libc
    need(state["cache_integrated"], "missing ordinary inventory cache")
    deadline()
    pools = threadpoolctl.threadpool_info()
    need(bool(pools), "observed numeric pools")
    for pool in pools:
        path = str(Path(pool["filepath"]).resolve())
        need(pool["num_threads"] == 1 and path in allowed, "one-thread pinned BLAS")
        need(image(path) == allowed[path], "loaded BLAS whole image")
    loaded = []
    for name, module in sorted(sys.modules.items()):
        top = name.split(".")[0]
        need(top not in ("pandas", "pyarrow", "torch", "jax", "tensorflow",
                         "numexpr", "bottleneck"), "undeclared numerical engine")
        if top not in NUMERIC_PREFIXES:
            continue
        path = getattr(module, "__file__", None)
        if path:
            path = str(Path(path).resolve())
            need(path in allowed, "loaded numerical source not in frozen manifest: " + path)
            loaded.append({"module": name, "path": path, "sha256": allowed[path]["sha256"]})
    need(state["libm"].fegetround() == 0, "rounding mode changed")
    return {"python": meta["python"], "uname": list(os.uname()),
            "versions": {n: m.__version__ for n, m in modules.items()},
            "loaded_numeric_modules": loaded, "actual_threadpool_info": pools,
            "thread_snapshot": thread_snapshot(state["affinity"]),
            "before_images": state["before"], "FE_TONEAREST": True,
            "full_MXCSR_subnormal_or_cross_platform_reproducibility": False,
            "HiGHS_threads_option": 1, "HiGHS_internal_thread_count_proved_by_BLAS_inventory": False,
            "hash_environment_ignored_under_isolated_mode": bool(sys.flags.ignore_environment),
            "thread_environment": {k: os.environ[k] for k in THREAD_ENV},
            "libc_cache_method": "pinned RTLD_NOLOAD before ordinary threadpool_info",
            "threadpoolctl_source_modified": False}


def ending(state, modules, deadline):
    out = loaded_profile(state, *modules, deadline, first=False)
    out["after_images"] = verify_images(state["metadata"], deadline)
    need(out["after_images"] == state["before"], "runtime images changed")
    out["all_pinned_runtime_images_unchanged"] = True
    return out

