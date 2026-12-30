"""Pinned file reads and source-only Python loading for the bounded proof job.

The loader compiles the bytes it hashes, without consuming existing pyc files.
This is input custody, not a proof of Python, the operating system or a sandbox.
"""
import hashlib
import importlib.abc
import importlib.util
import json
import os
from pathlib import Path
import stat
import sys


def require(condition, message):
    if not condition:
        raise ValueError(message)


def read_exact(entry):
    path = Path(entry["path"])
    require(path.is_absolute() and path.resolve(strict=True) == path,
            "input path must be absolute and contain no symlink")
    require(stat.S_ISREG(path.lstat().st_mode), "input is not a regular file")
    require(type(entry["bytes"]) is int and 0 < entry["bytes"] <= 128 * 1024 * 1024,
            "declared input size outside cap")
    require(path.stat().st_size == entry["bytes"], "input size differs")
    data = path.read_bytes()
    require(len(data) == entry["bytes"] and
            hashlib.sha256(data).hexdigest() == entry["sha256"], "input identity differs")
    return data


def verify_catalog(catalog):
    for entry in catalog.values():
        read_exact(entry)
    return {name: {"bytes": x["bytes"], "sha256": x["sha256"]}
            for name, x in catalog.items()}


def write_new(path, value):
    data = (json.dumps(value, sort_keys=True, indent=2, allow_nan=False) + "\n").encode()
    with Path(path).open("xb") as stream:
        stream.write(data)
        stream.flush()
        os.fsync(stream.fileno())


class PinnedLoader(importlib.abc.Loader):
    def __init__(self, entry, loaded):
        self.entry, self.loaded = entry, loaded
        self.path = entry["path"]

    def get_resource_reader(self, fullname):
        # Standard package resource interface: the already pinned package path.
        # FileReader returns that real directory; no extraction or download.
        if Path(self.path).name != "__init__.py":
            return None
        from importlib.resources.readers import FileReader
        return FileReader(self)

    def create_module(self, spec):
        return None

    def exec_module(self, module):
        data = read_exact(self.entry)
        self.loaded.append({"module": module.__name__, "bytes": len(data),
                            "sha256": hashlib.sha256(data).hexdigest()})
        exec(compile(data, self.entry["path"], "exec", dont_inherit=True), module.__dict__)


class PinnedFinder(importlib.abc.MetaPathFinder):
    def __init__(self, modules, loaded):
        self.modules, self.loaded = modules, loaded

    def find_spec(self, fullname, path=None, target=None):
        if fullname in self.modules:
            entry = self.modules[fullname]
            kwargs = {}
            if Path(entry["path"]).name == "__init__.py":
                kwargs["submodule_search_locations"] = [str(Path(entry["path"]).parent)]
            return importlib.util.spec_from_file_location(
                fullname, entry["path"], loader=PinnedLoader(entry, self.loaded), **kwargs)
        if fullname in {"hepta", "z3"} or fullname.startswith(("hepta.", "z3.")):
            raise ImportError("undeclared proof dependency: " + fullname)
        return None


def install_loader(modules, loaded):
    require(not any(k in sys.modules for k in modules), "proof dependency already imported")
    sys.meta_path.insert(0, PinnedFinder(modules, loaded))


def install_execution_audit(solver_library, audit):
    allowed = Path(solver_library).resolve(strict=True)

    def observe(name, args):
        if name in {"subprocess.Popen", "os.system", "os.posix_spawn", "os.spawn",
                    "os.exec", "socket.connect", "socket.bind", "mmap.__new__"}:
            audit["prohibited_attempts"].append(name)
            raise RuntimeError("proof task forbids this operation: " + name)
        if name == "ctypes.dlopen":
            raw = args[0]
            # ctypes imports Python's own process handle; no HIA subject is
            # available through that bootstrap handle in this fresh process.
            if raw is None:
                audit["python_process_handle_opens"] += 1
                return
            candidate = Path(os.fsdecode(raw)).resolve(strict=True)
            if candidate != allowed:
                audit["prohibited_attempts"].append("ctypes.dlopen:non_solver")
                raise RuntimeError("only the pinned solver library may be dlopened")
            audit["pinned_solver_library_opens"] += 1

    sys.addaudithook(observe)
