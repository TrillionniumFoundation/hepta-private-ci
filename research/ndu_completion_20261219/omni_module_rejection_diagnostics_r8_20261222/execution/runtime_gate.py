"""SOURCE ONLY: fixed R8 source/runtime gates; no fixture or model imports."""
import argparse
import ast
import contextlib
import ctypes
import csv
from email.parser import Parser
import errno
import hashlib
import importlib.metadata
import importlib.util
import io
import json
import os
from pathlib import Path
import platform
import re
import runpy
import signal
import stat
import struct
import subprocess
import sys
import sysconfig
import time
import traceback
from types import SimpleNamespace
import urllib.parse
import urllib.request
import zipfile
import zlib

PYTHON = {"bytes": 7477160, "sha256": "52e0a13e60a981d8c4b6478be2ba5176f69da07948a056bf49cf6f077e30cb41"}
INVOKED = "/home/qian-qi/.cache/hepta-ndu-joint-282018167c22/venv/bin/python"
OWNER = {"bytes": 7343, "sha256": "a242cbb4618a7db9f4fbad0cfe928137ec27b2637024e3e87c1710e8bd7bb372"}
EXCLUDED, MAX_FILES, MAX_BYTES = {"site-packages", "__pycache__"}, 4096, 256 << 20
STDLIB_ROOT, DEADLINE = Path("/usr/lib/python3.14"), float("inf")
NAMES = ("PROTOCOL_ZH.md", "source/loaded_closure.py", "source/worker.py",
         "source/official_wheels.py", "source/torch_overlay.py",
         "regression/check_module_diagnostics.py", "regression/PROTOCOL_ZH.md",
         "execution/runtime_gate.py", "execution/prepare_identity.py", "execution/run_child.py",
         "execution/collect_diagnostics.py", "execution/EXECUTION_PROTOCOL_ZH.md",
         "runtime/ownership.py")
ALLOWED_STDLIB_LINKS = {
    "_sysconfigdata__x86_64-linux-gnu.py": (
        "_sysconfigdata__linux_x86_64-linux-gnu.py",
        "/usr/lib/python3.14/_sysconfigdata__linux_x86_64-linux-gnu.py"),
    "sitecustomize.py": ("/etc/python3.14/sitecustomize.py", "/etc/python3.14/sitecustomize.py"),
    "config-3.14-x86_64-linux-gnu/libpython3.14.so": (
        "../../x86_64-linux-gnu/libpython3.14.so.1", "/usr/lib/x86_64-linux-gnu/libpython3.14.so.1.0"),
}
LIBPYTHON_INTERMEDIATE = Path("/usr/lib/x86_64-linux-gnu/libpython3.14.so.1")


def need(ok, message):
    if not ok:
        raise ValueError(message)


def identity(path):
    path = Path(path)
    need(path.is_file() and not path.is_symlink(), "ordinary identity file: " + str(path))
    digest, size = hashlib.sha256(), 0
    need(time.monotonic() < DEADLINE, "runtime identity deadline")
    before = path.stat()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(65536), b""):
            need(time.monotonic() < DEADLINE, "runtime identity deadline")
            digest.update(block)
            size += len(block)
    after = path.stat()
    need((before.st_dev, before.st_ino, before.st_size, before.st_mtime_ns, before.st_ctime_ns) ==
         (after.st_dev, after.st_ino, after.st_size, after.st_mtime_ns, after.st_ctime_ns)
         and size == after.st_size, "stable runtime read")
    return {"bytes": size, "sha256": digest.hexdigest()}


