"""Frozen source closure, write-once artifacts and externally supplied pins."""

import copy
import datetime
import hashlib
import json
import os
import platform
import shutil
import sys
import time
from contextlib import contextmanager
from pathlib import Path

import numpy as np

REL = Path("research/seven_cell_audit_20261220_continuation/learning_method")
CAL = Path("research/seven_cell_audit_20261219/calibrated_fresh/calibration_core.py")


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def read(path):
    return json.loads(Path(path).read_text())


def write(path, value):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("x") as stream:
        json.dump(value, stream, sort_keys=True, indent=2, allow_nan=False)
        stream.write("\n")
        stream.flush()
        os.fsync(stream.fileno())
    return sha(path)


def save_arrays(path, **values):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("xb") as stream:
        np.savez_compressed(stream, **values)
        stream.flush()
        os.fsync(stream.fileno())
    return sha(path)


def clock():
    return {
        "perf": time.perf_counter(),
        "cpu": time.process_time(),
        "utc": datetime.datetime.now(datetime.UTC).isoformat(),
    }


def elapsed(start):
    return {
        "utc_start": start["utc"],
        "utc_end": datetime.datetime.now(datetime.UTC).isoformat(),
        "wall_seconds": time.perf_counter() - start["perf"],
        "process_cpu_seconds": time.process_time() - start["cpu"],
        "argv": sys.argv,
        "pid": os.getpid(),
        "python": sys.version,
        "numpy": np.__version__,
        "platform": platform.platform(),
        "imported_sources": start.get("imported_sources", {}),
        "scope": "stage entry before source/protocol/restoration; final record persistence and interpreter startup excluded; external process record covers startup",
    }


def add(costs, scope, values):
    for key, value in values.items():
        if not isinstance(value, int) or value < 0:
            raise ValueError("integer nonnegative completed-work counters required")
        name = scope + "_" + key
        costs[name] = costs.get(name, 0) + value


@contextmanager
def cost_scope(costs, scope):
    """Transfer active completed counters even when the operation raises.

    Core operator exception receipts remain separate from these counters, so
    their completed prefix is counted exactly once by failure reporting.
    """
    local = {}
    try:
        yield local
    finally:
        add(costs, scope, local)


def pinned(path, expected):
    if not isinstance(expected, str) or len(expected) != 64 or sha(path) != expected:
        raise ValueError("external artifact pin differs")
    return read(path)


def fixture_protocol(base):
    value = copy.deepcopy(base)
    value["fixture_mode"] = "deterministic_sinusoidal_smoke_v1"
    value["seeds"], value["correlations"], value["case_count"] = [82593], [0.0], 1
    return value


def initialize(repo, output, publication_commit, *, fixture=False):
    repo, output = Path(repo).resolve(), Path(output).resolve()
    output.mkdir(parents=True, exist_ok=False)
    names = [
        p.relative_to(repo)
        for package in ("hepta_cells", "hepta_pred1")
        for p in sorted((repo / "scripts" / package).glob("*.py"))
    ]
    names += [
        p.relative_to(repo)
        for p in sorted((repo / REL).iterdir())
        if p.is_file() and p.suffix in (".py", ".md", ".json")
    ]
    names += [CAL]
    files = {}
    for name in sorted(set(names)):
        target = output / "source" / name
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(repo / name, target)
        files[str(name)] = {"sha256": sha(target), "bytes": target.stat().st_size}
    source_protocol = output / "source" / REL / "protocol.json"
    p = read(source_protocol)
    if fixture:
        p = fixture_protocol(p)
    protocol_pin = write(output / "PROTOCOL.json", p)
    manifest = {
        "schema": "hepta.macro-replay-source.v1",
        "files": files,
        "publication_commit": publication_commit,
        "source_protocol_sha256": sha(source_protocol),
        "run_protocol_sha256": protocol_pin,
        "fixture": fixture,
    }
    source_pin = write(output / "SOURCE_MANIFEST.json", manifest)
    write(
        output / "INITIALIZATION.json",
        {
            "source_pin": source_pin,
            "formal_data_generated": False,
            "publication_commit": publication_commit,
            "source_protocol_sha256": sha(source_protocol),
            "run_protocol_sha256": protocol_pin,
        },
    )
    return {"source_pin": source_pin, "root": str(output), "fixture": fixture}


