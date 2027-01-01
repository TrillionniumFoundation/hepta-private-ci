"""Frozen source identities, ordinary module origins, and one-process limits."""

import hashlib
import os
from pathlib import Path
import resource
import stat
import sys

from .support import Failure, decoded

SOURCE_FILE_CAP = 2 * 1024 * 1024
SOURCE_COUNT_CAP = 96


def read_source(path, phase):
    phase.check()
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW)
    failed, chunks, size = Failure(), [], 0
    def read_all():
        nonlocal size
        info = os.fstat(fd)
        if not stat.S_ISREG(info.st_mode) or info.st_size > SOURCE_FILE_CAP:
            raise ValueError("SOURCE_FILE_CAP")
        while True:
            phase.check()
            chunk = os.read(fd, min(65536, SOURCE_FILE_CAP + 1 - size))
            if not chunk:
                break
            size += len(chunk)
            if size > SOURCE_FILE_CAP:
                raise ValueError("SOURCE_FILE_CAP")
            chunks.append(chunk)
    failed.attempt("source_read", read_all)
    failed.attempt("source_close", lambda: os.close(fd))
    failed.raise_first()
    return b"".join(chunks)


def identity(root, expected_freeze, phase):
    root = Path(root).resolve(strict=True)
    raw = read_source(root / "SOURCE_FREEZE_V1.json", phase)
    if hashlib.sha256(raw).hexdigest() != expected_freeze:
        raise ValueError("SOURCE_FREEZE")
    freeze = decoded(raw)
    if type(freeze["files"]) is not list or not 1 <= len(freeze["files"]) <= SOURCE_COUNT_CAP:
        raise ValueError("SOURCE_COUNT")
    out, seen = [], set()
    for item in freeze["files"]:
        name = item["path"]
        if (type(name) is not str or not name.isascii() or len(name) > 240
                or name.startswith("/") or any(p in ("", ".", "..") for p in name.split("/"))
                or name in seen):
            raise ValueError("SOURCE_PATH")
        seen.add(name)
        path = root / name
        if any(p.is_symlink() for p in (path, *path.parents)):
            raise ValueError("SOURCE_SYMLINK")
        if not path.resolve(strict=True).is_relative_to(root):
            raise ValueError("SOURCE_ESCAPE")
        data = read_source(path, phase)
        row = {"path": name, "bytes": len(data), "sha256": hashlib.sha256(data).hexdigest()}
        if row["bytes"] != item["bytes"] or row["sha256"] != item["sha256"]:
            raise ValueError("SOURCE_CHANGED")
        out.append(row)
    return {"source_root": str(root), "freeze_sha256": expected_freeze, "files": out}


def origins(root, source):
    root = Path(root).resolve(strict=True)
    expected = {}
    for row in source["files"]:
        name = row["path"]
        if name.startswith("core_source/science_repo/"):
            tail = name[len("core_source/science_repo/"):]
        elif name.startswith("science_repo/"):
            tail = name[len("science_repo/"):]
        else:
            continue
        if not tail.endswith(".py"):
            continue
        module = tail[:-3].replace("/", ".")
        if module.endswith(".__init__"):
            module = module[:-9]
        if module in expected:
            raise ValueError("MODULE_DUPLICATE")
        expected[module] = str(root / name)
    result = {}
    for name, module in tuple(sys.modules.items()):
        if not any(name == r or name.startswith(r + ".") for r in
                   ("approximate_inner_gap_v1", "approximate_inner_gap_qualification_v1")):
            continue
        if module is None or name not in expected:
            raise ValueError("MODULE_UNKNOWN")
        file, spec = getattr(module, "__file__", None), getattr(module, "__spec__", None)
        origin = getattr(spec, "origin", None)
        if (file is None or origin is None or str(Path(file).resolve()) != expected[name]
                or str(Path(origin).resolve()) != expected[name]):
            raise ValueError("MODULE_ORIGIN")
        result[name] = {"file": expected[name]}
    return result


def resources(apply=False):
    if sys.version_info < (3, 11) or not sys.platform.startswith("linux"):
        raise RuntimeError("LINUX_PYTHON_3_11")
    if apply:
        allowed = sorted(os.sched_getaffinity(0))
        if not allowed:
            raise RuntimeError("CPU_EMPTY")
        os.sched_setaffinity(0, {allowed[0]})
        for kind, bound in ((resource.RLIMIT_AS, 512 * 1024 * 1024),
                            (resource.RLIMIT_FSIZE, 4 * 1024 * 1024)):
            _, hard = resource.getrlimit(kind)
            if hard != resource.RLIM_INFINITY and hard < bound:
                raise RuntimeError("RESOURCE_TOO_SMALL")
            resource.setrlimit(kind, (bound, bound))
    limits = {name: list(resource.getrlimit(kind)) for name, kind in
              (("as", resource.RLIMIT_AS), ("fsize", resource.RLIMIT_FSIZE))}
    affinity = sorted(os.sched_getaffinity(0))
    if (len(affinity) != 1 or limits["as"] != [536870912, 536870912]
            or limits["fsize"] != [4194304, 4194304]):
        raise RuntimeError("RESOURCE_BINDING")
    return {"python": list(sys.version_info[:3]), "affinity": affinity, "limits": limits,
            "pid": os.getpid(), "aggregate_cgroup_observed": False, "physical_cost": None}


def no_children():
    try:
        os.waitpid(-1, os.WNOHANG)
    except ChildProcessError:
        return True
    raise RuntimeError("CHILD_NOT_QUIESCENT")
