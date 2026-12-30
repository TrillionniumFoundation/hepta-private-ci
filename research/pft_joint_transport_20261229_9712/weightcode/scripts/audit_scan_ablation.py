"""Controlled extensions of the pinned WeightCode SCAN replay.

Runs ablations and a function-preserving residual-coordinate permutation.
No external editor, gradients, model training, or held-out label fitting.
The upstream replay must have succeeded before this script is run.
"""

import importlib.util
import json
import os
from pathlib import Path
import subprocess
import sys
import time

for key in ("OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS", "OMP_NUM_THREADS"):
    os.environ[key] = "1"

import numpy as np

ROOT = Path(os.environ.get("WEIGHTCODE_CHECKOUT", Path(__file__).resolve().parents[1])).resolve()
sys.path.insert(0, str(ROOT))

from weightcode.baselines.instance_io import load_instance
from weightcode.common.identity import params_sha256
from weightcode.evalkit.metrics import rows_right, token_accuracy
from weightcode.evalkit.scanskill import seq_predictions
from weightcode.examples.replay import session_limits
from weightcode.examples.scan import CHILD_SHA256, PROGRAM_SHA256, SESSION_ID, test_rows
from weightcode.examples.fetch import file_sha256
from weightcode.harness.seqskill import scan_experience
from weightcode.harness.program import DERIVED_PATCH
from weightcode.patch import apply_patch, load_patch

UPSTREAM_COMMIT = "1f44b6601aeb2d0ec9925ca657f2b51bed5e1c0b"


def residual_permutation(params, perm):
    """Reparameterize every residual channel, preserving the computed function.

    Q/K/V and FFN hidden output coordinates remain fixed. Their input columns,
    and residual-producing output rows, change with the residual basis.
    """
    result = {key: value.copy() for key, value in params.items()}
    for key, value in params.items():
        if key in ("tok_emb.weight", "pos_emb.weight"):
            result[key] = value[:, perm]
        elif key in ("ln_f.weight", "ln_f.bias"):
            result[key] = value[perm]
        elif ".ln1." in key or ".ln2." in key:
            result[key] = value[perm]
        elif key == "head.weight":
            result[key] = value[:, perm]
        elif any(f".attn.{part}.weight" in key for part in ("q", "k", "v")):
            result[key] = value[:, perm]
        elif ".attn.o.weight" in key or ".mlp.fc2.weight" in key:
            result[key] = value[perm, :]
        elif ".attn.o.bias" in key or ".mlp.fc2.bias" in key:
            result[key] = value[perm]
        elif ".mlp.fc1.weight" in key:
            result[key] = value[:, perm]
    return {key: np.ascontiguousarray(value) for key, value in result.items()}


def readout(name, params, forward, splits):
    start = time.perf_counter()
    metrics, predictions = {}, {}
    for split, arrays in splits.items():
        pred = seq_predictions(forward, params, arrays["x"], arrays["y"], batch_size=256)
        right = rows_right(arrays["y"], pred)
        metrics[split] = {
            "n": int(len(right)), "right": int(np.count_nonzero(right)),
            "exact_match": float(np.mean(right)),
            "token_accuracy": float(token_accuracy(arrays["y"], pred)),
        }
        predictions[split] = pred
    metrics["wall_seconds"] = time.perf_counter() - start
    metrics["params_sha256"] = params_sha256(params)
    print(name, json.dumps(metrics), flush=True)
    return metrics, predictions


