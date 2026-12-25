"""Metadata-only stdlib/RNG byte pins; this does not establish all loaded package provenance."""
import hashlib
import os
from pathlib import Path
import stat
import sys

STDLIB = Path("/usr/lib/python3.14")
SITE = Path("/home/qian-qi/hepta-ndu-coupled-282018167c22/runtime_v2/venv/lib/python3.14/site-packages")
RANDOM_EXTENSIONS = ("bit_generator", "_bounded_integers", "_common", "_generator", "_mt19937",
                     "_pcg64", "_philox", "_sfc64", "mtrand")


def need(ok, name):
    if not ok:
        raise ValueError(name)


def bound_file(path):
    path = Path(path)
    need(path.is_absolute(), "absolute_runtime_file")
    cursor, links = path, []
    for _ in range(8):
        need(cursor.parent.resolve(strict=True) == cursor.parent, "no_implicit_runtime_parent_link")
        if not cursor.is_symlink():
            break
        target = os.readlink(cursor)
        links.append(dict(path=str(cursor), target=target))
        cursor = Path(os.path.abspath(cursor.parent / target)) if not Path(target).is_absolute() else Path(target)
    need(not cursor.is_symlink(), "bounded_runtime_link_chain")
    resolved = path.resolve(strict=True)
    before = resolved.stat()
    need(stat.S_ISREG(before.st_mode), "ordinary_runtime_target")
    digest = hashlib.sha256()
    with resolved.open("rb") as stream:
        for block in iter(lambda: stream.read(1048576), b""):
            digest.update(block)
    after = resolved.stat()
    need(all(getattr(before, k) == getattr(after, k) for k in
             ("st_dev", "st_ino", "st_mode", "st_nlink", "st_size", "st_mtime_ns", "st_ctime_ns")), "stable_runtime_target")
    need(all(os.readlink(row["path"]) == row["target"] for row in links)
         and path.resolve(strict=True) == resolved, "stable_runtime_links")
    return dict(path=str(path), resolved=str(resolved), links=links, nlink=after.st_nlink,
                bytes=after.st_size, sha256=digest.hexdigest())


def collect_files():
    need(STDLIB.resolve(strict=True) == STDLIB and SITE.resolve(strict=True) == SITE, "fixed_runtime_roots")
    need((SITE / "numpy/random").resolve(strict=True) == SITE / "numpy/random", "fixed_rng_directory")
    paths = []
    for path in STDLIB.rglob("*"):
        need(not (path.is_symlink() and path.is_dir()), "no_implicit_stdlib_directory_link")
        if path.is_file() and (path.suffix == ".py" or path.suffix == ".so"):
            paths.append(path)
    paths += [SITE / "numpy/random" / (name + ".cpython-314-x86_64-linux-gnu.so") for name in RANDOM_EXTENSIONS]
    paths += [SITE / "numpy/random" / name for name in ("__init__.py", "_pickle.py")]
    zipfile = Path("/usr/lib/python314.zip")
    need(not zipfile.exists() and not zipfile.is_symlink(), "no_unpinned_stdlib_zip")
    need(len(paths) == len(set(paths)) and 50 < len(paths) < 5000, "bounded_runtime_file_inventory")
    return {str(path): bound_file(path) for path in sorted(paths)}


def check(extra, root, science_loaded):
    need(extra["schema"] == "hepta.selected-qplus-path.runtime-extra.v1" and extra["files"] == collect_files(),
         "exact_stdlib_and_rng_metadata")
    expected = list(extra["startup_sys_path"])
    if science_loaded:
        expected = [str(root / "source"), str(root / "source/references"), *expected, str(SITE)]
    need(sys.path == expected and "sitecustomize" not in sys.modules and "usercustomize" not in sys.modules,
         "explicit_no_site_import_path")
    return dict(files=extra["files"], startup_sys_path=extra["startup_sys_path"],
                scope="stdlib .py/.so and eleven NumPy RNG files; no claim of all Torch/package dependencies")
