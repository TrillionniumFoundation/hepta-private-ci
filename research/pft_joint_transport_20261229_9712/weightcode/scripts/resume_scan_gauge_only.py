"""Complete only the frozen ninth SCAN control after the first bounded window.

The published update program and all numeric operations are unchanged. The
first eight control records are preserved; the full model is read once more
only to recover its predictions for the originally frozen equality comparison.
"""

import copy
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import resource
import sys
import time

for name in ("OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS", "OMP_NUM_THREADS"):
    os.environ[name] = "1"

ROOT = Path(os.environ.get("WEIGHTCODE_CHECKOUT", Path(__file__).resolve().parents[1])).resolve()
PARENT_SCRIPT_SHA256 = "58be0ca43e1f09989ffdc9486bc7eb13e848054963a1e14023db806338eac217"
PARTIAL_SHA256 = "d0a088a15e95b4d8fefec956d6210d3e528d562e88fa57dbdd0c1714cd27d614"
OFFICIAL_SHA256 = "cd628dd4481042aecc3b92cdb0cb54854d1b33de2a3e0a602ce0b7557f792869"
EXPECTED_VARIANTS = {
    "embedding_only", "head_only", "full_without_bias", "base", "full",
    "gauge_base", "gauge_transformed_full", "gauge_blindly_copied_delta",
}


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    start = time.perf_counter()
    parent_path = ROOT / "out/audit_scan_ablation.py"
    partial_path = ROOT / "out/scan_ablation_and_gauge.json"
    if digest(parent_path) != PARENT_SCRIPT_SHA256 or digest(partial_path) != PARTIAL_SHA256:
        raise RuntimeError("The frozen script or preserved eight-control result changed")
    spec = importlib.util.spec_from_file_location("frozen_scan_control", parent_path)
    frozen = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(frozen)
    np = frozen.np

    previous = json.loads(partial_path.read_text())
    report = copy.deepcopy(previous)
    if set(report["variants"]) != EXPECTED_VARIANTS:
        raise RuntimeError("Continuation requires exactly the original eight completed controls")
    if not (report["official_matches_paper"] and report["independent_readout_matches_official"]
            and report["gauge"]["base_labels_identical"] and report["gauge"]["edited_labels_identical"]):
        raise RuntimeError("Prior replay or coordinate checks were not complete")

    official_path = Path(report["official_result"])
    if digest(official_path) != OFFICIAL_SHA256:
        raise RuntimeError("The completed official replay result changed")
    hf = ROOT / "out/scan/downloads/hf"
    instance = frozen.load_instance(hf / "weights/instances/ncc5c260f")
    new, old = frozen.test_rows(ROOT / "out/scan/downloads/scan", instance.private)
    splits = {"new": new, "old": old}
    patch_dir = official_path.parent / "replay/patch"
    patch = frozen.load_patch(patch_dir / frozen.DERIVED_PATCH)
    full = frozen.apply_patch(instance.params, patch, patch_dir,
                              frozen.session_limits(hf / f"records/sessions/{frozen.SESSION_ID}"),
                              instance.params_sha256).child
    if frozen.params_sha256(full) != frozen.CHILD_SHA256:
        raise RuntimeError("The reconstructed published edited model changed")
    width = instance.params["tok_emb.weight"].shape[1]
    perm = np.random.default_rng(20261229).permutation(width)
    if perm.tolist() != report["gauge"]["permutation"]:
        raise RuntimeError("The frozen coordinate permutation changed")
    gauge_base = frozen.residual_permutation(instance.params, perm)
    gauge_full = frozen.residual_permutation(full, perm)
    for name, params in (("gauge_base", gauge_base), ("gauge_transformed_full", gauge_full)):
        if frozen.params_sha256(params) != report["variants"][name]["params_sha256"]:
            raise RuntimeError(f"The reconstructed {name} changed")

    program_path = hf / f"records/sessions/{frozen.SESSION_ID}/final/centroid_meanrow_floor.py"
    if frozen.file_sha256(program_path) != frozen.PROGRAM_SHA256:
        raise RuntimeError("The published update program changed")
    program_spec = importlib.util.spec_from_file_location("reviewed_published_scan_program", program_path)
    program = importlib.util.module_from_spec(program_spec)
    program_spec.loader.exec_module(program)
    layout = json.loads((instance.instance_dir / "model_spec.json").read_text())
    layout.pop("model_id", None)
    experience, _ = frozen.scan_experience(instance)
    program_start = time.perf_counter()
    deltas = program.update({"params": gauge_base, "forward": instance.forward, "layout": layout}, experience)
    rerun = {k: (v.astype(np.float64) + deltas.get(k, 0.0)).astype(np.float32) for k, v in gauge_base.items()}
    report["gauge"]["program_wall_seconds"] = time.perf_counter() - program_start
    report["gauge"]["max_abs_reexecution_vs_transformed_full"] = max(
        float(np.max(np.abs(rerun[k] - gauge_full[k]))) for k in rerun
    )
    metrics, rerun_predictions = frozen.readout("gauge_reexecuted_program", rerun, instance.forward, splits)
    metrics["changed_vs_original_base"] = int(sum(np.count_nonzero(rerun[k] != instance.params[k]) for k in rerun))
    metrics["reference_base_sha256"] = frozen.params_sha256(gauge_base)
    metrics["changed_vs_reference_base"] = int(sum(np.count_nonzero(rerun[k] != gauge_base[k]) for k in rerun))
    report["variants"]["gauge_reexecuted_program"] = metrics

    # The first window saved metrics but not prediction arrays. Recover only the
    # reference arrays needed for the same equality comparison, preserving all
    # original control records and their measured timings.
    comparison_start = time.perf_counter()
    full_predictions = {
        name: frozen.seq_predictions(instance.forward, full, arrays["x"], arrays["y"], batch_size=256)
        for name, arrays in splits.items()
    }
    for name, arrays in splits.items():
        right = int(np.count_nonzero(frozen.rows_right(arrays["y"], full_predictions[name])))
        if right != report["variants"]["full"][name]["right"]:
            raise RuntimeError("Repeated reference prediction counts changed")
    report["gauge"]["reexecuted_labels_identical"] = all(
        np.array_equal(full_predictions[name], rerun_predictions[name]) for name in splits
    )
    report["gauge"]["reexecuted_changed_vs_gauge_base"] = metrics["changed_vs_reference_base"]
    report["gauge"]["reexecuted_params_identical_to_transformed_full"] = (
        metrics["params_sha256"] == report["variants"]["gauge_transformed_full"]["params_sha256"]
    )
    if any(report["variants"][name] != previous["variants"][name] for name in EXPECTED_VARIANTS):
        raise AssertionError("A completed control record was modified")
    usage = resource.getrusage(resource.RUSAGE_SELF)
    report["continuation"] = {
        "parent_script_sha256": PARENT_SCRIPT_SHA256,
        "preserved_partial_result_sha256": PARTIAL_SHA256,
        "official_result_sha256": OFFICIAL_SHA256,
        "completed_variant": "gauge_reexecuted_program",
        "previous_eight_records_unchanged": True,
        "reference_prediction_reread_seconds": time.perf_counter() - comparison_start,
        "wall_seconds": time.perf_counter() - start,
        "cpu_user_seconds": usage.ru_utime,
        "cpu_system_seconds": usage.ru_stime,
        "max_rss_kib": usage.ru_maxrss,
        "numpy_version": np.__version__,
        "scope": "Continuation of the original ninth variant; unchanged program, numerical operations, permutation, splits, and full-reference equality comparison.",
    }
    report["ablation_complete"] = True
    result_path = ROOT / "out/scan_ablation_and_gauge_completed.json"
    result_path.write_text(json.dumps(report, indent=2) + "\n")
    print(json.dumps({"ablation_complete": True, "gauge": report["gauge"],
                      "continuation": report["continuation"]}), flush=True)


if __name__ == "__main__":
    main()