def load(root, source_pin, costs):
    root = Path(root).resolve()
    manifest = pinned(root / "SOURCE_MANIFEST.json", source_pin)
    if Path(__file__).resolve() != root / "source" / REL / "study_io.py":
        raise ValueError("stage must execute frozen source tree")
    for name, entry in manifest["files"].items():
        if Path(name).is_absolute() or ".." in Path(name).parts:
            raise ValueError("invalid source-relative path")
        path = root / "source" / name
        if sha(path) != entry["sha256"] or path.stat().st_size != entry["bytes"]:
            raise ValueError("frozen source closure changed")
    actual = {
        str(p.relative_to(root / "source"))
        for p in (root / "source").rglob("*")
        if p.is_file() and p.suffix in (".py", ".md", ".json")
    }
    if actual != set(manifest["files"]):
        raise ValueError("unindexed source file")
    p = pinned(root / "PROTOCOL.json", manifest["run_protocol_sha256"])
    original = pinned(
        root / "source" / REL / "protocol.json", manifest["source_protocol_sha256"]
    )
    if p != (fixture_protocol(original) if manifest["fixture"] else original):
        raise ValueError("run protocol differs from source protocol object")
    if not manifest["fixture"] and (len(p["seeds"]) != 8 or p["case_count"] != 24):
        raise ValueError("complete 24-case formal protocol required")
    add(
        costs,
        "source_validation",
        {
            "files": len(manifest["files"]) + 2,
            "bytes": sum(v["bytes"] for v in manifest["files"].values())
            + (root / "PROTOCOL.json").stat().st_size
            + (root / "SOURCE_MANIFEST.json").stat().st_size,
        },
    )
    return p, manifest


def cases(p):
    result = [
        {
            "index": i * len(p["correlations"]) + j,
            "seed": seed,
            "rho": j,
            "name": f"{seed}-{j}",
        }
        for i, seed in enumerate(p["seeds"])
        for j in range(len(p["correlations"]))
    ]
    if len(result) != p["case_count"] or len({r["name"] for r in result}) != len(
        result
    ):
        raise ValueError("case registry differs from complete set")
    return result


def seal_directory(directory):
    directory = Path(directory)
    if (directory / "INDEX.json").exists():
        raise ValueError("already sealed")
    files = {
        str(p.relative_to(directory)): {"sha256": sha(p), "bytes": p.stat().st_size}
        for p in sorted(directory.rglob("*"))
        if p.is_file()
    }
    return write(
        directory / "INDEX.json",
        {"schema": "hepta.macro-replay-directory.v1", "files": files},
    )


def verify_directory(directory, pin, costs):
    directory = Path(directory)
    index = pinned(directory / "INDEX.json", pin)
    actual = {
        str(p.relative_to(directory))
        for p in directory.rglob("*")
        if p.is_file() and p.name != "INDEX.json"
    }
    if actual != set(index["files"]):
        raise ValueError("sealed directory artifact set differs")
    for name, entry in index["files"].items():
        path = directory / name
        if (
            Path(name).is_absolute()
            or ".." in Path(name).parts
            or sha(path) != entry["sha256"]
            or path.stat().st_size != entry["bytes"]
        ):
            raise ValueError("sealed artifact changed")
    add(
        costs,
        "artifact_validation",
        {
            "files": len(index["files"]) + 1,
            "bytes": sum(v["bytes"] for v in index["files"].values())
            + (directory / "INDEX.json").stat().st_size,
        },
    )
    return index


def finish(root, source_pin, name, body, start, costs):
    load(root, source_pin, costs)
    body.update(source_pin=source_pin, timing=elapsed(start), costs=costs)
    return write(Path(root) / name, body)


def failure(root, stage, start, error, costs):
    path = Path(root) / "FAILURES" / f"{stage}-{time.time_ns()}.json"
    write(
        path,
        {
            "stage": stage,
            "error": f"{type(error).__name__}: {error}",
            "timing": elapsed(start),
            "costs": costs,
            "partial_operator_receipt": getattr(error, "receipt", None),
            "automatic_restart": False,
            "outputs_deleted": False,
        },
    )
    return str(path)