def bound_link(path, root):
    """Read only an explicit entry/chain and its ordinary final file; never import it."""
    name = str(path.relative_to(root))
    need(name in ALLOWED_STDLIB_LINKS, "unlisted standard-library link: " + str(path))
    first_text, final_name = ALLOWED_STDLIB_LINKS[name]
    final, current, chain, seen = Path(final_name), path, [], set()
    allowed = {path}
    if name == "config-3.14-x86_64-linux-gnu/libpython3.14.so":
        allowed.add(LIBPYTHON_INTERMEDIATE)
    while current.is_symlink():
        need(current in allowed and current not in seen and len(chain) < 8, "unlisted/cyclic link chain")
        need(current.parent.resolve(strict=True) == current.parent, "ordinary link parent")
        seen.add(current)
        text = os.readlink(current)
        need(chain or text == first_text, "exact first readlink text")
        chain.append({"path": str(current), "link_text": text})
        target = Path(text) if Path(text).is_absolute() else current.parent / text
        current = Path(os.path.normpath(target))
        need(current == final or current in allowed, "declared link-chain target")
    need(chain and current == final and path.resolve(strict=True) == final, "declared final target")
    need(final.parent.resolve(strict=True) == final.parent
         and stat.S_ISREG(final.lstat().st_mode), "ordinary final file; no directory links")
    return {"chain": chain, "target": str(final), "target_identity": identity(final)}

def standard_files(root):
    """Ordinary files plus exactly the three observed, explicitly bound link entries."""
    need(root == STDLIB_ROOT, "fixed observed standard-library root")
    pending, result, total, links = [Path(root)], [], 0, {}
    while pending:
        need(time.monotonic() < DEADLINE, "runtime inventory deadline")
        directory = pending.pop()
        for path in sorted(directory.iterdir()):
            if path.name in EXCLUDED:
                continue
            if path.is_symlink():
                links[str(path)] = bound_link(path, root)
                continue
            mode = path.stat().st_mode
            if stat.S_ISDIR(mode):
                pending.append(path)
            else:
                need(stat.S_ISREG(mode), "regular standard-library entry")
                result.append(path)
                total += path.stat().st_size
                need(len(result) <= MAX_FILES and total <= MAX_BYTES, "bounded standard-library tree")
    need(set(links) == {str(root / n) for n in ALLOWED_STDLIB_LINKS}, "exact three stdlib link entries")
    return sorted(result), links

def write(path, value):
    raw = (json.dumps(value, sort_keys=True, allow_nan=False, separators=(",", ":")) + "\n").encode()
    with path.open("xb") as stream:
        stream.write(raw); stream.flush(); os.fsync(stream.fileno())


def stage_identity(stage, expected, frozen):
    need(stage.is_dir() and stage == stage.resolve(), "canonical ordinary stage")
    need(set(expected) == set(NAMES), "thirteen source members")
    allowed = set(NAMES) | ({"SOURCE_FREEZE.json"} if frozen else set())
    directories = {str(parent) for name in allowed for parent in Path(name).parents if str(parent) != "."}
    found = set()
    for path in stage.rglob("*"):
        rel = str(path.relative_to(stage))
        need(not path.is_symlink(), "stage has no links")
        if path.is_dir():
            need(rel in directories, "stage has no extra directories")
        else:
            need(path.is_file() and path.stat().st_nlink == 1, "ordinary single-link staged file")
            found.add(rel)
    need(found == allowed, "complete closed staged tree")
    observed = {name: identity(stage / name) for name in NAMES}
    need(observed == expected and observed["runtime/ownership.py"] == OWNER, "all source/Owner bytes")
    return observed


def state_gate(cache):
    need(sys.implementation.name == "cpython" and sys.version_info[:3] == (3, 14, 4), "fixed Python")
    need(sys.executable == INVOKED and identity(Path(sys.executable).resolve()) == PYTHON, "actual Python bytes")
    need(sys.flags.isolated and sys.flags.no_site and sys.flags.dont_write_bytecode and not sys.flags.optimize,
         "I S B and assertions")
    need(cache.is_dir() and cache == cache.resolve() and not any(cache.iterdir()), "empty canonical cache")
    need(sys.pycache_prefix == str(cache), "actual fresh pycache prefix")
    need(not any(os.environ.get(k) for k in ("LD_PRELOAD", "LD_LIBRARY_PATH", "LD_AUDIT")), "clean loader controls")
    need(not any(n in sys.modules for n in ("site", "sitecustomize", "usercustomize", "torch", "numpy")),
         "no site customization or scientific imports")
    need(sys.platform == "linux" and platform.machine().lower() in {"x86_64", "amd64"}, "fixed platform")
    need(Path(sysconfig.get_path("stdlib")).resolve() == STDLIB_ROOT, "actual stdlib root")


