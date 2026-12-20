"""Pinned source/model bytes and verified imports for the current owner run."""

import hashlib
import json
import os
import sys
from pathlib import Path

import numpy as np
from hepta_cells.bundle import Bundle
from hepta_cells.calibrated_component import CalibratedCombiner
from hepta_cells.coupled_study import restore
from hepta_cells.joint_continual_evidence_v2 import clock, elapsed
from hepta_cells.population_closure import write_json

HERE = Path(__file__).resolve().parent
REPO = Path(__file__).resolve().parents[3]


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def read(path):
    return json.loads(Path(path).read_text())


def pinned(path, expected):
    if sha(path) != expected:
        raise ValueError("artifact differs from the caller's external pin")
    return read(path)


def sources():
    paths = [
        path
        for name in ("hepta_cells", "hepta_pred1")
        for path in (REPO / "scripts" / name).glob("*.py")
    ]
    paths += list(HERE.glob("*.py")) + [HERE / "protocol.json", HERE / "CONTRACT.md"]
    permitted = {path.resolve() for path in paths}
    helpers = {path.stem for path in HERE.glob("*.py")}
    for name, module in tuple(sys.modules.items()):
        origin = getattr(module, "__file__", None)
        relevant = name.split(".", 1)[0] in ("hepta_cells", "hepta_pred1")
        relevant |= name in helpers
        relevant |= (
            name == "__main__" and origin is not None and Path(origin).name == "run.py"
        )
        if relevant and (origin is None or Path(origin).resolve() not in permitted):
            raise ValueError(
                "loaded module is outside the pinned owner source tree: " + name
            )
    return {str(path.relative_to(REPO)): sha(path) for path in sorted(paths)}


def arrays(path, **values):
    with Path(path).open("xb") as stream:
        np.savez_compressed(stream, **values)
        stream.flush()
        os.fsync(stream.fileno())


def file_row(root, path):
    return {
        "path": str(path.relative_to(root)),
        "sha256": sha(path),
        "bytes": path.stat().st_size,
    }


def verify_files(root, rows):
    for row in rows:
        path = (root / row["path"]).resolve()
        if (
            not path.is_relative_to(root.resolve())
            or path.stat().st_size != row["bytes"]
            or sha(path) != row["sha256"]
        ):
            raise ValueError("profile/model/input bytes differ")


def load(root, expected):
    index = pinned(root / "INDEX.json", expected)
    if pinned(root / "SOURCE.json", index["source_manifest_sha256"]) != sources():
        raise ValueError("admission implementation changed")
    p = pinned(root / "PROTOCOL.json", index["protocol_sha256"])
    if set(index["profiles"]) != {"source", "candidate", "uniform"}:
        raise ValueError("the complete fixed profile set is required")
    verify_files(root, index["files"])
    source = index["source"]
    pair = restore(root / "models", source["model"], source["base"], source["seed"])
    factory = CalibratedCombiner(pair)
    if factory.profile != index["composition"]:
        raise ValueError("restored source combination differs")
    models = {}
    for name, row in index["profiles"].items():
        model = factory.model(
            row["alpha"],
            "restored",
            cell_id=p["cell_id"],
            bundle=Bundle(**row["bundle"]),
        )
        if model.identity.digest != row["identity"]:
            raise ValueError("restored calibrated component differs")
        models[name] = model
    return p, index, factory, models


__all__ = ["clock", "elapsed", "write_json"]
