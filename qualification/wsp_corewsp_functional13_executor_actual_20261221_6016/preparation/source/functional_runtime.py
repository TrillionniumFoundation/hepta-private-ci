"""Runtime gates for the single synthetic qualification, not a new experiment.
Only stdlib imports at module load. All selected image pins come from the
separately completed executor metadata producer; no old Colab equivalence.
"""
from __future__ import annotations
import ctypes
import errno
import hashlib
import importlib.metadata
import os
from pathlib import Path
import resource
import stat
import struct
import sys

ENV = {"OPENBLAS_NUM_THREADS": "1", "OMP_NUM_THREADS": "1",
       "MKL_NUM_THREADS": "1", "NUMEXPR_NUM_THREADS": "1",
       "VECLIB_MAXIMUM_THREADS": "1", "BLIS_NUM_THREADS": "1",
       "PYTHONDONTWRITEBYTECODE": "1"}

def need(ok, message):
    if not bool(ok):
        raise ValueError(message)

def whole_image(path, maximum=33554432):
    p = Path(path).resolve(strict=True)
    fd = os.open(p, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    with os.fdopen(fd, "rb") as f:
        before = os.fstat(f.fileno())
        need(stat.S_ISREG(before.st_mode) and before.st_size <= maximum, "bounded runtime image")
        h, size = hashlib.sha256(), 0
        while True:
            block = f.read(1048576)
            if not block:
                break
            h.update(block); size += len(block)
        after = os.fstat(f.fileno())
    fields = ("st_dev", "st_ino", "st_size", "st_mtime_ns", "st_ctime_ns")
    need(size == before.st_size and all(getattr(before, k) == getattr(after, k)
                                       for k in fields), "stable complete runtime bytes")
    return {"path": str(p), "bytes": size, "sha256": h.hexdigest()}

def equal_image(actual, expected):
    return all(actual[k] == expected[k] for k in ("path", "bytes", "sha256"))

def expected_images(metadata):
    rows = [metadata["python"]]
    rows += list(metadata["base_selected_images"].values())
    rows += list(metadata["runtime_images"].values())
    rows += metadata["random_files"]
    out = {}
    for row in rows:
        p = str(Path(row["path"]).resolve(strict=True))
        normalized = {"path": p, "bytes": row["bytes"], "sha256": row["sha256"]}
        if p in out:
            need(out[p] == normalized, "one runtime identity per absolute path")
        out[p] = normalized
    need(len(out) <= 64 and sum(r["bytes"] for r in out.values()) <= 268435456,
         "complete bounded selected dependency set")
    return out

def verify_images(images, checkpoint):
    observed = {}
    for path, expected in sorted(images.items()):
        checkpoint()
        actual = whole_image(path)
        need(equal_image(actual, expected), "selected dependency image " + path)
        observed[path] = actual
    return observed

def deny_hook(work, private, denied):
    work, private = Path(work).resolve(), Path(private).resolve()
    read_roots = (work, private, Path("/usr"), Path("/lib"),
                  Path("/etc"), Path(sys.prefix).resolve(), Path("/proc/self").resolve(), Path("/sys/devices/system/cpu"))
    def permitted(path, writing):
        if isinstance(path, int):
            return True
        if not isinstance(path, (str, bytes, os.PathLike)):
            return False
        p = Path(os.fsdecode(path)).resolve()
        roots = (work,) if writing else read_roots
        return any(p == root or p.is_relative_to(root) for root in roots)
    def reject(event):
        denied["count"] += 1
        if len(denied["events"]) < 16:
            denied["events"].append(str(event)[:200])
        raise PermissionError("qualification operation denied: " + str(event))
    def hook(event, args):
        if (event.startswith("subprocess.") or event.startswith("socket.")
                or event in ("os.system", "os.fork", "os.forkpty", "os.posix_spawn",
                             "os.posix_spawnp", "pty.spawn")
                or event.startswith("os.exec") or event.startswith("os.spawn")):
            reject(event)
        if event == "open":
            path, mode, flags = args
            writing = (isinstance(mode, str) and any(c in mode for c in "wax+"))
            writing = writing or (isinstance(flags, int) and bool(
                flags & (os.O_WRONLY | os.O_RDWR | os.O_APPEND | os.O_CREAT | os.O_TRUNC)))
            if not permitted(path, writing):
                reject(event)
        if event in ("os.remove", "os.rmdir", "os.mkdir", "os.unlink", "os.chmod",
                     "os.rename", "os.replace"):
            paths = args[:2] if event in ("os.rename", "os.replace") else args[:1]
            if any(not permitted(path, True) for path in paths):
                reject(event)
    sys.addaudithook(hook)
    return {"audit_hook_installed": True, "read_roots": [str(p) for p in read_roots],
            "write_root": str(work)}

def install_process_filter(path):
    lib = ctypes.CDLL(path, use_errno=True)
    lib.seccomp_init.argtypes = [ctypes.c_uint32]
    lib.seccomp_init.restype = ctypes.c_void_p
    lib.seccomp_syscall_resolve_name.argtypes = [ctypes.c_char_p]
    lib.seccomp_syscall_resolve_name.restype = ctypes.c_int
    lib.seccomp_rule_add.argtypes = [ctypes.c_void_p, ctypes.c_uint32, ctypes.c_int, ctypes.c_uint]
    lib.seccomp_rule_add.restype = ctypes.c_int
    lib.seccomp_load.argtypes = [ctypes.c_void_p]; lib.seccomp_load.restype = ctypes.c_int
    lib.seccomp_release.argtypes = [ctypes.c_void_p]; lib.seccomp_release.restype = None
    names = ("execve", "execveat", "fork", "vfork", "clone", "clone3",
             "socket", "connect", "bind", "listen", "accept", "accept4",
             "sendto", "sendmsg", "recvfrom", "recvmsg")
    ctx = lib.seccomp_init(0x7fff0000)
    need(bool(ctx), "seccomp context")
    try:
        for name in names:
            number = lib.seccomp_syscall_resolve_name(name.encode())
            need(number >= 0, "known denied syscall " + name)
            need(lib.seccomp_rule_add(ctx, 0x00050000 | errno.EPERM, number, 0) == 0,
                 "seccomp rule " + name)
        need(lib.seccomp_load(ctx) == 0, "seccomp load")
    finally:
        lib.seccomp_release(ctx)
    return {"loaded": True, "denied_syscalls": list(names),
            "default_action": "ALLOW", "denied_action": "ERRNO_EPERM"}

def before_import(metadata, work, private, checkpoint, denied):
    need(metadata.get("metadata_completed") is True and not metadata.get("errors")
         and metadata.get("numpy_version") == "2.3.5", "completed frozen metadata observation")
    need(not metadata.get("scientific_modules_after"), "producer imported no scientific package")
    need(not any(n.split(".")[0] in ("numpy", "pandas", "scipy", "pyarrow", "corewsp")
                 for n in sys.modules), "fresh target import boundary")
    limits = {resource.RLIMIT_CPU: (5, 6),
              resource.RLIMIT_AS: (536870912, 536870912),
              resource.RLIMIT_FSIZE: (4194304, 4194304),
              resource.RLIMIT_NOFILE: (64, 64), resource.RLIMIT_CORE: (0, 0)}
    need(all(resource.getrlimit(k) == value for k, value in limits.items()),
         "new executor process resource profile")
    need(sys.byteorder == "little" and struct.calcsize("P") == 8
         and os.uname().sysname == "Linux" and os.uname().machine == "x86_64",
         "planned machine class")
    need(len(os.sched_getaffinity(0)) == 1
         and os.getpriority(os.PRIO_PROCESS, 0) == 15, "one CPU affinity and nice15")
    need(sys.version == metadata["python"]["version"], "exact observed Python version")
    d = importlib.metadata.distribution("numpy")
    need(d.version == metadata["numpy_version"], "same installed NumPy")
    for name, pin in metadata["metadata_records"].items():
        text = d.read_text(name)
        need(text is not None, "same installed record")
        raw = text.encode()
        need(len(raw) == pin["bytes"] and hashlib.sha256(raw).hexdigest() == pin["sha256"],
             "same complete NumPy distribution text")
    for name, value in ENV.items():
        os.environ[name] = value
    sys.dont_write_bytecode = True
    images = expected_images(metadata)
    observed = verify_images(images, checkpoint)
    exe = whole_image(sys.executable)
    need(equal_image(exe, metadata["python"]), "same complete interpreter")
    libm = ctypes.CDLL(metadata["runtime_images"]["libm"]["path"])
    libm.fegetround.argtypes = []; libm.fegetround.restype = ctypes.c_int
    need(libm.fegetround() == 0, "observed FE_TONEAREST")
    audit = deny_hook(work, private, denied)
    seccomp = install_process_filter(metadata["runtime_images"]["libseccomp"]["path"])
    return {"images": images, "libm": libm, "libc_pin": metadata["runtime_images"]["libc"],
            "base": {"observed_images": observed, "python_version": sys.version,
                     "uname": list(os.uname()), "environment": dict(ENV),
                     "affinity": sorted(os.sched_getaffinity(0)), "nice": 15,
                     "actual_rlimits": {str(k): list(resource.getrlimit(k)) for k in limits},
                     "fegetround": 0, "fenv_not_modified": True,
                     "no_full_MXCSR_or_universal_BLAS_proof_claim": True,
                     "audit": audit, "seccomp": seccomp,
                     "library_global_RNG_construction_not_inferred_from_import": True},
            "threadpoolctl_installed_source_unchanged": True}

def loaded_profile(context, np, threadpoolctl, stage, checkpoint):
    need(np.__version__ == "2.3.5", "loaded NumPy version")
    need(threadpoolctl.__version__ == "3.6.0", "actual pinned threadpoolctl version")
    cache = threadpoolctl.ThreadpoolController._system_libraries
    if stage == "before":
        need("libc" not in cache and "libc_cache_handle" not in context,
             "fresh bounded threadpoolctl libc cache")
        # Explicit new-process integration, not a modification of the installed
        # library or an unguarded find_library/subprocess warm-up.
        path = context["libc_pin"]["path"]
        handle = ctypes.CDLL(path, mode=os.RTLD_NOLOAD)
        need(hasattr(handle, "dl_iterate_phdr"), "pinned loaded libc iterator")
        cache["libc"] = handle
        context["libc_cache_handle"] = handle
    need(cache.get("libc") is context.get("libc_cache_handle"),
         "same pinned libc cache integration")
    pools = threadpoolctl.threadpool_info()
    need(bool(pools) and all(row.get("num_threads") == 1 for row in pools),
         "actual loaded BLAS pools are single threaded")
    numpy_pool_paths = [p for p in context["images"] if "/numpy.libs/" in p]
    need(len(numpy_pool_paths) == 1
         and numpy_pool_paths[0] in [str(Path(r["filepath"]).resolve()) for r in pools],
         "actual NumPy BLAS image present")
    module_images = {}
    for name in ("numpy", "numpy._core._multiarray_umath", "threadpoolctl"):
        module = sys.modules.get(name)
        need(module is not None and getattr(module, "__file__", None), "loaded module " + name)
        path = str(Path(module.__file__).resolve())
        need(path in context["images"], "loaded module was pre-bound " + name)
        module_images[name] = context["images"][path]
    for name, module in list(sys.modules.items()):
        if name == "numpy.random" or name.startswith("numpy.random."):
            path = getattr(module, "__file__", None)
            if path is not None:
                resolved = str(Path(path).resolve())
                need(resolved in context["images"], "random module file pre-bound")
                module_images[name] = context["images"][resolved]
    need(not any(name.split(".")[0] in ("pandas", "scipy", "pyarrow", "corewsp")
                 for name in sys.modules), "no real-task framework import")
    need(context["libm"].fegetround() == 0, "RNE unchanged")
    checkpoint()
    return {"stage": stage, "base": context["base"], "loaded_module_images": module_images,
            "threadpools": pools, "NumPy_geterr": np.geterr(),
            "threadpoolctl_installed_source_unchanged": True,
            "threadpool_info_calls_in_this_profile": 1,
            "libc_cache_integration": {"seeded_once": True, "image": context["libc_pin"],
                "RTLD_NOLOAD": True, "find_library_calls": 0, "installed_source_changed": False},
            "not_complete_dynamic_library_closure": True}

def after(context, np, threadpoolctl, checkpoint, denied):
    result = loaded_profile(context, np, threadpoolctl, "after", checkpoint)
    result["observed_images_after"] = verify_images(context["images"], checkpoint)
    need(denied["count"] == 0, "no denied operation")
    return result
