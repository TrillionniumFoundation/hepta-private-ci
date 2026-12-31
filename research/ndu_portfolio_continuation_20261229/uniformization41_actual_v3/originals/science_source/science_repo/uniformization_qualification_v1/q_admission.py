"""Frozen-file, interpreter, resource and imported-module identity admission."""

import json
import os
from pathlib import Path
import resource
import sys
from .q_contract import ADDRESS_SPACE, FILE_LIMIT, FREEZE_SCHEMA
from .q_io import identity, read_bytes, require

META_NAMES = frozenset(("SOURCE_FREEZE_V1.json", "SOURCE_CANDIDATE_V1.json",
                       "SOURCE_LOCATIONS_V1.json", "AUTHOR_STATIC_REVIEW_V1.json"))
REFERENCE_IMPLEMENTATIONS = (
    "uniformization_block_reference_v1.reference_guard",
    "uniformization_block_reference_v1.block_reference",
)


def reference_absent() -> bool:
    return not any(name in sys.modules for name in REFERENCE_IMPLEMENTATIONS)


def source_admission(root: Path, freeze: Path, expected_sha: str, checkpoint) -> tuple[dict, list]:
    require(root.is_absolute() and root.resolve() == root, "SOURCE_ROOT_CANONICAL")
    require(freeze == root / "SOURCE_FREEZE_V1.json", "SOURCE_FREEZE_PATH")
    require(identity(freeze)["sha256"] == expected_sha, "SOURCE_FREEZE_DIGEST")
    value = json.loads(read_bytes(freeze))
    require(value["schema"] == FREEZE_SCHEMA, "SOURCE_FREEZE_SCHEMA")
    names = [row["relative_path"] for row in value["payload"]]
    require(names == sorted(set(names)), "SOURCE_PAYLOAD_ORDER")
    for row in value["payload"]:
        checkpoint()
        rel = Path(row["relative_path"])
        require(not rel.is_absolute() and ".." not in rel.parts, "SOURCE_RELATIVE_PATH")
        require(identity(root / rel) == {"bytes": row["bytes"], "sha256": row["sha256"]},
                "SOURCE_PAYLOAD_IDENTITY:" + rel.as_posix())
    paths = list(root.rglob("*"))
    require(all(not p.is_symlink() for p in paths), "SOURCE_SYMLINK")
    actual = {p.relative_to(root).as_posix() for p in paths if not p.is_dir()}
    require(actual == set(names) | META_NAMES, "SOURCE_EXACT_FILE_SET")
    rows = source_snapshot(root, value, checkpoint)
    return value, rows


def source_snapshot(root: Path, freeze: dict, checkpoint) -> list:
    names = sorted({r["relative_path"] for r in freeze["payload"]} | META_NAMES)
    result = []
    for name in names:
        checkpoint()
        result.append({"path": name, **identity(root / name)})
    paths = list(root.rglob("*"))
    require(all(not p.is_symlink() for p in paths), "SOURCE_SNAPSHOT_SYMLINK")
    actual = {p.relative_to(root).as_posix() for p in paths if not p.is_dir()}
    require(actual == set(names), "SOURCE_SNAPSHOT_SET")
    return result


def configure_resources() -> dict:
    require(sys.version_info[:2] == (3, 12), "PYTHON_3_12_REQUIRED")
    previous = sorted(os.sched_getaffinity(0))
    require(bool(previous), "EMPTY_CPU_AFFINITY")
    os.sched_setaffinity(0, {previous[0]})
    resource.setrlimit(resource.RLIMIT_AS, (ADDRESS_SPACE, ADDRESS_SPACE))
    resource.setrlimit(resource.RLIMIT_FSIZE, (FILE_LIMIT, FILE_LIMIT))
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
    row = resource_snapshot()
    row["affinity_before_entry"] = previous
    require(len(row["affinity"]) == 1, "ONE_CPU")
    require(row["rlimit_as"] == [ADDRESS_SPACE, ADDRESS_SPACE], "EXACT_AS")
    require(row["rlimit_fsize"] == [FILE_LIMIT, FILE_LIMIT], "EXACT_FSIZE")
    return row


def resource_snapshot() -> dict:
    usage = resource.getrusage(resource.RUSAGE_SELF)
    return {"python": sys.version, "executable": sys.executable,
            "pid": os.getpid(), "affinity": sorted(os.sched_getaffinity(0)),
            "rlimit_as": list(resource.getrlimit(resource.RLIMIT_AS)),
            "rlimit_fsize": list(resource.getrlimit(resource.RLIMIT_FSIZE)),
            "maxrss_native_units": usage.ru_maxrss,
            "self_user_seconds_repr": repr(usage.ru_utime),
            "self_system_seconds_repr": repr(usage.ru_stime),
            "aggregate_memory_limit_verified": False,
            "logical_work_is_not_cpu_instructions": True}


def module_bindings(root: Path, freeze: dict, include_reference: bool) -> list:
    expected = {}
    for row in freeze["payload"]:
        rel = row["relative_path"]
        for prefix in ("candidate/science_repo/", "reference/science_repo/", "science_repo/"):
            if rel.startswith(prefix) and rel.endswith(".py"):
                name = rel[len(prefix):-3].replace("/", ".")
                name = name.removesuffix(".__init__")
                expected[name] = (root / rel, row)
    require(include_reference or reference_absent(), "PRESEAL_REFERENCE_IMPORT")
    rows = []
    for name in sorted(sys.modules):
        if not name.startswith(("finite_ctmc_uniformization_v1", "uniformization_block_reference_v1",
                                "uniformization_qualification_v1")):
            continue
        require(name in expected, "UNDECLARED_LOCAL_MODULE:" + name)
        path, pin = expected[name]
        module = sys.modules[name]
        require(Path(module.__file__).resolve() == path, "MODULE_FILE:" + name)
        require(module.__spec__ is not None and Path(module.__spec__.origin).resolve() == path,
                "MODULE_SPEC:" + name)
        require(identity(path) == {"bytes": pin["bytes"], "sha256": pin["sha256"]}, "MODULE_BYTES")
        code_files = []
        for key, obj in vars(module).items():
            if getattr(obj, "__module__", None) == name and hasattr(obj, "__code__"):
                require(Path(obj.__code__.co_filename).resolve() == path, "FUNCTION_CODE_FILE")
                code_files.append(key)
        rows.append({"module": name, "path": path.relative_to(root).as_posix(),
                     "sha256": pin["sha256"], "function_code_files_checked": sorted(code_files)})
    required = {"finite_ctmc_uniformization_v1", "finite_ctmc_uniformization_v1.core",
                "finite_ctmc_uniformization_v1.contract", "finite_ctmc_uniformization_v1.work",
                "uniformization_block_reference_v1", "uniformization_block_reference_v1.fixtures"}
    if include_reference:
        required.update(REFERENCE_IMPLEMENTATIONS)
    require(required <= {r["module"] for r in rows}, "REQUIRED_IMPORTED_MODULES")
    return rows
