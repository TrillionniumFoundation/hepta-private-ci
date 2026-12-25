"""Metadata only: freeze a standard-library tree; never import NDU science."""
import ctypes
import datetime
import decimal
import fractions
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

PYTHON = {"bytes": 7477160, "sha256": "52e0a13e60a981d8c4b6478be2ba5176f69da07948a056bf49cf6f077e30cb41"}
EXCLUDED = {"site-packages", "__pycache__"}
MAX_FILES, MAX_BYTES = 4096, 256 << 20
STDLIB_ROOT = Path("/usr/lib/python3.14")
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
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(65536), b""):
            digest.update(block)
            size += len(block)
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


def snapshot(cache):
    """Normal stdlib imports above are metadata preparation, not scientific calls."""
    cache = Path(cache).absolute()
    need(cache == cache.resolve() and cache.is_dir(), "canonical nonlink cache directory")
    need(sys.implementation.name == "cpython" and tuple(sys.version_info[:3]) == (3, 14, 4),
         "fixed CPython 3.14.4")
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
    need("sitecustomize" not in sys.modules and "usercustomize" not in sys.modules, "no site customization import")
    ordinary, links = standard_files(root)
    files = {str(p): identity(p) for p in ordinary}
    stdlib_names = sorted(files)
    for entry in links.values():
        need(files.get(entry["target"], entry["target_identity"]) == entry["target_identity"], "stable link target")
        files[entry["target"]] = entry["target_identity"]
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
        if origin is None or name == "__main__" or name == "critic_runtime_metadata":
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
        "version": "3.14.4", "executable": {"path": str(executable), **PYTHON},
        "invoked_executable": sys.executable, "files": dict(sorted(files.items())),
        "stdlib_root": str(root), "stdlib_inventory": stdlib_names,
        "stdlib_links": links,
        "excluded_directory_names": sorted(EXCLUDED), "sys_path": search,
        "absent_search_paths": sorted(absent), "module_files": module_files,
        "mapped_files": sorted(set(mapped)), "pycache_prefix": str(cache),
        "required_flags": ["-I", "-S", "-B", "-X", "pycache_prefix=" + str(cache)],
        "builtins": sorted(sys.builtin_module_names),
        "platform": {"sys_platform": sys.platform, "machine": os.uname().machine},
        "stdio": {"stdout_encoding": sys.stdout.encoding, "stderr_encoding": sys.stderr.encoding},
        "scope": "Ordinary stdlib files excluding site-packages/caches, exactly three recorded symlink chains and ordinary target bytes, optional import zip, and self-mapped files. Site customization remains unimported; OS services/arbitrary future libraries are not frozen.",
        "scientific_imports": 0, "cases_generated": 0, "model_calls": 0,
    }
