"""Write-once source/phase seals for the fixed 2-by-2 study."""

import datetime
import gzip
import hashlib
import json
import os
import platform
import shutil
import sys
import time
from pathlib import Path

import numpy as np
from reg_origins import module_map, validate_imports

REL = Path("research/seven_cell_audit_20261220_continuation/learning_regularization")
BASE = Path("research/seven_cell_audit_20261220_continuation/learning_method")
CAL = Path("research/seven_cell_audit_20261219/calibrated_fresh/calibration_core.py")


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def read(path):
    path = Path(path)
    raw = (
        gzip.decompress(path.read_bytes())
        if path.suffix == ".gz"
        else path.read_bytes()
    )
    return json.loads(raw)


def write(path, value):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    raw = (json.dumps(value, sort_keys=True, indent=2, allow_nan=False) + "\n").encode()
    if path.suffix == ".gz":
        raw = gzip.compress(raw, mtime=0)
    with path.open("xb") as stream:
        stream.write(raw)
        stream.flush()
        os.fsync(stream.fileno())
    return sha(path)


def arrays(path, **values):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("xb") as stream:
        np.savez_compressed(stream, **values)
        stream.flush()
        os.fsync(stream.fileno())
    return sha(path)


def pinned(path, expected):
    if not isinstance(expected, str) or len(expected) != 64 or sha(path) != expected:
        raise ValueError("external pin mismatch")
    return read(path)


def add(target, scope, values):
    for key, value in values.items():
        if type(value) is not int or value < 0:
            raise ValueError("completed cost counters must be nonnegative integers")
        name = scope + "_" + key
        target[name] = target.get(name, 0) + value


def clock():
    return {
        "wall": time.perf_counter_ns(),
        "cpu": time.process_time_ns(),
        "utc": datetime.datetime.now(datetime.UTC).isoformat(),
    }


def timing(start):
    return {
        "utc_start": start["utc"],
        "utc_end": datetime.datetime.now(datetime.UTC).isoformat(),
        "wall_ns": time.perf_counter_ns() - start["wall"],
        "process_cpu_ns": time.process_time_ns() - start["cpu"],
        "pid": os.getpid(),
        "pid_namespace": os.readlink("/proc/self/ns/pid"),
        "argv": sys.argv,
        "numpy": np.__version__,
        "python": sys.version,
        "platform": platform.platform(),
        "scope": "phase body; excludes interpreter and final result persistence",
    }


def initialize(repo, output, publication):
    repo, output = Path(repo).resolve(), Path(output).resolve()
    if len(publication) != 40:
        raise ValueError("source publication commit required")
    output.mkdir(parents=True, exist_ok=False)
    names = []
    for directory in (
        REL,
        BASE,
        Path("scripts/hepta_cells"),
        Path("scripts/hepta_pred1"),
    ):
        names.extend(
            p.relative_to(repo)
            for p in (repo / directory).glob("*")
            if p.is_file() and p.suffix in (".py", ".json", ".md")
        )
    names.append(CAL)
    files = {}
    for name in sorted(set(names)):
        target = output / "source" / name
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(repo / name, target)
        files[str(name)] = {"sha256": sha(target), "bytes": target.stat().st_size}
    protocol = read(output / "source" / REL / "protocol.json")
    protocol_pin = write(output / "PROTOCOL.json", protocol)
    pin = write(
        output / "SOURCE_MANIFEST.json",
        {
            "schema": "hepta.regularization-source.v2",
            "publication_commit": publication,
            "files": files,
            "modules": module_map(files),
            "protocol_sha256": protocol_pin,
            "study_data_generated": False,
        },
    )
    return {"source_pin": pin, "files": len(files), "root": str(output)}


def load(root, source_pin):
    root = Path(root).resolve()
    manifest = pinned(root / "SOURCE_MANIFEST.json", source_pin)
    if Path(__file__).resolve() != root / "source" / REL / "reg_io.py":
        raise ValueError("run must use its frozen source closure")
    for name, row in manifest["files"].items():
        p = root / "source" / name
        if Path(name).is_absolute() or ".." in Path(name).parts:
            raise ValueError("source-relative path required")
        if (
            p.is_symlink()
            or sha(p) != row["sha256"]
            or p.stat().st_size != row["bytes"]
        ):
            raise ValueError("source closure changed")
    actual = {
        str(p.relative_to(root / "source"))
        for p in (root / "source").rglob("*")
        if p.is_file()
    }
    if actual != set(manifest["files"]):
        raise ValueError("unindexed source file")
    if not sys.dont_write_bytecode or any(
        p.name == "__pycache__" or p.is_symlink() for p in (root / "source").rglob("*")
    ):
        raise ValueError(
            "fresh python -B and a cache-free regular source tree required"
        )
    if manifest["modules"] != module_map(manifest["files"]):
        raise ValueError("source module registry differs")
    p = pinned(root / "PROTOCOL.json", manifest["protocol_sha256"])
    if p != read(root / "source" / REL / "protocol.json"):
        raise ValueError("protocol changed after publication")
    if p["seeds"] != list(range(2026122201, 2026122209)) or p["case_count"] != 24:
        raise ValueError("exact formal registry required")
    return p, manifest


def cases(p):
    return [
        {"index": i * 3 + j, "seed": seed, "rho": j, "name": f"{seed}-{j}"}
        for i, seed in enumerate(p["seeds"])
        for j in range(3)
    ]


def seal(directory):
    directory = Path(directory)
    return write(
        directory / "INDEX.json",
        {
            "files": {
                str(p.relative_to(directory)): {
                    "sha256": sha(p),
                    "bytes": p.stat().st_size,
                }
                for p in sorted(directory.rglob("*"))
                if p.is_file()
            }
        },
    )


def verify(directory, pin):
    directory = Path(directory)
    index = pinned(directory / "INDEX.json", pin)
    actual = {
        str(p.relative_to(directory))
        for p in directory.rglob("*")
        if p.is_file() and p.name != "INDEX.json"
    }
    if actual != set(index["files"]):
        raise ValueError("phase file set differs")
    for name, row in index["files"].items():
        p = directory / name
        if Path(name).is_absolute() or ".." in Path(name).parts:
            raise ValueError("phase-relative path required")
        if sha(p) != row["sha256"] or p.stat().st_size != row["bytes"]:
            raise ValueError("phase byte identity differs")
    return index


def imported_sources(root, manifest):
    return validate_imports(root, manifest)
