"""Frozen dense-versus-structured forward comparison; never update by fitting."""
import argparse
import gc
import hashlib
import json
from pathlib import Path
import statistics
import time

import numpy as np

from compile_weights import HERE, canonical, digest
from evaluate import PROTOCOL as DENSE_PROTOCOL, checked_json, fixture, read_tensor
from hybrid_model import load_hybrid, registered_tensor_storage
from rules import INPUT_NAMES, RULE_NAMES, scalar_reference
from runtime import DirectStemRuntime
from structured_model import load_structured

PROTOCOL = {
    "schema": "hepta.hcsn.structured-qualification-protocol.v1",
    "batch": 16, "steps": 16, "fixture_seed": 270127,
    "hidden_equivalence_atol": 2e-4, "state_equivalence_atol": 2e-5,
    "semantic_atol": DENSE_PROTOCOL["semantic_atol"],
    "rule_atol": 1e-4, "stream_atol": 2e-4, "state_region_atol": 2e-6,
    "warmups_per_model": 1, "timing_trials_per_model": 5,
    "timing_order": "alternating dense/structured then structured/dense",
    "claim_scope": "Frozen authored operator and fixture; no generic task, training or scale gain claim",
}


def qualify(parent, structured, patch, output, device, execution_mode="fully_factored"):
    import torch

    if execution_mode not in ("fully_factored", "fft_dense_out"):
        raise ValueError("Unknown structured execution mode")
    output = Path(output).resolve()
    if output.exists():
        raise FileExistsError(output)
    if any(Path(path).resolve() == output or Path(path).resolve() in output.parents
           for path in (parent, structured, patch)):
        raise ValueError("Qualification output must be outside immutable artifacts")
    if DENSE_PROTOCOL["fixture_seed"] != PROTOCOL["fixture_seed"]:
        raise ValueError("Imported fixture seed differs from the frozen protocol")
    torch.set_num_threads(4)
    torch.set_grad_enabled(False)
    if device == "cuda":
        torch.backends.cuda.matmul.allow_tf32 = False
    baseline_runtime = DirectStemRuntime(parent, device)
    dense = baseline_runtime.model
    hybrid = None
    if execution_mode == "fft_dense_out":
        candidate, manifest, hybrid = load_hybrid(parent, structured, device)
    else:
        candidate, manifest = load_structured(structured, device)
    if (manifest["parent_identity"] != baseline_runtime.identity
            or manifest["parent_manifest_sha256"] != digest(baseline_runtime.root / "manifest.json")
            or canonical(manifest["config"]) != canonical(baseline_runtime.manifest["config"])):
        raise ValueError("Structured factors belong to another dense parent")
    values = fixture(PROTOCOL["batch"], PROTOCOL["steps"])
    inputs = torch.from_numpy(values).to(device)
    expected = scalar_reference(values)

    def sync():
        if device == "cuda":
            torch.cuda.synchronize()

    def array(value):
        return value.detach().cpu().numpy()

    def error(left, right):
        if tuple(left.shape) != tuple(right.shape):
            raise ValueError("Compared forward tensors must have exactly the same shape")
        return float(np.max(np.abs(array(left) - array(right))))

    with torch.inference_mode():
        original, fast = dense(inputs), candidate(inputs)
        hidden_error = error(original["hidden"], fast["hidden"])
        rule_difference = error(original["heads"]["rules"], fast["heads"]["rules"])
        rule_error = float(np.max(np.abs(array(fast["heads"]["rules"]) - expected)))
        semantic_error = error(fast["hidden"] @ dense.input_projection.weight, inputs)
        if (len(original["state"]) != len(fast["state"])
                or any(len(pair) != 2 for result in (original, fast) for pair in result["state"])):
            raise ValueError("Compared state inventories differ")
        state_error = max(error(a, b) for x, y in zip(original["state"], fast["state"]) for a, b in zip(x, y))
        states = [array(part) for pair in fast["state"] for part in pair]
        minimum, maximum = min(float(x.min()) for x in states), max(float(x.max()) for x in states)
        alternate_state = [(torch.zeros((16, dense.config.width), device=device),
                            torch.zeros((16, dense.config.width), device=device)) for _ in dense.blocks]
        alternate_dense = dense(inputs, state=alternate_state)
        alternate_fast = candidate(inputs, state=alternate_state)
        alternate_error = error(alternate_dense["hidden"], alternate_fast["hidden"])
        alternate_rule_error = float(np.max(np.abs(array(alternate_fast["heads"]["rules"]) - expected)))
        alternate_semantic_error = error(alternate_fast["hidden"] @ dense.input_projection.weight, inputs)
        small = candidate(inputs[:2])
        stream, current = [], None
        for i in range(inputs.shape[1]):
            item = candidate(inputs[:2, i:i+1], state=current)
            current = item["state"]
            stream.append(item["hidden"])
        stream_error = error(torch.cat(stream, dim=1), small["hidden"])
        patch_root = Path(patch).resolve()
        patch_manifest = checked_json(patch_root / "manifest.json")
        parent_tensors = {row["name"]: row for row in baseline_runtime.manifest["tensors"]}
        targets = ["continuation_value", "chosen_ndu_score", "bellman_residual"]
        if any(type(patch_manifest[key]) not in (int, float) or not np.isfinite(patch_manifest[key])
               for key in ("source_gamma", "gamma", "delta_gamma")):
            raise ValueError("Patch discount fields must be finite numeric scalars")
        if (patch_manifest["schema"] != "hepta.hcsn.direct-discount-patch.v1"
                or patch_manifest["base_identity"] != baseline_runtime.identity
                or patch_manifest["parent_manifest_sha256"] != manifest["parent_manifest_sha256"]
                or patch_manifest["parent_head_sha256"] != parent_tensors["heads.rules.weight"]["sha256"]
                or patch_manifest["semantic_basis_sha256"] != parent_tensors["input_projection.weight"]["sha256"]
                or canonical(patch_manifest["head_shape"]) != canonical(list(candidate.heads["rules"].weight.shape))
                or patch_manifest["dtype"] != "float32" or patch_manifest["source_gamma"] != .95
                or not 0 <= patch_manifest["gamma"] <= 1 or abs(patch_manifest["delta_gamma"]) < 1e-6
                or abs(patch_manifest["gamma"] - .95 - patch_manifest["delta_gamma"]) > 1e-12
                or patch_manifest["target_rule_names"] != targets
                or patch_manifest["protected_semantic_axes"] != [name for name in INPUT_NAMES if name != "next_value"]
                or patch_manifest["cpu_only"] is not True or patch_manifest["production_adoption"] is not False
                or any(type(patch_manifest[key]) is not int or patch_manifest[key] != 0
                       for key in ("optimizer_steps", "gpu_weight_updates", "body_mutations"))):
            raise ValueError("Edit patch belongs to another model or unsupported editing profile")
        patch_sources = {"edit_rules.py": HERE / "edit_rules.py", "rules.py": HERE / "rules.py",
            "anchored_edit.py": HERE.parent / "rsi_stem_20261227/anchored_edit_candidate/anchored_edit.py"}
        if patch_manifest["source_hashes"] != {name: digest(path) for name, path in patch_sources.items()}:
            raise ValueError("Edit patch source identities differ")
        head = candidate.heads["rules"].weight.clone()
        new_head = read_tensor(patch_root, {"path": patch_manifest["head_path"],
            "shape": patch_manifest["head_shape"], "sha256": patch_manifest["new_head_sha256"]})
        if new_head.shape != tuple(head.shape):
            raise ValueError("Edit head shape must match exactly; broadcasting is unsupported")
        changed = int(np.count_nonzero(new_head != array(head)))
        if type(patch_manifest["changed_head_elements"]) is not int or changed != patch_manifest["changed_head_elements"]:
            raise ValueError("Actual changed head count differs from the CPU receipt")
        candidate.heads["rules"].weight.copy_(torch.from_numpy(new_head))
        try:
            edited = array(candidate(inputs)["heads"]["rules"])
        finally:
            candidate.heads["rules"].weight.copy_(head)
        target = expected.copy()
        for name in targets:
            target[..., RULE_NAMES.index(name)] += patch_manifest["delta_gamma"] * values[..., 3]
        edit_error = float(np.max(np.abs(edited - target)))
        rollback_error = error(candidate(inputs)["heads"]["rules"], fast["heads"]["rules"])
        models = {"dense": dense, "structured": candidate}
        for _ in range(PROTOCOL["warmups_per_model"]):
            for model in models.values():
                model(inputs)
        sync()
        timings = {key: [] for key in models}
        for trial in range(PROTOCOL["timing_trials_per_model"]):
            order = ("dense", "structured") if trial % 2 == 0 else ("structured", "dense")
            for name in order:
                sync()
                start = time.perf_counter()
                result = models[name](inputs)
                sync()
                timings[name].append(time.perf_counter() - start)
                del result
        median = {name: statistics.median(times) for name, times in timings.items()}
    checks = {
        "full_hidden_equivalence": hidden_error <= PROTOCOL["hidden_equivalence_atol"],
        "alternate_state_hidden_equivalence": alternate_error <= PROTOCOL["hidden_equivalence_atol"],
        "all_final_states_equivalent": state_error <= PROTOCOL["state_equivalence_atol"],
        "known_rules": rule_error <= PROTOCOL["rule_atol"],
        "known_rules_alternate_state": alternate_rule_error <= PROTOCOL["rule_atol"],
        "all_32_semantic_coordinates": semantic_error <= PROTOCOL["semantic_atol"],
        "all_32_semantic_coordinates_alternate_state": alternate_semantic_error <= PROTOCOL["semantic_atol"],
        "streaming_equivalence": stream_error <= PROTOCOL["stream_atol"],
        "state_region": minimum >= -PROTOCOL["state_region_atol"] and maximum <= 1 + PROTOCOL["state_region_atol"],
        "existing_cpu_edit_valid": edit_error <= PROTOCOL["rule_atol"],
        "exact_edit_rollback": rollback_error == 0,
        "no_gradients": all(not x.requires_grad for m in models.values() for x in m.parameters()),
    }
    report = {
        "schema": "hepta.hcsn.structured-qualification.v1", "protocol": PROTOCOL,
        "execution_mode": execution_mode,
        "candidate_execution_identity": hybrid["identity"] if hybrid is not None else manifest["identity"],
        "preset": manifest["preset"], "parent_identity": baseline_runtime.identity,
        "structured_identity": manifest["identity"], "factor_sha256": manifest["factor_sha256"],
        "parent_manifest_sha256": manifest["parent_manifest_sha256"],
        "edit_patch_identity": patch_manifest["identity"], "edited_head_scalars": changed,
        "fixture_sha256": hashlib.sha256(values.tobytes()).hexdigest(),
        "parent_stored_parameters": manifest["parent_stored_parameters"],
        "base_factor_stored_float32_scalars": manifest["stored_float32_scalars"],
        "base_factor_payload_bytes": manifest["factor_payload_bytes"],
        "base_factor_file_bytes": manifest["factor_file_bytes"],
        "hybrid_provenance": hybrid,
        "actual_active_registered_tensors": {"dense": registered_tensor_storage(dense),
                                             "candidate": registered_tensor_storage(candidate)},
        "storage_interpretation": "Base factor counts exclude referenced dense out tensors in fft_dense_out mode; hybrid_provenance records their complete additional inventory and bytes.",
        "hidden_max_abs_difference": hidden_error, "alternate_hidden_max_abs_difference": alternate_error,
        "rule_dense_max_abs_difference": rule_difference, "rule_max_abs_error": rule_error,
        "semantic_32_max_abs_error": semantic_error,
        "alternate_semantic_32_max_abs_error": alternate_semantic_error,
        "final_state_max_abs_difference": state_error, "stream_max_abs_difference": stream_error,
        "alternate_state_rule_error": alternate_rule_error, "state_min": minimum, "state_max": maximum,
        "edit_max_abs_error": edit_error, "rollback_output_error": rollback_error,
        "timings_seconds": timings, "median_seconds": median,
        "dense_over_structured_median_ratio": median["dense"] / median["structured"],
        "timing_scope": "Same process/device/input, warmed and alternating; five trials, not a broad throughput benchmark",
        "checks": checks, "all_checks_passed": all(checks.values()),
        "device": device, "device_name": torch.cuda.get_device_name() if device == "cuda" else "cpu",
        "torch_version": torch.__version__, "gpu_weight_optimization_steps": 0,
        "construction_device": "cpu", "evaluation_only": True,
        "source_hashes": {name: digest(HERE / name) for name in
                          ("compile_structured.py", "structured_model.py", "qualify_structured.py", "hybrid_model.py",
                           "evaluate.py", "runtime.py", "rules.py")},
    }
    if execution_mode == "fully_factored":
        # Preserve the old mode's report fields; hybrid accounting uses explicit base/extra labels.
        report["structured_stored_float32_scalars"] = manifest["stored_float32_scalars"]
        report["structured_factor_payload_bytes"] = manifest["factor_payload_bytes"]
    output.parent.mkdir(parents=True, exist_ok=True)
    with output.open("x") as stream:
        stream.write(json.dumps(report, indent=2, allow_nan=False) + "\n")
    print(json.dumps(report, indent=2, allow_nan=False))
    del baseline_runtime, dense, candidate
    gc.collect()
    if not report["all_checks_passed"]:
        raise AssertionError("Structured execution failed the frozen qualification")
    return report


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--parent", required=True)
    parser.add_argument("--structured", required=True)
    parser.add_argument("--patch", required=True)
    parser.add_argument("--output", required=True)
    parser.add_argument("--device", choices=("cpu", "cuda"), default="cuda")
    parser.add_argument("--execution-mode", choices=("fully_factored", "fft_dense_out"),
                        default="fully_factored")
    args = parser.parse_args()
    qualify(args.parent, args.structured, args.patch, args.output, args.device, args.execution_mode)
