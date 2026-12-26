"""Actual selected-environment admission. This is not a full operating-system hash."""
import importlib
import json
import os
from pathlib import Path
import platform
import resource
import sys
from synthetic_files import digest


def module_record(module):
    spec = module.__spec__
    filename = getattr(module, "__file__", None)
    loader = spec.loader
    loader_name = type(loader).__module__ + "." + type(loader).__qualname__
    if isinstance(loader, type):
        loader_name = loader.__module__ + "." + loader.__qualname__
    row = {"name": module.__name__, "origin": spec.origin,
           "loader": loader_name, "has_location": spec.has_location,
           "file": filename}
    if filename is None:
        if (spec.origin != "built-in" or spec.has_location
                or loader_name != "_frozen_importlib.BuiltinImporter"
                or module.__name__ not in sys.builtin_module_names):
            raise ValueError("unbound non-file module")
        row["bound_to_executable"] = True
    else:
        path = Path(filename).resolve(strict=True)
        row.update({"resolved_file": str(path), "bytes": path.stat().st_size,
                    "sha256": digest(path)})
    return row


def environment(source):
    lock = json.loads((Path(source) / "ENVIRONMENT_LOCK.json").read_bytes())
    if (platform.python_version() != lock["version"] or
            platform.python_implementation() != lock["implementation"] or
            platform.system() != lock["system"] or
            platform.machine() != lock["machine"] or sys.byteorder != lock["byteorder"]):
        raise ValueError("frozen Python/platform identity")
    if Path(sys.executable).resolve() != Path(lock["python"]["path"]).resolve():
        raise ValueError("actual executable")
    files = {"python": lock["python"], **lock["dependency_files"]}
    observed = {}
    for name, expected in files.items():
        path = Path(expected["path"]).resolve(strict=True)
        row = {"path": str(path), "bytes": path.stat().st_size, "sha256": digest(path)}
        if row["bytes"] != expected["bytes"] or row["sha256"] != expected["sha256"]:
            raise ValueError("environment file differs: " + name)
        observed[name] = row
    import numpy as np
    if np.__version__ != lock["numpy_version"] or str(Path(np.__file__).resolve()) != lock["numpy_origin"]:
        raise ValueError("actual NumPy package")
    loader = type(np.__spec__.loader)
    if loader.__module__ + "." + loader.__qualname__ != lock["numpy_loader"]:
        raise ValueError("actual NumPy loader")
    import math
    import zlib
    maps = Path("/proc/self/maps").read_text()
    if len(maps) > 1 << 20:
        raise ValueError("bounded mapping record")
    native_paths = sorted({line.split()[-1] for line in maps.splitlines()
                           if line.split() and line.split()[-1].startswith("/")
                           and (".so" in line.split()[-1] or "python" in line.split()[-1])})
    return {"python_version": platform.python_version(), "executable": sys.executable,
            "files": observed, "numpy_version": np.__version__,
            "math": module_record(math), "zlib": module_record(zlib),
            "zlib_versions": [zlib.ZLIB_VERSION, zlib.ZLIB_RUNTIME_VERSION],
            "mapped_native_paths": native_paths,
            "scope": "all files explicitly listed in this lock; other mapping paths observed, not entire OS pre-pinned",
            "locked_file_count": len(observed), "declared_operator_host": lock.get("host"),
            "flags": {"isolated": sys.flags.isolated, "no_user_site": sys.flags.no_user_site,
                      "dont_write_bytecode": sys.dont_write_bytecode},
            "limits": {name: list(resource.getrlimit(code)) for name, code in (
                ("CPU", resource.RLIMIT_CPU), ("AS", resource.RLIMIT_AS),
                ("FSIZE", resource.RLIMIT_FSIZE), ("NOFILE", resource.RLIMIT_NOFILE))}}


def check_limits():
    expected = {"CPU": (50, 55), "AS": (768 << 20, 768 << 20),
                "FSIZE": (128 << 20, 128 << 20), "NOFILE": (256, 256)}
    actual = {name: resource.getrlimit(getattr(resource, "RLIMIT_" + name))
              for name in expected}
    if actual != expected or not sys.flags.isolated or not sys.dont_write_bytecode:
        raise ValueError("actual child resource/isolated flags")
    for key in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS",
                "NUMEXPR_NUM_THREADS", "VECLIB_MAXIMUM_THREADS", "BLIS_NUM_THREADS"):
        if os.environ.get(key) != "1":
            raise ValueError("single-thread environment")
    return {name: list(value) for name, value in actual.items()}
