"""Separate readout/run identities, cold/warm initialization and exact resume."""
import json
from pathlib import Path
import numpy as np

import all_boundary_core as core
import all_boundary_static as static
from base_dependencies import BASE, DEPENDENCIES, adam, data, model

PROFILE = "hepta.all-boundary-qvi.root-training.v1"
MAPPED_PROFILE = "hepta.hcsn.qvi.readout.v2.all-boundary-last8.f64.research"
ARMS, PANELS = ("joint", *static.ROUTES), ("cold", "warm")
WARM = {
    17: {"mapped_sha256": "bf5636ef2b85ee3509c8dfa8956a94005d4a425cd0a5335a843160466efc01cc",
         "direct_sha256": "f5a4fc938ee783f855c6e7160eb7489a307a6fe5066ab8c3c131a5a02baafd64",
         "direct_summary_sha256": "329832e42e14811cf104972b036458a6be4587303e769ff722d6114bd839c81c"},
    71: {"mapped_sha256": "a02b79681014b75ea7fdbe8a7a52a150a02c994f7e5eb13ab0ce6e1bccef4ce7",
         "direct_sha256": "b2f5db2f804fa6c26d901cefc586b88acfe9eecfae93c7e9946a14c1e38c03f6",
         "direct_summary_sha256": "fe980b0c4ea07a20d0865d06a2fda512e89cb5752ed03bc95133b484dda0e4f6"}}
LOCAL_SOURCES = (
    "base_dependencies.py", "all_boundary_core.py", "all_boundary_adjoint.py",
    "all_boundary_static.py", "all_boundary_inference.py", "all_boundary_study.py",
    "train_all_boundary_study.py", "all_boundary_validation.py", "evaluate_all_boundary_study.py",
    "qualification_checks.py", "qualification_execution.py", "qualification_training.py",
    "verify_all_boundary.py", "ALL_BOUNDARY_PROTOCOL.json", "DESIGN_ZH.md")
MAPPED_KEYS = ("encoder_w", "encoder_b", "head_w", "head_b", "body", "adapter")


def source_identity():
    root = Path(__file__).resolve().parent
    result = {name: adam.sha(root/name) for name in LOCAL_SOURCES}
    for name, expected in DEPENDENCIES.items():
        actual = adam.sha(BASE/name)
        if actual != expected:
            raise ValueError("frozen dependency changed")
        result["../hepta_controlled_training_20261225/"+name] = actual
    name = "../hepta_initial_state_20261225/qvi_batch.py"
    result[name] = adam.sha(root/name)
    if result[name] != "40bb9a0d9de91a45b35a3cefd34e43e1b31c93cf9036fe9a6a2bbbad7331c7ca":
        raise ValueError("frozen physical kernel changed")
    return result


def run_identity(panel, arm, seed):
    if panel not in PANELS or arm not in ARMS or seed not in WARM:
        raise ValueError("undeclared all-boundary run")
    return {"profile": PROFILE, "readout_profile": core.PROFILE, "panel": panel, "arm": arm,
            "seed": seed, "inputs_sha256": data.INPUT_SHA, "teacher_sha256": data.TEACHER_SHA,
            "source_sha256": source_identity(), "model_fit_rows": 512, "final_step": 240,
            "warm_lineage": WARM[seed] if panel == "warm" else None}


def inject_mapping(parameters, mapped, body):
    """Parameter-only initialization; accepts no labels, targets or examples."""
    if set(mapped) != set(MAPPED_KEYS):
        raise ValueError("mapped six-array parameter layout differs")
    if any(np.asarray(mapped[k]).shape != core.SHAPES[k] or not np.isfinite(mapped[k]).all()
           or np.asarray(mapped[k]).dtype != np.float64 for k in MAPPED_KEYS):
        raise ValueError("invalid mapped initialization array")
    if not np.array_equal(mapped["body"], body):
        raise ValueError("warm initialization does not carry the original teacher body")
    result = {k: np.array(v, dtype=np.float64, copy=True) for k, v in parameters.items()}
    result.update({k: mapped[k].copy() for k in MAPPED_KEYS})
    adam.validate(adam.initialize(result))
    return result


def initialize(panel, seed, body, mean, warm_checkpoint=None):
    if panel not in PANELS or seed not in WARM:
        raise ValueError("undeclared initialization")
    parameters = model.initialize(seed, body)
    if panel == "cold":
        if warm_checkpoint is not None:
            raise ValueError("cold initialization does not admit a warm checkpoint")
        return adam.initialize(parameters)
    if warm_checkpoint is None or adam.sha(warm_checkpoint) != WARM[seed]["mapped_sha256"]:
        raise ValueError("warm initialization requires the frozen mapped bytes")
    with np.load(warm_checkpoint, allow_pickle=False) as archive:
        expected = set(MAPPED_KEYS)|{"observed_fit_mean", "readout_profile", "source_checkpoint_sha256"}
        if (set(archive.files) != expected or str(archive["readout_profile"].item()) != MAPPED_PROFILE
                or str(archive["source_checkpoint_sha256"].item()) != WARM[seed]["direct_sha256"]
                or not np.array_equal(archive["observed_fit_mean"], mean)):
            raise ValueError("warm readout, direct source or model-fit normalizer differs")
        mapped = {k: archive[k].copy() for k in MAPPED_KEYS}
    return adam.initialize(inject_mapping(parameters, mapped, body))


def validate_identity(identity):
    if (identity.get("profile") != PROFILE or identity.get("readout_profile") != core.PROFILE
            or identity.get("panel") not in PANELS or identity.get("arm") not in ARMS
            or identity.get("seed") not in WARM):
        raise ValueError("checkpoint belongs to another scientific profile")
    if identity != run_identity(identity["panel"], identity["arm"], identity["seed"]):
        raise ValueError("checkpoint source/input/initialization identity differs")


def load_checkpoint(path, identity, digest):
    validate_identity(identity)
    restored = adam.load(path, identity, digest)
    validate_identity(restored[2])
    return restored


def save_checkpoint(path, state, mean, identity, history, seconds, provenance):
    validate_identity(identity)
    return adam.save(path, state, mean, identity, history, seconds, provenance)


def pretraining_cost(seed, summary_path):
    if seed not in WARM or adam.sha(summary_path) != WARM[seed]["direct_summary_sha256"]:
        raise ValueError("warm pretraining summary identity differs")
    summary = json.loads(Path(summary_path).read_text())
    if (summary["checkpoint_sha256"] != WARM[seed]["direct_sha256"]
            or summary["updates"] != 240 or summary["model_fit_rows"] != 512
            or summary["seed"] != seed or summary["arm"] != "direct"
            or summary["inputs_sha256"] != data.INPUT_SHA
            or summary["confirmation_metrics_computed"]):
        raise ValueError("warm pretraining lineage is not the frozen direct run")
    return {"source_checkpoint_sha256": summary["checkpoint_sha256"],
            "source_summary_sha256": adam.sha(summary_path), "updates": summary["updates"],
            "training_contexts": summary["training_forward_examples"],
            "training_qvi_tick_examples": summary["training_qvi_tick_examples"],
            "optimizer_seconds": summary["optimizer_seconds"],
            "wall_seconds_before_manifest": summary["wall_seconds_before_manifest"],
            "actual_resource_count_per_seed": 1,
            "per_finetuned_model_lineage_updates": 480,
            "no_update_baseline_lineage_updates": 240}