def main():
    out = ROOT / "out"
    replay_results = sorted((out / "scan/runs").glob("*/result.json"))
    if not replay_results:
        raise RuntimeError("Run the official SCAN replay successfully first")
    official_path = replay_results[-1]
    official = json.loads(official_path.read_text())
    if not official.get("matches_paper"):
        raise RuntimeError("The upstream replay does not match the published result")
    hf = out / "scan/downloads/hf"
    instance = load_instance(hf / "weights/instances/ncc5c260f")
    new, old = test_rows(out / "scan/downloads/scan", instance.private)
    splits = {"new": new, "old": old}
    patch_dir = official_path.parent / "replay/patch"
    patch = load_patch(patch_dir / DERIVED_PATCH)
    full = apply_patch(instance.params, patch, patch_dir,
                       session_limits(hf / f"records/sessions/{SESSION_ID}"),
                       instance.params_sha256).child
    if params_sha256(full) != CHILD_SHA256:
        raise RuntimeError("Reconstructed edited weights differ from the official child")

    report = {
        "upstream_commit": (subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT, text=True).strip()
                            if (ROOT / ".git").exists() else UPSTREAM_COMMIT),
        "numpy_version": np.__version__, "cpu_blas_threads": 1, "official_result": str(official_path),
        "official_matches_paper": True,
        "instance_id": instance.instance_id, "n_parameters": sum(v.size for v in full.values()),
        "seed": 20261229, "variants": {},
        "scope": "One fixed SCAN model, known grammar, published edited program; residual gauge permutation is not independent retraining.",
    }
    report_path = out / "scan_ablation_and_gauge.json"

    def record(name, params, reference_params=None):
        metrics, preds = readout(name, params, instance.forward, splits)
        metrics["changed_vs_original_base"] = int(sum(np.count_nonzero(params[k] != instance.params[k]) for k in params))
        reference = instance.params if reference_params is None else reference_params
        metrics["reference_base_sha256"] = params_sha256(reference)
        metrics["changed_vs_reference_base"] = int(sum(np.count_nonzero(params[k] != reference[k]) for k in params))
        report["variants"][name] = metrics
        report_path.write_text(json.dumps(report, indent=2) + "\n")
        return preds

    # Labels are read only for scoring, never to choose these fixed ablations.
    for name, selected in (
        ("embedding_only", {"tok_emb.weight"}),
        ("head_only", {"head.weight", "head.bias"}),
        ("full_without_bias", {"tok_emb.weight", "head.weight"}),
    ):
        params = {k: (full[k] if k in selected else v) for k, v in instance.params.items()}
        record(name, params)

    base_preds = record("base", instance.params)
    full_preds = record("full", full)
    for split in splits:
        for variant, key in (("base", "em_base"), ("full", "em_child")):
            actual = report["variants"][variant][split]["exact_match"]
            if abs(actual - official[split][key]) > 1e-12:
                raise AssertionError(f"Independent {variant}/{split} readout disagrees with the official replay")
    report["independent_readout_matches_official"] = True
    width = instance.params["tok_emb.weight"].shape[1]
    perm = np.random.default_rng(20261229).permutation(width)
    gauge_base = residual_permutation(instance.params, perm)
    gauge_full = residual_permutation(full, perm)
    gauge_base_preds = record("gauge_base", gauge_base, gauge_base)
    gauge_full_preds = record("gauge_transformed_full", gauge_full, gauge_base)
    report["gauge"] = {
        "residual_width": int(width), "permutation": perm.tolist(),
        "base_labels_identical": all(np.array_equal(base_preds[s], gauge_base_preds[s]) for s in splits),
        "edited_labels_identical": all(np.array_equal(full_preds[s], gauge_full_preds[s]) for s in splits),
    }

    copied = {k: (gauge_base[k].astype(np.float64) + full[k].astype(np.float64)
                  - instance.params[k].astype(np.float64)).astype(np.float32)
              for k in gauge_base}
    record("gauge_blindly_copied_delta", copied, gauge_base)

    program_path = hf / f"records/sessions/{SESSION_ID}/final/centroid_meanrow_floor.py"
    if file_sha256(program_path) != PROGRAM_SHA256:
        raise RuntimeError("Published update program changed after the official replay")
    spec = importlib.util.spec_from_file_location("reviewed_published_scan_program", program_path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    layout = json.loads((instance.instance_dir / "model_spec.json").read_text())
    layout.pop("model_id", None)
    experience, _ = scan_experience(instance)
    start = time.perf_counter()
    deltas = module.update({"params": gauge_base, "forward": instance.forward, "layout": layout}, experience)
    rerun = {k: (v.astype(np.float64) + deltas.get(k, 0.0)).astype(np.float32) for k, v in gauge_base.items()}
    report["gauge"]["program_wall_seconds"] = time.perf_counter() - start
    report["gauge"]["max_abs_reexecution_vs_transformed_full"] = max(float(np.max(np.abs(rerun[k] - gauge_full[k]))) for k in rerun)
    rerun_preds = record("gauge_reexecuted_program", rerun, gauge_base)
    report["gauge"]["reexecuted_labels_identical"] = all(np.array_equal(full_preds[s], rerun_preds[s]) for s in splits)
    report["gauge"]["reexecuted_changed_vs_gauge_base"] = int(sum(np.count_nonzero(rerun[k] != gauge_base[k]) for k in rerun))
    report_path.write_text(json.dumps(report, indent=2) + "\n")
    if not (report["gauge"]["base_labels_identical"] and report["gauge"]["edited_labels_identical"]):
        raise AssertionError("The implemented residual permutation failed to preserve predictions")
    print("Saved", report_path, flush=True)


if __name__ == "__main__":
    main()
