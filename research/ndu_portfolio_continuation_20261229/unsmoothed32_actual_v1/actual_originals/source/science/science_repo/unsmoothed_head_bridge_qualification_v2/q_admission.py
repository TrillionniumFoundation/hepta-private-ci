"""Exact source closure and ordinary module origins; no candidate evaluation."""
import hashlib
import json
import os
from pathlib import Path
import resource
import sys
from .actions_io import bounded_read, exact_path
from .q_contract import AS_BYTES, FILE_CAP

REFERENCE_NAMES = ("head_bridge_exact_reference_v1", "head_bridge_decimal_reference_v1")
ALIASES = {
    "head_bridge_row_fixtures_v1": "parent_source/qualification_design/bridge_fixtures_v1.py",
    "head_bridge_point_fixtures_v1": "parent_source/qualification_design/point_fixtures_v1.py",
    "head_bridge_exact_reference_v1": "parent_source/reference/exact_row_reference_v1.py",
    "head_bridge_decimal_reference_v1": "parent_source/reference/independent_decimal.py",
}


def source_identity(bundle, checkpoint, expected_sha256):
    bundle = Path(bundle).resolve(strict=True)
    raw = bounded_read(bundle / "SOURCE_FREEZE_V2.json")
    if hashlib.sha256(raw).hexdigest() != expected_sha256:
        raise ValueError("BOUND_SOURCE_FREEZE")
    freeze = json.loads(raw)
    rows, seen = [], set()
    for row in freeze["files"]:
        checkpoint()
        name = row["path"]
        if name in seen:
            raise ValueError("SOURCE_DUPLICATE")
        seen.add(name)
        path = exact_path(bundle, name)
        data = bounded_read(path)
        observed = dict(path=name, bytes=len(data), sha256=hashlib.sha256(data).hexdigest())
        if observed["bytes"] != row["bytes"] or observed["sha256"] != row["sha256"]:
            raise ValueError("SOURCE_IDENTITY")
        rows.append(observed)
    return dict(freeze_sha256=hashlib.sha256(raw).hexdigest(),
                files=rows, source_root=str(bundle))


def origins(bundle, source, reference_allowed):
    roots = ("fixed_law_head_multimodal_optimizer_v1", "categorical256_ndu_interval_v1",
             "unsmoothed_head_probability_bridge_v1", "unsmoothed_head_bridge_qualification_v2")
    expected = {}
    for row in source["files"]:
        name = row["path"]
        if "/science_repo/" in name:
            tail = name.split("/science_repo/", 1)[1]
        elif name.startswith("science_repo/"):
            tail = name[len("science_repo/"):]
        else:
            continue
        if tail.endswith(".py"):
            module = tail[:-3].replace("/", ".")
            if module.endswith(".__init__"):
                module = module[:-9]
            if module in expected:
                raise ValueError("MODULE_MAP_DUPLICATE")
            expected[module] = str((Path(bundle) / name).resolve())
    for name, relative in ALIASES.items():
        expected[name] = str((Path(bundle) / relative).resolve())
    out = {}
    for name, module in tuple(sys.modules.items()):
        if not (name in ALIASES or any(name == r or name.startswith(r + ".") for r in roots)):
            continue
        if name in REFERENCE_NAMES and not reference_allowed:
            raise ValueError("REFERENCE_IMPORTED_BEFORE_SEAL")
        if name not in expected or module is None:
            raise ValueError("UNDECLARED_MODULE")
        file = getattr(module, "__file__", None)
        origin = getattr(getattr(module, "__spec__", None), "origin", None)
        if (file is None or origin is None
                or str(Path(file).resolve()) != expected[name]
                or str(Path(origin).resolve()) != expected[name]):
            raise ValueError("MODULE_ORIGIN")
        out[name] = dict(file=expected[name])
    return out


def resources(apply=False):
    if sys.version_info < (3, 11):
        raise RuntimeError("PYTHON_3_11_OR_LATER")
    if apply:
        affinity = sorted(os.sched_getaffinity(0))
        if not affinity:
            raise RuntimeError("EMPTY_AFFINITY")
        os.sched_setaffinity(0, {affinity[0]})
        for kind, cap in ((resource.RLIMIT_AS, AS_BYTES), (resource.RLIMIT_FSIZE, FILE_CAP)):
            soft, hard = resource.getrlimit(kind)
            bound = cap if hard == resource.RLIM_INFINITY else min(cap, hard)
            resource.setrlimit(kind, (bound, hard))
    affinity = sorted(os.sched_getaffinity(0))
    limits = {name: list(resource.getrlimit(kind)) for name, kind in
        (("address_space", resource.RLIMIT_AS), ("file_size", resource.RLIMIT_FSIZE))}
    if (len(affinity) != 1 or not 0 < limits["address_space"][0] <= AS_BYTES
            or not 0 < limits["file_size"][0] <= FILE_CAP):
        raise RuntimeError("RESOURCE_BINDING")
    return dict(python=list(sys.version_info[:3]), affinity=affinity, limits=limits,
        pid=os.getpid(), actual_host_fee=None)


def no_children():
    try:
        os.waitpid(-1, os.WNOHANG)
    except ChildProcessError:
        return True
    raise RuntimeError("CHILD_PROCESS_NOT_QUIESCENT")
