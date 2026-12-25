"""Metadata only: freeze a standard-library tree; never import NDU science."""
import ctypes
import datetime
import decimal
import fractions
import gzip
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import platform
import signal
import stat
import subprocess
import sys
import sysconfig
import time
import traceback

PYTHON = {"bytes": 13363368, "sha256": "ffa91f4fb142089dcfe1b2b874ce8641ef1a6f55c2505b8a81ca687ed7b8e796"}
EXCLUDED = {"site-packages", "__pycache__"}
MAX_FILES, MAX_BYTES = 4096, 256 << 20


def need(ok, message):
    if not ok:
        raise ValueError(message)


def identity(path):
    path = Path(path)
    need(path.is_file() and not path.is_symlink(), "ordinary identity file: " + str(path))
    digest, size = hashlib.sha256(), 0
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(65536), b""):
            digest.update(block)
            size += len(block)
    return {"bytes": size, "sha256": digest.hexdigest()}


def standard_files(root):
    """All ordinary files, including extension/data files; no symlink traversal."""
    pending, result, total = [Path(root)], [], 0
    while pending:
        directory = pending.pop()
        for path in sorted(directory.iterdir()):
            if path.name in EXCLUDED:
                continue
            need(not path.is_symlink(), "nonlink standard-library entry")
            mode = path.stat().st_mode
            if stat.S_ISDIR(mode):
                pending.append(path)
            else:
                need(stat.S_ISREG(mode), "regular standard-library entry")
                result.append(path)
                total += path.stat().st_size
                need(len(result) <= MAX_FILES and total <= MAX_BYTES, "bounded standard-library tree")
    return sorted(result)


def snapshot(cache):
    """Normal stdlib imports above are metadata preparation, not scientific calls."""
    cache = Path(cache).absolute()
    need(cache == cache.resolve() and cache.is_dir(), "canonical nonlink cache directory")
    need(sys.implementation.name == "cpython" and tuple(sys.version_info[:3]) == (3, 12, 16),
         "fixed CPython 3.12.16")
    need(sys.flags.isolated == 1 and sys.flags.no_site == 1
         and sys.dont_write_bytecode and not sys.flags.optimize, "I/S/B and assertions")
    need(sys.pycache_prefix is not None and Path(sys.pycache_prefix).resolve() == cache,
         "declared fresh bytecode-cache prefix")
    need(not any(cache.iterdir()), "empty owned cache")
    bad = sorted(k for k in ("LD_PRELOAD", "LD_LIBRARY_PATH", "LD_AUDIT") if os.environ.get(k))
    need(not bad, "unbound loader environment keys: " + repr(bad))
    executable = Path(sys.executable).resolve()
    need(identity(executable) == PYTHON, "actual fixed executable bytes")
    root = Path(sysconfig.get_path("stdlib")).resolve()
    files = {str(p): identity(p) for p in standard_files(root)}
    stdlib_names = sorted(files)
    absent, search = [], []
    for entry in sys.path:
        need(entry and Path(entry).is_absolute(), "absolute isolated module path")
        path = Path(entry).resolve()
        search.append(str(path))
        if path.is_dir():
            need(path.is_relative_to(root), "no non-stdlib import directory")
        elif path.is_file():
            need(path.suffix == ".zip", "only a declared optional stdlib zip")
            files[str(path)] = identity(path)
        else:
            absent.append(str(path))
    module_files = {}
    for name, module in sorted(sys.modules.items()):
        origin = getattr(module, "__file__", None)
        if origin is None or name == "__main__" or name == "stratified_runtime_metadata":
            continue
        path = Path(origin).resolve()
        need(path.is_relative_to(root), "no imported nonstdlib dependency: " + name)
        need(str(path) in files, "actual imported file in frozen tree: " + name)
        module_files[name] = str(path)
    mapped = []
    for line in Path("/proc/self/maps").read_text().splitlines():
        fields = line.split(maxsplit=5)
        if len(fields) != 6 or not fields[5].startswith("/"):
            continue
        name = fields[5]
        need(not name.endswith(" (deleted)"), "no deleted mapped runtime file")
        path = Path(name).resolve()
        need(path.is_file(), "ordinary mapped runtime file")
        if path != executable:
            files[str(path)] = identity(path)
            mapped.append(str(path))
    need(not any(cache.iterdir()), "metadata imports wrote no bytecode")
    return {
        "version": "3.12.16", "executable": {"path": str(executable), **PYTHON},
        "invoked_executable": sys.executable, "files": dict(sorted(files.items())),
        "stdlib_root": str(root), "stdlib_inventory": stdlib_names,
        "excluded_directory_names": sorted(EXCLUDED), "sys_path": search,
        "absent_search_paths": sorted(absent), "module_files": module_files,
        "mapped_files": sorted(set(mapped)), "pycache_prefix": str(cache),
        "required_flags": ["-I", "-S", "-B", "-X", "pycache_prefix=" + str(cache)],
        "builtins": sorted(sys.builtin_module_names),
        "platform": {"sys_platform": sys.platform, "machine": os.uname().machine},
        "stdio": {"stdout_encoding": sys.stdout.encoding, "stderr_encoding": sys.stderr.encoding},
        "scope": "All ordinary files in resolved stdlib excluding site-packages/caches, optional import zip, and self-mapped files after metadata-only stdlib imports. OS services and arbitrary future dynamic libraries are not frozen.",
        "scientific_imports": 0, "cases_generated": 0, "model_calls": 0,
    }
