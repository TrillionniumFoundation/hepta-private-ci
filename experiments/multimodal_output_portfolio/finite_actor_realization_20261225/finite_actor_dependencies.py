"""Exact restored upstream, original selected parameters, and frozen laws."""
import hashlib
import importlib
import json
from pathlib import Path
import sys
import numpy as np

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent / "weighted_root_control_20261225"
ROOT_MANIFEST = "94708180c32015a1358dcf739fcb205d631cb43662d8f0608813dc1eb97ae0a8"
ARRAY_NAME = "results/local_public_synthetic_v1/RETAINED_ARRAYS.npz"
ARRAY_SHA = "f895b11e9c9915d82e3bc5ea9a835fa9a971152d61e1b19bc0058130975f4d0f"
QUAL_NAME = "results/local_public_synthetic_v1/QUALIFICATION.json"
QUAL_SHA = "4d9c109a0792b07ddb67f1a780c8fa35bea8c5532b3928e02d342041a1d2de29"
PATH_NAME = "results/local_public_synthetic_v1/PATH_LAWS.json"
PATH_SHA = "d61208968e6916ed63b89f087b7b68b0aa451fc2dd112451e7eaf5b584a778b3"


def digest(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def identity():
    if digest(ROOT / "SOURCE_MANIFEST.json") != ROOT_MANIFEST:
        raise RuntimeError("original root source identity changed")
    manifest = json.loads((ROOT / "SOURCE_MANIFEST.json").read_bytes())
    paths = {k: v["sha256"] for k, v in manifest["execution_files"].items()}
    paths.update(manifest["reference_files"])
    paths.update({"SOURCE_MANIFEST.json": ROOT_MANIFEST,
                  ARRAY_NAME: ARRAY_SHA, QUAL_NAME: QUAL_SHA, PATH_NAME: PATH_SHA})
    for name, expected in paths.items():
        if digest(ROOT / name) != expected:
            raise RuntimeError("restored upstream differs: " + name)
    return {"../weighted_root_control_20261225/" + k: v for k, v in paths.items()}


identity()
sys.path.insert(0, str(ROOT))


def original(name):
    module = importlib.import_module(name)
    if Path(module.__file__).resolve() != ROOT / (name + ".py"):
        raise RuntimeError("a different upstream module was imported: " + name)
    return module


core = original("weighted_control_core")
objective = original("weighted_control_objective")
runtime = original("weighted_control_runtime")
dep = original("weighted_control_dependencies")
qualification = original("verify_weighted_root_control")
support = original("weighted_control_qualification_support")
FrozenVisibleKernel = original("weighted_visible_kernel").FrozenVisibleKernel


def array_sha(value):
    return hashlib.sha256(np.asarray(value, dtype="<f8").tobytes(order="C")).hexdigest()


def load():
    with np.load(ROOT / ARRAY_NAME, allow_pickle=False) as archive:
        p = {k: archive["candidate_2_parameter_" + k].copy() for k in core.SHAPES}
        anchor = {k: archive["baseline_parameter_" + k].copy() for k in core.SHAPES}
        observed, mean = archive["observed"].copy(), archive["mean"].copy()
        signal = FrozenVisibleKernel(archive["visible_kernel_weight"], archive["visible_kernel_bias"])
        law = dep.target_law.FrozenAffineLawMap(archive["target_map_weight"],
            archive["target_map_bias"], archive["target_labels"], archive["target_templates"])
    if observed.shape != (2, 64) or any(not np.any(p[k] != anchor[k]) for k in core.SHAPES):
        raise ValueError("the original two-context selected model is required")
    return p, anchor, observed, mean, signal, law
