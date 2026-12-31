"""Bound original source, fresh module paths and actual process limits."""
import os
import platform
import resource
import sys
from pathlib import Path

from .q_contract import ADDRESS_SPACE, FILE_SIZE, SOURCE_CAP
from .q_io import decoded, identity, read_bytes

PREFIXES = ("affine_floor_qualification_v1", "affine_observation_floor_v1",
            "dyadic_endpoint_v1", "joint_mass_trainable_critic_v1")

def resources():
    return {"python": platform.python_version(), "implementation": platform.python_implementation(),
            "system": platform.system(), "pid": os.getpid(), "ppid": os.getppid(),
            "affinity": sorted(os.sched_getaffinity(0)),
            "address_space": list(resource.getrlimit(resource.RLIMIT_AS)),
            "file_size": list(resource.getrlimit(resource.RLIMIT_FSIZE)),
            "bytecode_disabled": bool(sys.dont_write_bytecode),
            "torch_loaded": "torch" in sys.modules, "aggregate_cgroup_verified": False}

def require_resources(record):
    if (tuple(sys.version_info[:2]) != (3, 12) or record["implementation"] != "CPython"
            or record["system"] != "Linux" or len(record["affinity"]) != 1
            or record["address_space"] != [ADDRESS_SPACE, ADDRESS_SPACE]
            or record["file_size"] != [FILE_SIZE, FILE_SIZE]
            or not record["bytecode_disabled"] or record["torch_loaded"]):
        raise ValueError("fixed process resource admission")

def source_readback(root, manifest_path, expected_sha, failure, clock):
    root = Path(root).resolve(strict=True)
    control = read_bytes(manifest_path, SOURCE_CAP, failure, clock)
    if identity(control)["sha256"] != expected_sha:
        raise ValueError("source manifest identity")
    manifest = decoded(control)
    rows = manifest.get("files")
    if type(rows) is not list or not 1 <= len(rows) <= 128:
        raise ValueError("source manifest count")
    names, actual = set(), []
    for row in rows:
        clock.io_check()
        name = row["path"]
        if (type(name) is not str or name in names or name.startswith("/")
                or any(p in ("", ".", "..") for p in name.split("/"))):
            raise ValueError("source manifest path")
        names.add(name)
        path = root / name
        if path.resolve(strict=True) != path:
            raise ValueError("source path indirection")
        data = read_bytes(path, SOURCE_CAP, failure, clock)
        got = identity(data)
        if got != {"bytes": row["bytes"], "sha256": row["sha256"]}:
            raise ValueError("source payload changed: " + name)
        actual.append({"path": name, **got})
    return {"schema": "floor35.source-readback.v1",
            "manifest": identity(control), "files": actual}

def modules(root, source_record, failure, clock):
    root = Path(root).resolve(strict=True)
    expected = {row["path"]: row for row in source_record["files"]}
    records = []
    for name, module in sorted(tuple(sys.modules.items())):
        if not any(name == p or name.startswith(p + ".") for p in PREFIXES):
            continue
        relative = "science_repo/" + name.replace(".", "/")
        relative += "/__init__.py" if hasattr(module, "__path__") else ".py"
        if relative not in expected:
            raise ValueError("unexpected qualification module: " + name)
        path = root / relative
        origin = getattr(getattr(module, "__spec__", None), "origin", None)
        if getattr(module, "__file__", None) != str(path) or origin != str(path):
            raise ValueError("module origin mismatch: " + name)
        if hasattr(module, "__path__") and tuple(module.__path__) != (str(path.parent),):
            raise ValueError("package search path mismatch: " + name)
        got = identity(read_bytes(path, SOURCE_CAP, failure, clock))
        if got != {"bytes": expected[relative]["bytes"], "sha256": expected[relative]["sha256"]}:
            raise ValueError("loaded source changed")
        records.append({"module": name, "path": relative, **got})
    main = sys.modules.get("__main__")
    entry_path = str(root / "science_repo/affine_floor_qualification_v1/q_entry.py")
    if (getattr(main, "__file__", None) != entry_path
            or getattr(getattr(main, "__spec__", None), "origin", None) != entry_path):
        raise ValueError("entry module origin")
    return records