def observations(files, allowed_sources):
    modules, mapped = {}, set()
    for name, module in sorted(sys.modules.items()):
        origin = getattr(module, "__file__", None)
        if origin is None:
            continue
        path = str(Path(origin).resolve())
        need(path in files or path in allowed_sources, "bound loaded module:" + name)
        modules[name] = path
    for line in Path("/proc/self/maps").read_text().splitlines():
        fields = line.split(maxsplit=5)
        if len(fields) == 6 and fields[5].startswith("/"):
            need(not fields[5].endswith(" (deleted)"), "no deleted mapped runtime")
            path = str(Path(fields[5]).resolve())
            need(path == str(Path(sys.executable).resolve()) or path in files, "bound mapped runtime")
            mapped.add(path)
    return {"module_files": modules, "mapped_files": sorted(mapped)}


def capture_runtime(cache, allowed_sources):
    state_gate(cache)
    ordinary, links = standard_files(STDLIB_ROOT)
    files = {str(path): identity(path) for path in ordinary}
    for entry in links.values():
        need(files.get(entry["target"], entry["target_identity"]) == entry["target_identity"], "stable link target")
        files[entry["target"]] = entry["target_identity"]
    search, absent = [], []
    for entry in sys.path:
        need(entry and Path(entry).is_absolute(), "absolute isolated import path")
        path = Path(entry).resolve()
        search.append(str(path))
        if path.is_dir():
            need(path.is_relative_to(STDLIB_ROOT), "only stdlib lookup directories")
        elif path.is_file():
            need(path.suffix == ".zip", "optional stdlib zip only")
            files[str(path)] = identity(path)
        else:
            absent.append(str(path))
    config = Path(INVOKED).parent.parent / "pyvenv.cfg"
    files[str(config)] = identity(config)
    for line in Path("/proc/self/maps").read_text().splitlines():
        fields = line.split(maxsplit=5)
        if len(fields) == 6 and fields[5].startswith("/"):
            need(not fields[5].endswith(" (deleted)"), "no deleted mapped runtime")
            path = Path(fields[5]).resolve()
            if path != Path(sys.executable).resolve():
                files[str(path)] = identity(path)
    observations(files, allowed_sources)
    state_gate(cache)
    return {"schema": "hepta.omni.r8.runtime.v1", "python": PYTHON, "invoked_executable": INVOKED,
            "stdlib_inventory": [str(path) for path in ordinary], "stdlib_links": links,
            "files": dict(sorted(files.items())), "sys_path": search, "absent_search_paths": sorted(absent),
            "excluded_directory_names": sorted(EXCLUDED), "version": sys.version,
            "builtins": sorted(sys.builtin_module_names), "platform": [sys.platform, platform.machine()],
            "scope": "Actual stdlib/link-target and mapped runtime bytes; no package, GPU, or OS-service qualification."}


def verify_runtime(runtime, cache, allowed_sources):
    state_gate(cache)
    need(runtime["schema"] == "hepta.omni.r8.runtime.v1" and runtime["python"] == PYTHON and
         runtime["invoked_executable"] == INVOKED and runtime["version"] == sys.version and
         runtime["builtins"] == sorted(sys.builtin_module_names) and
         runtime["platform"] == [sys.platform, platform.machine()], "fixed runtime declaration")
    ordinary, links = standard_files(STDLIB_ROOT)
    need([str(path) for path in ordinary] == runtime["stdlib_inventory"] and
         links == runtime["stdlib_links"], "unchanged complete stdlib tree and explicit chains")
    need([str(Path(p).resolve()) for p in sys.path] == runtime["sys_path"] and
         all(not Path(p).exists() for p in runtime["absent_search_paths"]), "unchanged lookup paths")
    actual = {name: identity(name) for name in runtime["files"]}
    need(actual == runtime["files"], "every frozen runtime file unchanged")
    loaded = observations(actual, allowed_sources)
    state_gate(cache)
    return {"files_verified": len(actual), "files": actual, "loaded": loaded}
