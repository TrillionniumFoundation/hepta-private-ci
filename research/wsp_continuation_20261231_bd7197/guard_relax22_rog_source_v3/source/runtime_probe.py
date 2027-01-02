"""Observe exact local Python/stdlib/mapped-file identities without task imports.
This is a bounded observed runtime closure, not a full system image claim.
"""
import importlib
import os
from pathlib import Path
import struct
import sys
import threading

EXCLUDED_TASK_MODULES = {"__main__", "guard_relax22_control", "guard_relax22_runtime_probe",
                        "guard_relax22_owner", "guard_relax22_packager", "guard_relax22_entry"}
PRELOAD = ("argparse", "ast", "collections", "decimal", "encodings.cp437", "fractions",
           "gzip", "hashlib", "importlib.abc", "importlib.util", "io", "json", "math",
           "pathlib", "resource", "signal", "stat", "struct", "subprocess", "threading",
           "time", "traceback", "types", "zipfile", "zlib")

# CPython 3.12 registers these two class objects in sys.modules, not ModuleType
# instances. They are source-backed aliases, not arbitrary unfrozen modules.
TYPING_ALIAS_NAMES = ("typing.io", "typing.re")
TYPING_ALIAS_SOURCE = {
    "bytes": 117428,
    "sha256": "c45d935c17234b1d6ae42d2d5499d3e03b4e2548fae0c4fce15477e23502214d",
}

def _typing_source_aliases(C):
    owner = sys.modules.get("typing")
    C.need(type(owner) is type(sys), "TYPING_ALIAS_OWNER_MODULE")
    body = vars(owner)
    C.need(body.get("__name__") == "typing", "TYPING_ALIAS_OWNER_NAME")
    source = body.get("__file__")
    spec_origin = getattr(body.get("__spec__"), "origin", None)
    C.need(type(source) is str and type(spec_origin) is str,
           "TYPING_ALIAS_OWNER_FILE_ORIGIN")
    source = Path(source).resolve(strict=True)
    C.need(source.is_file() and Path(spec_origin).resolve(strict=True) == source,
           "TYPING_ALIAS_OWNER_ORIGIN_IDENTITY")
    descriptor = C.describe(source, maximum=1 << 20)
    C.need({key: descriptor[key] for key in ("bytes", "sha256")} == TYPING_ALIAS_SOURCE,
           "TYPING_ALIAS_PINNED_SOURCE")
    meta = body.get("_DeprecatedType")
    C.need(type(meta) is type, "TYPING_ALIAS_METACLASS_TYPE")
    C.need(type.__getattribute__(meta, "__module__") == "typing"
           and type.__getattribute__(meta, "__name__") == "_DeprecatedType"
           and type.__getattribute__(meta, "__qualname__") == "_DeprecatedType"
           and type.__getattribute__(meta, "__mro__") == (meta, type, object),
           "TYPING_ALIAS_METACLASS_IDENTITY")
    aliases = {}
    for short, exports in (("io", ("IO", "TextIO", "BinaryIO")),
                           ("re", ("Pattern", "Match"))):
        name = "typing." + short
        alias = body.get(short)
        C.need(type(alias) is meta and sys.modules.get(name) is alias,
               "TYPING_ALIAS_REGISTERED_OBJECT_IDENTITY")
        # Bypass only the pinned metaclass's warning-producing accessor.
        # __name__/__qualname__ are type descriptors, not entries in vars(alias).
        attrs = type.__getattribute__(alias, "__dict__")
        C.need(type.__getattribute__(alias, "__name__") == name
               and type.__getattribute__(alias, "__qualname__") == short
               and type.__getattribute__(alias, "__module__") == "typing"
               and type.__getattribute__(alias, "__mro__") == (alias, object)
               and "__file__" not in attrs and "__spec__" not in attrs,
               "TYPING_ALIAS_CLASS_IDENTITY")
        C.need(type(attrs.get("__all__")) is list
               and attrs["__all__"] == list(exports)
               and all(key in body and attrs.get(key) is body[key] for key in exports),
               "TYPING_ALIAS_EXPORTED_OBJECT_IDENTITIES")
        aliases[name] = {
            "kind": "PINNED_CPYTHON_TYPING_CLASS_ALIAS",
            "source_module": "typing", "source_path": str(source),
            "source_identity": dict(TYPING_ALIAS_SOURCE),
            "registered_name": name, "class_qualname": short,
            "metaclass": "typing._DeprecatedType",
            "registered_object_is_owner_attribute": True,
            "exports": list(exports),
        }
    return aliases

def preload():
    for name in PRELOAD:
        importlib.import_module(name)

def observations(C, package):
    preload()
    C.need(threading.active_count() == 1, "ONE_RUNTIME_THREAD")
    forbidden = sorted(name for name in sys.modules if name.split(".")[0] in
                       {"numpy", "scipy", "torch", "tensorflow", "jax"})
    files, origins, builtins, unknown = set(), {}, [], []
    typing_aliases = None
    for name, module in sorted(tuple(sys.modules.items())):
        if name in EXCLUDED_TASK_MODULES or name == "guard_relax22pkg" or name.startswith("guard_relax22pkg."):
            continue
        if name in TYPING_ALIAS_NAMES:
            if typing_aliases is None:
                typing_aliases = _typing_source_aliases(C)
            origins[name] = typing_aliases[name]
            files.add(typing_aliases[name]["source_path"])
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
            "excluded_guard_relax22pkg_sources_checked_by_source_freeze":True,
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
