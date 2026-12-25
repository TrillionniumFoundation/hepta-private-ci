"""Frozen identities and shared validation; no acquisition or fitting."""
import json
from pathlib import Path
import sys

import numpy as np

HERE = Path(__file__).resolve().parent
PARENT = HERE.parent
sys.path.insert(0, str(PARENT))
from run_train import SEEDS, checkpoint, sources, sha, read_npz, write_npz, write_json

PAGE = "https://archive.ics.uci.edu/dataset/80/optical+recognition+of+handwritten+digits"
SOURCE_NAMES = ("PROTOCOL.md", "contract.py", "prepare_cohort.py", "law_codec.py",
                "export_laws.py", "metrics.py", "score_laws.py", "run_paths.py",
                "analyze.py", "acquire_source.py")
ARMS = ("confidence", "state", "blind", "original")
SELECTED = (*ARMS, "static")
BATCH, ID_BASE, RAW_ROWS = 64, 1000000, 3823


def require(condition, message):
    if not condition:
        raise ValueError(message)


def read_json(path):
    return json.loads(Path(path).read_text())


def verify_group(directory, hashes):
    for name, digest in hashes.items():
        path = Path(name)
        require(not path.is_absolute() and ".." not in path.parts, "Invalid manifest path")
        require(sha(Path(directory) / path) == digest, "Artifact changed: " + name)


def frozen():
    fixed = read_json(HERE / "SOURCE_FREEZE.json")
    require(fixed["schema"] == "hepta.external-writers.freeze.v1", "Wrong source freeze")
    require(set(fixed["source_sha256"]) == set(SOURCE_NAMES), "Incomplete source freeze")
    verify_group(HERE, fixed["source_sha256"])
    verify_group(PARENT, fixed["parent_sha256"])
    return fixed


def models(bundle, trained, selection):
    fixed = frozen()
    verify_group(bundle, fixed["model_bundle_sha256"])
    verify_group(trained, fixed["training_sha256"])
    require(sha(selection) == fixed["selection_sha256"], "Selection identity mismatch")
    prior, selected = read_json(Path(trained) / "manifest.json"), read_json(selection)
    expected = {str(seed): {**{arm: arm + "_greedy" for arm in ARMS},
                             "static": "static_T"} for seed in SEEDS}
    require(prior["source_sha256"] == sources(), "Parent training source mismatch")
    require(selected["schema"] == "hepta.low-cost.selection.v1"
            and selected["split"] == "validation" and selected["choices"] == expected
            and selected["source_sha256"] == sources()
            and selected["training_manifest_sha256"] == sha(Path(trained) / "manifest.json"),
            "Frozen validation choice mismatch")
    for seed in SEEDS:
        require(sha(checkpoint(bundle, seed)) == prior["seeds"][str(seed)]["checkpoint_sha256"],
                "Generator differs from actor training")
    return prior, selected


def cohort(directory, kind):
    require(kind in ("inputs", "targets"), "Unknown cohort component")
    frozen()
    directory = Path(directory)
    manifest = read_json(directory / "manifest.json")
    require(manifest["schema"] == "hepta.external-writers.cohort.v1"
            and manifest["source_freeze_sha256"] == sha(HERE / "SOURCE_FREEZE.json"),
            "Cohort/source mismatch")
    name = kind + ".npz"
    require(sha(directory / name) == manifest["files"][name], "Cohort component changed")
    data = read_npz(directory / name)
    n, ids = manifest["retained_rows"], data["id"]
    require(0 < n <= RAW_ROWS and ids.shape == (n,) and ids.dtype == np.int64
            and np.all((ids >= ID_BASE) & (ids < ID_BASE + RAW_ROWS))
            and np.all(np.diff(ids) > 0), "Invalid original-row identity")
    if kind == "inputs":
        require(set(data) == {"id", "x"} and data["x"].shape == (n, 128)
                and data["x"].dtype == np.float32 and np.isfinite(data["x"]).all()
                and np.all((data["x"] >= 0) & (data["x"] <= 1))
                and np.isin(data["x"][:, 64:], (0, 1)).all(), "Invalid observed input")
    else:
        require(set(data) == {"id", "target", "label"} and data["target"].shape == (n, 64)
                and data["label"].shape == (n,) and data["label"].dtype == np.int64
                and data["target"].dtype == np.float32 and np.isfinite(data["target"]).all()
                and np.all((data["target"] >= 0) & (data["target"] <= 1))
                and np.isin(data["label"], np.arange(10)).all(), "Invalid scoring target")
    return data, manifest


def finish(directory, manifest):
    directory = Path(directory)
    frozen()
    manifest["source_freeze_sha256"] = sha(HERE / "SOURCE_FREEZE.json")
    manifest["files"] = {p.name: sha(p) for p in sorted(directory.iterdir()) if p.is_file()}
    write_json(directory / "manifest.json", manifest)


def completed(directory, schema):
    directory = Path(directory)
    frozen()
    manifest = read_json(directory / "manifest.json")
    require(manifest["schema"] == schema
            and manifest["source_freeze_sha256"] == sha(HERE / "SOURCE_FREEZE.json"),
            "Completed output/source mismatch")
    verify_group(directory, manifest["files"])
    return manifest
