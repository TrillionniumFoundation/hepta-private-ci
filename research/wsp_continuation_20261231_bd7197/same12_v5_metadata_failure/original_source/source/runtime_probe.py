"""Observe exact local Python/stdlib/mapped-file identities without task imports.
This is a bounded observed runtime closure, not a full system image claim.
"""
import importlib
import os
from pathlib import Path
import struct
import sys
import threading

EXCLUDED_TASK_MODULES = {"__main__", "same12_control", "same12_runtime_probe",
                        "same12_owner", "same12_packager", "same12_entry"}
PRELOAD = ("argparse", "ast", "collections", "decimal", "encodings.cp437", "fractions",
           "gzip", "hashlib", "importlib.abc", "importlib.util", "io", "json", "math",
           "pathlib", "resource", "signal", "stat", "struct", "subprocess", "threading",
           "time", "traceback", "types", "zipfile", "zlib")

def preload():
    for name in PRELOAD:
        importlib.import_module(name)

def observations(C, package):
    preload()
    C.need(threading.active_count() == 1, "ONE_RUNTIME_THREAD")
    forbidden = sorted(name for name in sys.modules if name.split(".")[0] in
                       {"numpy", "scipy", "torch", "tensorflow", "jax"})
    files, origins, builtins, unknown = set(), {}, [], []
    for name, module in sorted(tuple(sys.modules.items())):
        if name in EXCLUDED_TASK_MODULES or name == "same12pkg" or name.startswith("same12pkg."):
            continue
        spec = getattr(module, "__spec__", None)
        origin = getattr(spec, "origin", None)
        if origin in ("built-in", "frozen"):
            builtins.append(name)
            continue
        path = getattr(module, "__file__", None) or origin
        if type(path) is not str or not path:
            # Namespace packages have no loaded code; preserve this declared status.
            if spec is not None and getattr(spec, "submodule_search_locations", None) is not None:
                origins[name] = {"namespace_package": True}
                continue
            unknown.append({"module":name, "origin":str(origin)[:256]})
            continue
        resolved = Path(path).resolve(strict=True)
        C.need(resolved.is_file(), "RUNTIME_MODULE_FILE")
        files.add(str(resolved))
        origins[name] = str(resolved)
    # procfs reports size zero, so read it separately with an explicit byte ceiling.
    fd = os.open("/proc/self/maps", os.O_RDONLY|os.O_NOFOLLOW)
    try:
        chunks, size = [], 0
        while True:
            block = os.read(fd, 65536)
            if not block: break
            size += len(block); C.need(size <= 2<<20, "PROC_MAPS_CAP")
            chunks.append(block)
    finally:
        os.close(fd)
    mapped = set()
    for line in b"".join(chunks).decode("utf8", "strict").splitlines():
        parts = line.split(None, 5)
        if len(parts) < 6 or not parts[5].startswith("/"):
            continue
        C.need(not parts[5].endswith(" (deleted)"), "NO_DELETED_MAPPED_FILE")
        path = Path(parts[5]).resolve(strict=True)
        C.need(path.is_file(), "MAPPED_REGULAR_FILE")
        mapped.add(str(path)); files.add(str(path))
    executable = str(Path(sys.executable).resolve(strict=True))
    files.add(executable)
    C.need(len(files) <= 512, "OBSERVED_RUNTIME_FILE_COUNT")
    manifest, total = {}, 0
    for path in sorted(files):
        descriptor = C.describe(path, maximum=32<<20 if path == executable else 64<<20)
        total += descriptor["bytes"]
        C.need(total <= 256<<20, "OBSERVED_RUNTIME_TOTAL_BYTES")
        manifest[path] = {k: descriptor[k] for k in ("bytes", "sha256")}
    identity = {"python_executable":executable, "python_version":sys.version,
                "implementation":sys.implementation.name, "cache_tag":sys.implementation.cache_tag,
                "prefix":sys.prefix, "base_prefix":sys.base_prefix, "platform":sys.platform,
                "byteorder":sys.byteorder, "float_radix":sys.float_info.radix,
                "float_mant_dig":sys.float_info.mant_dig, "float_max_exp":sys.float_info.max_exp,
                "double_bytes":struct.calcsize("d"), "isolated":sys.flags.isolated,
                "dont_write_bytecode":sys.dont_write_bytecode, "single_python_thread":True,
                "module_origins":origins, "builtin_or_frozen_modules":builtins,
                "mapped_file_paths":sorted(mapped)}
    C.need(identity["implementation"] == "cpython" and identity["isolated"] == 1
           and identity["dont_write_bytecode"] and identity["byteorder"] == "little"
           and identity["float_radix"] == 2 and identity["float_mant_dig"] == 53
           and identity["float_max_exp"] == 1024 and identity["double_bytes"] == 8,
           "REQUIRED_ACTUAL_CPYTHON_BINARY64_RUNTIME")
    return {"stable_identity":identity, "observed_file_manifest":manifest,
            "runtime_files":len(manifest), "runtime_total_bytes":total,
            "unfrozen_file_origins":unknown, "unfrozen_dynamic_modules":forbidden,
            "excluded_task_modules":sorted(EXCLUDED_TASK_MODULES),
            "excluded_same12pkg_sources_checked_by_source_freeze":True,
            "full_runtime_image_identity_claimed":False}

def capture(C, expected, package, check_identity=False):
    current = observations(C, package)
    current["files_equal"] = current["observed_file_manifest"] == expected["observed_file_manifest"]
    current["identity_equal"] = current["stable_identity"] == expected["stable_identity"]
    if check_identity:
        C.need(current["files_equal"] and current["identity_equal"]
               and not current["unfrozen_file_origins"] and not current["unfrozen_dynamic_modules"],
               "ROOT_BOUND_RUNTIME_IDENTITY")
    return current
