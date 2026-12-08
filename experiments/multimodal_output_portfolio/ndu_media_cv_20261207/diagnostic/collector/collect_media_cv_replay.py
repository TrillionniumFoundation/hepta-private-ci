"""Independent full-population collector for the frozen fffcae CV replay.

This program loads saved CPU tensors and performs matrix arithmetic only. It
never imports experiment model code, constructs a model, calls forward/backward,
executes an episode, or creates an optimizer. A missing/failed member rejects
the complete collection; no successful subset receives a dispersion report.

The two adjacent review_*.py modules supply already independently reviewed
stdlib Gram arithmetic. They must be copied alongside this file.
"""

import argparse
import csv
import hashlib
import json
import math
from pathlib import Path
import platform
import time
import traceback

from review_sampled_ndu_frozen_gradients import (
    ANALYSIS_PIN, DECLARATION_PIN, GROUPS, N, REGISTRY_PIN, SOURCE_PIN,
    compare_summary, distribution, linear_block, matrix_checks, moments,
)


CV_SOURCE = "fffcae7b6ed47631e2c434e3da9b55069cc522b5592cc15d6706a8951b49f78d"
CV_PROTOCOL = "e8e1667e49d6646a48e93af04723f7eee3cb6f42c75903a8ffca0c7327261979"
CV_MODULE = "experiments/multimodal_output_portfolio/joint_hepta_20261029/sampled_service_media_cv_v4.py"
EXECUTION_SCHEMA = "hepta.sampled-service-media-cv.execution.v4"
SNAPSHOT_SCHEMA = "hepta.sampled-service-media-cv.posthoc-replay.v4"
INPUT_SCHEMA = "hepta.independent-media-cv-collection-input.v1"
OUTPUT_SCHEMA = "hepta.independent-complete-media-cv-replay-analysis.v1"
ESTIMATORS = ("text_rb", "media_cv", "anchor")
OLD_ESTIMATORS = ("score", "text_rb", "anchor")
MODEL_IDS = {f"{family}-{seed}-32--initial" for family in ("hepta", "ordinary") for seed in (17, 29)} | {
    f"{family}-{seed}-32--r{replicate}--{arm}" for family in ("hepta", "ordinary") for seed in (17, 29)
    for replicate in (2026120701, 2026120702)
    for arm in ("joint_score_anchor", "joint_text_rb_anchor", "anchor_only", "actor_risk_text_rb_anchor")}


def require(condition, message):
    if not condition:
        raise ValueError(message)


def sha(path):
    result = hashlib.sha256()
    with Path(path).open("rb") as file:
        for block in iter(lambda: file.read(1024 * 1024), b""):
            result.update(block)
    return result.hexdigest()


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False)


def identity(value):
    return hashlib.sha256(canonical(value).encode()).hexdigest()


def read_json(path, pin=None):
    path = Path(path)
    require(path.is_file() and not path.is_symlink(), "A declared regular JSON input is absent or a symlink: " + str(path))
    if pin is not None:
        require(sha(path) == pin, "A pinned JSON input changed: " + str(path))
    return json.loads(path.read_text())


def safe_child(root, relative):
    path = Path(relative)
    require(type(relative) is str and not path.is_absolute() and relative
            and ".." not in path.parts and path.as_posix() == relative,
            "A file inventory entry is not a canonical relative path")
    result = Path(root) / path
    require(result.resolve().is_relative_to(Path(root).resolve()) and not result.is_symlink(),
            "A declared inventory member escapes its root or is a symlink")
    return result


def near(left, right, message, *, rtol=1e-10, atol=1e-9):
    require(type(left) in (int, float) and type(right) in (int, float)
            and math.isfinite(left) and math.isfinite(right)
            and abs(left - right) <= atol + rtol * max(abs(left), abs(right)), message)


def inventory(root, pin, final_name):
    root = Path(root)
    value = read_json(root / "ALL_FILES.json", pin)
    require(value.get("before_final_result") is True and type(value.get("files")) is dict,
            "Unknown sealed pre-result file inventory")
    require(final_name not in value["files"] and "ALL_FILES.json" not in value["files"],
            "A pre-result inventory incorrectly contains its final receipt")
    observed = {path.relative_to(root).as_posix() for path in root.rglob("*") if path.is_file()}
    require(observed == set(value["files"]) | {"ALL_FILES.json", final_name},
            "A completed output has missing or unsealed extra files: " + str(root))
    total = 0
    for name, entry in value["files"].items():
        path = safe_child(root, name)
        require(path.is_file() and path.stat().st_size == entry["bytes"] and sha(path) == entry["sha256"],
                "A sealed original CV output file changed: " + str(path))
        total += entry["bytes"]
    return {"declared_files": len(value["files"]), "declared_bytes": total, "all_files_sha256": pin}


def expected_cases(model_id, batch):
    def seed(*parts):
        value = {"schema": "hepta.sampled-service-training-pilot-plan.v3",
                 "namespace": "closure-v3-sampled-training-20261207", "key": parts}
        return int(identity(value)[:15], 16)
    return [{"snapshot_id": model_id, "batch": batch, "position": position,
             "source_id": seed("GRADIENT", batch, budget, "source") % 64,
             "budget": budget, "seed": seed("GRADIENT", batch, budget, "runtime"),
             "namespace": "closure-v3-sampled-training-20261207-gradient",
             "role": "GRADIENT", "qualification": False}
            for position, budget in enumerate((65, 90, 115, 140, 190))]


def expected_baseline(history):
    history_pin = hashlib.sha256(json.dumps(history, sort_keys=True, allow_nan=False).encode()).hexdigest()
    return {"schema": "hepta.v3.predictable-residual-baseline", "update": history["completed_updates"],
            "expected_episodes": 5, "prior_updates": history["completed_updates"],
            "prior_episodes": history["completed_episodes"], "mean": history["mean"],
            "strength": history["strength"], "history_sha256": history_pin,
            "information_scope": "completed_prior_batches_only; frozen_before_current_requests"}


def verify_source(path):
    manifest = read_json(path, CV_SOURCE)
    require(len(manifest["files"]) == 101 and manifest["inherited_b950_source_sha256"] == SOURCE_PIN
            and manifest["inherited_declared_files_unchanged"] == 95
            and manifest["protocol_canonical_sha256"] == CV_PROTOCOL,
            "The new source no longer contains the original 95 byte-exact files")
    for name, pin in manifest["files"].items():
        require(sha(safe_child(Path(path).parent, name)) == pin, "A sealed scientific source file changed")
    return manifest


def verified_qualification(descriptor):
    path = Path(descriptor["path"])
    value = read_json(path, descriptor["sha256"])
    tests = value["tests"]
    require(value["schema"] == EXECUTION_SCHEMA + ".qualified" and value["status"] == "qualified"
            and value["source_sha256"] == CV_SOURCE and value["protocol_sha256"] == CV_PROTOCOL
            and value["actual_requests"] == 30 and value["actual_media_files"] == 120
            and value["actual_four_modal_sha_verified"] is True
            and value["actual_raw_core_grams_reconstructed"] is True
            and value["optimizer_updates"] == 0 and value["formal_original_population_consumed"] is False
            and tests["loaded"] == tests["run"] == 5
            and tests["errors"] == tests["failures"] == tests["skipped"] == 0 and tests["success"] is True,
            "The source/runtime CV qualification is incomplete")
    ancestors = value["actual_ancestors"]
    require(len(ancestors) == 4 and [row["ancestor"] for row in ancestors]
            == ["hepta-17-32", "ordinary-17-32", "hepta-29-32", "ordinary-29-32"]
            and all(row["requests"] == 6 and row["model_unchanged"] is True
                    and row["core_gram_reconstructed"] is True for row in ancestors),
            "The real four-ancestor qualification population differs")
    coverage = inventory(path.parent, value["all_files_sha256"], path.name)
    plan = read_json(path.parent / "PLAN.json")
    require(plan["source_sha256"] == CV_SOURCE and plan["protocol_sha256"] == CV_PROTOCOL
            and identity(plan["protocol"]) == CV_PROTOCOL and plan["runtime"] == value["runtime"]
            and plan["mode"] == "qualification", "Qualification source/runtime/plan mismatch")
    for row in ancestors:
        root = path.parent / "ancestors" / row["ancestor"]
        require(sha(root / "GRADIENTS.json") == row["gradient_receipt_sha256"]
                and sha(root / "GRAM.json") == row["gram_sha256"]
                and sha(root / "RAW_CORE_GRADIENTS.pt") == row["raw_core_sha256"],
                "A qualification ancestor result is not bound to its actual files")
    return value, coverage


def remap_summary(summary):
    return {("text_rb" if key == "score" else "media_cv" if key == "text_rb" else key): value
            for key, value in summary.items()}


def remap_extras(extras):
    aliases = {"text_rb_to_score_dispersion_ratio": "media_cv_to_text_rb_dispersion_ratio"}
    result = {}
    for key, value in extras.items():
        if key in aliases:
            new = aliases[key]
        elif key.startswith("score_"):
            new = "text_rb_" + key[len("score_"):]
        elif key.startswith("text_rb_"):
            new = "media_cv_" + key[len("text_rb_"):]
        else:
            new = key
        result[new] = value
    return result


def discrepancy_summary(values):
    require(values and all(math.isfinite(value) for value in values), "Missing/nonfinite canonical-proxy residuals")
    return {"signed": distribution(values), "absolute": distribution(abs(value) for value in values),
            "mean": math.fsum(values) / len(values),
            "rms": math.sqrt(math.fsum(value * value for value in values) / len(values))}


def checked_norm_report(gram, objective):
    weight = 0. if objective == "risk_only_primary" else .05
    left = linear_block(gram, (1., 0., weight), (1., 0., weight))
    right = linear_block(gram, (0., 1., weight), (0., 1., weight))
    cross = linear_block(gram, (1., 0., weight), (0., 1., weight))
    computed, extras = moments(left, right, cross)
    per_batch = {}
    for name, block in (("text_rb", left), ("media_cv", right)):
        norms = [math.sqrt(max(0., block[i][i])) for i in range(N)]
        per_batch[name] = {"norms": norms, "strictly_above_registered_5": sum(value > 5. for value in norms),
                           "fraction_strictly_above_registered_5": sum(value > 5. for value in norms) / N,
                           "exact_zero": sum(value == 0. for value in norms), "descriptives": distribution(norms)}
    return remap_summary(computed), remap_extras(extras), per_batch, computed


def compare_matrices(left, right, message):
    require(len(left) == len(right) and all(len(a) == len(b) for a, b in zip(left, right, strict=True)), message)
    maximum = 0.
    exact = True
    for a, b in zip(left, right, strict=True):
        for x, y in zip(a, b, strict=True):
            near(x, y, message)
            maximum = max(maximum, abs(x - y))
            exact = exact and x == y
    return {"maximum_absolute_difference": maximum, "all_exported_numbers_equal": exact,
            "relative_tolerance": 1e-10, "absolute_tolerance": 1e-9}


def old_reference_submatrix(matrix):
    indices = list(range(N, 3 * N))
    return [[matrix[i][j] for j in indices] for i in indices]


def new_reference_submatrix(matrix):
    indices = list(range(N)) + list(range(2 * N, 3 * N))
    return [[matrix[i][j] for j in indices] for i in indices]


def check_statistical_batch(receipt, previous, baseline, rows, trajectories, module_pin):
    require(receipt["schema"] == SNAPSHOT_SCHEMA + ".batch"
            and receipt["reference_statistics"] == previous["statistics"]["text_rb"]
            and receipt["reference_text_rb_and_anchor_core_bitwise_equal"] is True
            and receipt["coefficient_frozen_before_comparison"] == 1.
            and receipt["backward_count"] == 3 and receipt["gradient_clipping"] is False
            and receipt["optimizer_steps"] == receipt["new_scientific_requests"] == 0,
            "CV batch replaced its reference target or execution profile")
    current, reference = receipt["control_variate_statistics"], receipt["reference_statistics"]
    require(current["schema"] == "hepta.sampled.delivered-service.raw-emission-control-variate.v4"
            and current["estimator"] == "text_rb_raw_media_cv" and current["gamma"] == 2.
            and current["episodes"] == 5 and current["coefficient"] == 1. and current["anchor_weight"] == 0.
            and current["objective"] == "same_ideal_registered_fault_free_service_return_entropic_moment"
            and current["historical_baseline"] == reference["historical_baseline"] == baseline
            and current["prefix_score_coefficient"] == "canonical_text_RB_risk_minus_frozen_prior_baseline"
            and current["media_score_coefficient"] == "canonical_risk_minus_lambda_fixed_proxy_minus_(1-lambda)_prior_baseline"
            and current["proxy_is_not_substituted_for_actual_objective"] is True
            and current["actual_full_net_replaced"] is False and current["new_scientific_episodes"] == 0
            and current["counterfactual_files_written"] == 0 and current["first_order_only"] is True
            and current["finite_precision_exactness_or_variance_dominance_claimed"] is False
            and current["source_sha256"] == module_pin
            and current["offline_counterfactual_utility_constants"] == reference["offline_counterfactual_utility_constants"],
            "A CV receipt changed the frozen canonical objective, coefficient, or baseline")
    risks, proxies, residuals, checks = (current[key] for key in (
        "canonical_text_rb_risks", "smooth_proxy_values", "canonical_minus_proxy_values", "emission_identity_checks"))
    require(all(len(items) == 5 for items in (risks, proxies, residuals, checks))
            and all(math.isfinite(value) for items in (risks, proxies, residuals) for value in items),
            "A canonical/proxy sample was filtered or is nonfinite")
    service = [row["service_only_return"] for row in rows]
    require(current["actual_service_returns"] == reference["actual_service_returns"] == service
            and all(-1.019 <= value <= 1. for value in service), "The actual delivered service return changed")
    ce = -math.log(math.fsum(math.exp(-2 * value) for value in service) / 5) / 2
    near(current["actual_service_ce"], ce, "Canonical actual CE arithmetic differs", atol=1e-12, rtol=1e-12)
    near(current["actual_service_ce"], reference["actual_service_ce"], "Reference CE differs", atol=1e-12, rtol=1e-12)
    mean = math.fsum(risks) / 5
    near(mean, current["current_risk_population_mean_for_next_update_only"], "CV risk mean differs", atol=1e-12, rtol=1e-12)
    near(mean, reference["current_risk_population_mean_for_next_update_only"], "Canonical reference risk mean differs", atol=1e-12, rtol=1e-12)
    # The old risk-only loss did not compute an anchor scalar: at weight zero
    # it deliberately recorded 0.0. The new CV loss always computes this
    # extra diagnostic. There is no old independent scalar to compare with.
    # Genuine anchor gradient identity is still checked below on raw core
    # tensors/None and every group's reference/anchor Gram submatrix.
    anchor_diagnostic = current["mean_actual_anchor_objective"]
    require(reference["anchor_weight"] == 0. and reference["mean_actual_anchor_objective"] == 0.
            and type(anchor_diagnostic) in (int, float) and math.isfinite(anchor_diagnostic)
            and anchor_diagnostic >= 0.,
            "Old uncomputed-anchor placeholder or new source-bound anchor diagnostic is invalid")
    offsets = []
    for risk, proxy, residual, check, trajectory in zip(risks, proxies, residuals, checks, trajectories, strict=True):
        near(residual, risk - proxy, "Canonical-minus-proxy residual arithmetic differs", atol=1e-15, rtol=1e-12)
        delta = check["original_linked_minus_fixed_proxy"]
        require(math.isfinite(delta) and abs(delta) <= 1e-12
                and check["fixed_and_pathwise_values_equal"] is True
                and check["predeclared_scalar_proxy_discrepancy_bound"] == 1e-12
                and check["linked_derivative_preserved_with_fixed_forward_value"] is True
                and check["emitted_sample_sha256"] == trajectory["emitted_sample_sha256"]
                and check["final_rng_sha256"] == trajectory["final_rng_sha256"]["emission"],
                "The original sampled emission/RNG or fixed scalar numerical bound changed")
        offsets.append(delta)
    return {"canonical": risks, "proxy": proxies, "residual": residuals, "proxy_transport_offset": offsets,
            "reference_media_score_coefficient": [risk - baseline["mean"] for risk in risks],
            "new_source_bound_anchor_scalar_diagnostic": anchor_diagnostic,
            "old_risk_only_anchor_scalar_was_uncomputed_zero_placeholder": True,
            "anchor_scalar_independently_compared_with_old_value": False}


def collect_snapshot(torch, directory, entry, location, original_model, registry_root, source_manifest, runtime):
    name = entry["model_id"]
    original = Path(location["directory"])
    old_result = read_json(original / "RESULTS.json", location["result_sha256"])
    old_plan = read_json(original / "PLAN.json", location["plan_sha256"])
    plan = read_json(directory / "PLAN.json")
    result = read_json(directory / "RESULTS.json")
    cases = [expected_cases(name, index) for index in range(N)]
    baseline = expected_baseline(entry["history"])
    base_runtime = {key: runtime[key] for key in ("device", "dtype", "numpy", "python", "threads", "torch")}
    require(plan["schema"] == result["schema"] == SNAPSHOT_SCHEMA and plan["model"] == old_plan["model"] == entry
            and plan["cases"] == old_plan["cases"] == cases
            and plan["baseline"] == old_plan["baseline"] == old_result["baseline"] == original_model["baseline"] == baseline
            and plan["registry_sha256"] == REGISTRY_PIN and plan["runtime"] == base_runtime
            and plan["original_result_sha256"] == result["original_result_sha256"] == location["result_sha256"]
            and plan["original_plan_sha256"] == location["plan_sha256"]
            and Path(plan["original_directory"]).resolve() == original.resolve()
            and plan["coefficient"] == 1. and plan["posthoc_new_estimator_declaration"] is True
            and plan["new_scientific_requests"] == 0 and plan["parameter_groups"] == old_plan["parameter_groups"],
            "A snapshot changed its exact model, original batch law, history, or runtime")
    require(result["status"] == "complete" and result["model_id"] == name
            and result["posthoc_comparison"] is True and result["complete_batches"] == N
            and result["replayed_original_requests"] == 80
            and result["new_scientific_requests"] == result["optimizer_updates"] == 0
            and result["gradient_clipping"] is False and result["model_unchanged"] is True
            and result["all_original_text_rb_and_anchor_core_gradients_bitwise_equal"] is True
            and result["same_objective_in_ideal_law_not_variance_dominance_proof"] is True
            and result["plan_sha256"] == sha(directory / "PLAN.json")
            and len(result["rows"]) == N,
            "A CV snapshot is partial/failed or changed its replay scope")
    require(old_result["status"] == "complete" and old_result["model_id"] == name
            and old_result["qualification"] is False and old_result["planned_batches"] == old_result["complete_batches"] == N
            and all(old_result[key] == 80 for key in ("planned_requests", "attempted_requests", "returned_requests", "sealed_rows"))
            and old_result["model_unchanged"] is True and old_result["history_unchanged"] is True
            and old_result["optimizer_updates"] == 0 and old_result["gradient_clipping"] is False
            and len(old_result["batches"]) == N, "The original b950 snapshot was incomplete")
    grams = read_json(directory / "GRAM.json", result["gram_sha256"])
    old_grams = read_json(original / "GRAM.json", old_result["gram_sha256"])
    require(old_grams == original_model["gram"] and original_model["model"] == entry
            and set(grams) == set(old_grams) == set(GROUPS), "Original source-bound gradient analysis changed")
    packet_path = safe_child(registry_root, entry["packet"])
    require(sha(packet_path) == entry["packet_sha256"], "The frozen model packet bytes changed")
    packet = torch.load(packet_path, map_location="cpu", weights_only=True)
    partition = plan["parameter_groups"]
    require(set(partition) == set(GROUPS), "The complete parameter partition changed")
    all_names = [parameter for group in GROUPS for parameter in partition[group]]
    require(len(all_names) == len(set(all_names)) and all(parameter in packet["model"] for parameter in all_names),
            "A diagnostic parameter was missing or repeated")
    for group, count in GROUPS.items():
        require(sum(packet["model"][parameter].numel() for parameter in partition[group]) == count,
                "The registered scalar parameter count changed")
    core_names = partition["core"]
    require(len(core_names) == 17 and all(parameter.startswith("core.") for parameter in core_names),
            "Core tensor coordinate inventory changed")
    raw_vectors = {estimator: [] for estimator in ESTIMATORS}
    batches, checked_norms = [], []
    proxy_samples = {key: [] for key in ("canonical", "proxy", "residual", "proxy_transport_offset", "reference_media_score_coefficient")}
    for index in range(N):
        old, new = original / f"batch-{index:03d}", directory / f"batch-{index:03d}"
        batch_binding = result["rows"][index]
        require(batch_binding["batch"] == index and batch_binding["replayed_requests"] == 5, "A replay batch is missing or reordered")
        old_rows = read_json(old / "ROWS.json", batch_binding["original_rows_sha256"])
        previous = read_json(old / "GRADIENTS.json", batch_binding["original_gradient_receipt_sha256"])
        receipt = read_json(new / "GRADIENTS.json", batch_binding["new_gradient_receipt_sha256"])
        require(read_json(old / "CASES.json") == cases[index] and read_json(old / "BASELINE.json") == baseline
                and old_result["batches"][index] == {"batch": index, "status": "complete", "returned": 5, "receipt": previous}
                and len(old_rows) == 5, "Original batch cases, baseline, or result receipt changed")
        trajectories = []
        for case, row in zip(cases[index], old_rows, strict=True):
            require(row["case"] == case and row["case_id"] == identity(case) and row["failure"] is None,
                    "An original request was missing, replaced, or filtered after failure")
            episode = old / f"episode-{case['position']:02d}"
            trajectory = read_json(episode / "TRAJECTORY.json", row["trajectory_sha256"])
            closure = read_json(episode / "AUDIT_CLOSE.json", row["audit_close_sha256"])
            require(trajectory["learning_baseline_receipt"] == baseline
                    and trajectory["service_only_return"] == row["service_only_return"]
                    and closure["net_with_audit_close"] == row["net_with_audit_close"],
                    "Original actual return/baseline or cost closure changed")
            trajectories.append(trajectory)
        samples = check_statistical_batch(receipt, previous, baseline, old_rows, trajectories, source_manifest["files"][CV_MODULE])
        for key in proxy_samples:
            proxy_samples[key].extend(samples[key])
        new_path, old_path = new / "RAW_CORE_GRADIENTS.pt", old / "RAW_CORE_GRADIENTS.pt"
        require(sha(new_path) == receipt["raw_core_gradients_sha256"]
                and sha(old_path) == receipt["original_raw_core_gradients_sha256"] == previous["raw_core_gradients_sha256"],
                "A retained raw gradient tensor file changed")
        raw = torch.load(new_path, weights_only=True, map_location="cpu")
        old_raw = torch.load(old_path, weights_only=True, map_location="cpu")
        require(set(raw) == set(ESTIMATORS) and set(old_raw) == set(OLD_ESTIMATORS)
                and all(set(raw[e]) == set(core_names) for e in ESTIMATORS)
                and all(set(old_raw[e]) == set(core_names) for e in OLD_ESTIMATORS),
                "Raw core estimator or parameter population changed")
        for estimator in ("text_rb", "anchor"):
            require(receipt["unused_parameter_names"][estimator] == previous["unused_parameter_names"][estimator],
                    "Reference whole-parameter None semantics changed")
            for parameter in core_names:
                left, right = old_raw[estimator][parameter], raw[estimator][parameter]
                require((left is None) == (right is None)
                        and (left is None or torch.equal(left, right)),
                        "Reference raw core tensor or None pattern changed: " + parameter)
        require(set(receipt["raw_group_l2"]) == set(receipt["unused_parameter_names"]) == set(ESTIMATORS),
                "Missing estimator gradient bookkeeping")
        for estimator in ESTIMATORS:
            unused = receipt["unused_parameter_names"][estimator]
            require(len(unused) == len(set(unused)) and set(unused).issubset(all_names)
                    and set(receipt["raw_group_l2"][estimator]) == set(GROUPS), "Unknown or repeated unused parameters")
            vector = []
            for parameter in core_names:
                value, template = raw[estimator][parameter], packet["model"][parameter]
                require((value is None) == (parameter in unused), "Raw core None marker disagrees with its receipt")
                if value is None:
                    value = torch.zeros_like(template)
                require(type(value) is torch.Tensor and value.shape == template.shape and value.dtype == template.dtype
                        and value.dtype == torch.float64 and value.device.type == "cpu" and bool(torch.isfinite(value).all()),
                        "A raw core tensor shape/dtype/domain differs")
                vector.append(value.reshape(-1))
            raw_vectors[estimator].append(torch.cat(vector))
        checked_norms.append(receipt["raw_group_l2"])
        batches.append({"batch": index, "original_rows_sha256": batch_binding["original_rows_sha256"],
                        "original_gradient_receipt_sha256": batch_binding["original_gradient_receipt_sha256"],
                        "new_gradient_receipt_sha256": batch_binding["new_gradient_receipt_sha256"],
                        "original_raw_core_gradients_sha256": receipt["original_raw_core_gradients_sha256"],
                        "new_raw_core_gradients_sha256": receipt["raw_core_gradients_sha256"],
                        "original_text_rb_and_anchor_tensor_and_None_identity_verified": True,
                        "unused_parameter_names": receipt["unused_parameter_names"], "proxy_values": samples})
    matrix = torch.stack([vector for estimator in ESTIMATORS for vector in raw_vectors[estimator]])
    reconstructed = (matrix @ matrix.T).tolist()
    core_check = compare_matrices(reconstructed, grams["core"]["complete_three_estimator_gram"],
                                  "New core Gram differs from independently retained raw tensors")
    matrices, bindings, errors = {}, {}, []
    for group, count in GROUPS.items():
        item = grams[group]
        require(item["parameter_count"] == count and item["batch_count"] == N
                and item["gram_order"] == [f"{estimator}:{i}" for estimator in ESTIMATORS for i in range(N)]
                and item["finite_empirical_dispersion_not_iid_variance_guarantee"] is True,
                "New complete Gram dimensions/labels/counts changed")
        matrices[group] = item["complete_three_estimator_gram"]
        matrix_checks(matrices[group])
        bindings[group] = compare_matrices(new_reference_submatrix(matrices[group]),
                                           old_reference_submatrix(old_grams[group]["complete_three_estimator_gram"]),
                                           "Reference/anchor Gram blocks differ from the original b950 export")
        for k, estimator in enumerate(ESTIMATORS):
            for batch in range(N):
                near(math.sqrt(matrices[group][batch + k * N][batch + k * N]), checked_norms[batch][estimator][group],
                     "A Gram diagonal and recorded raw gradient norm disagree")
    matrices["generator_total"] = [[math.fsum(matrices[g][i][j] for g in ("core", "emissions", "generator_other"))
                                    for j in range(3 * N)] for i in range(3 * N)]
    rows = []
    for group, gram in matrices.items():
        matrix_checks(gram)
        before = None
        for objective in ("risk_only_primary", "risk_plus_point05_anchor_supplement"):
            summary, extras, norm_report, original_roles = checked_norm_report(gram, objective)
            if group in GROUPS:
                reported = grams[group][objective]
                require(reported["finite_sample_only"] is True and reported["L2_theorem_or_superiority_claimed"] is False,
                        "A CV summary overclaims its scientific scope")
                errors.extend(compare_summary({**reported, "score": reported["text_rb"], "text_rb": reported["media_cv"]}, original_roles))
            if before is not None:
                for key in ("empirical_mean_difference_squared_norm", "paired_difference_mean_squared_norm"):
                    near(before[key], summary[key], "The common anchor altered the paired gradient difference")
            before = summary
            rows.append({"model_id": name, "ancestor": entry["ancestor"], "kind": entry["kind"],
                         "family": "hepta" if name.startswith("hepta-") else "ordinary", "arm": entry["arm"],
                         "replicate": entry["replicate"], "group": group, "objective": objective,
                         "parameter_count": GROUPS.get(group, 589968), "summary_recomputed": summary,
                         "norm_5_threshold_descriptions": norm_report, **extras})
    return {"model_id": name, "model_sha256": entry["model_sha256"], "baseline": baseline,
            "result_sha256": sha(directory / "RESULTS.json"), "plan_sha256": result["plan_sha256"],
            "gram_sha256": result["gram_sha256"], "original_result_sha256": location["result_sha256"],
            "replayed_original_requests": 80, "raw_core_Gram_reconstruction": core_check,
            "original_reference_Gram_block_comparisons": bindings, "batch_reviews": batches,
            "proxy_descriptions": {key: discrepancy_summary(value) for key, value in proxy_samples.items()},
            "maximum_scaled_summary_roundoff_difference": max(errors), "rows": rows,
            "other_group_full_vectors_reconstructed": False,
            "whole_replay_process_cpu_seconds": result["whole_process_cpu_seconds"],
            "whole_replay_process_wall_seconds": result["whole_process_wall_seconds"]}


def overall_descriptions(rows):
    result = []
    for objective in ("risk_only_primary", "risk_plus_point05_anchor_supplement"):
        for group in (*GROUPS, "generator_total"):
            for kind in ("all", "initial", "trained"):
                chosen = [row for row in rows if row["objective"] == objective and row["group"] == group
                          and (kind == "all" or row["kind"] == kind)]
                norms = {estimator: [value for row in chosen for value in row["norm_5_threshold_descriptions"][estimator]["norms"]]
                         for estimator in ("text_rb", "media_cv")}
                result.append({"objective": objective, "group": group, "kind": kind, "snapshot_count": len(chosen),
                               "dispersion_ratio": distribution(row["media_cv_to_text_rb_dispersion_ratio"] for row in chosen),
                               "mean_cosine": distribution(row["empirical_mean_gradient_cosine"] for row in chosen),
                               "ratio_below_one": sum(row["media_cv_to_text_rb_dispersion_ratio"] is not None
                                                      and row["media_cv_to_text_rb_dispersion_ratio"] < 1 for row in chosen),
                               "raw_batch_norm_threshold": {estimator: {"batches": len(values),
                                   "strictly_above_5": sum(value > 5 for value in values),
                                   "fraction_above_5": sum(value > 5 for value in values) / len(values),
                                   "norms": distribution(values)} for estimator, values in norms.items()}})
    return result


def collect(args, progress):
    import numpy as np
    import torch

    torch.set_num_threads(1)
    started = time.perf_counter()
    collection = read_json(args.collection, args.collection_sha256)
    require(collection["schema"] == INPUT_SCHEMA and collection["source_sha256"] == CV_SOURCE
            and collection["protocol_sha256"] == CV_PROTOCOL and collection["registry_sha256"] == REGISTRY_PIN,
            "A collection was not fixed to this exact original cohort and new estimator")
    source = verify_source(args.source_manifest)
    registry = read_json(args.registry, REGISTRY_PIN)
    ordered = [entry["model_id"] for entry in registry["models"]]
    require(set(ordered) == MODEL_IDS and len(ordered) == 36 and registry["qualification"] is False,
            "A frozen initial/trained endpoint was missing or selected post hoc")
    entries = {entry["model_id"]: entry for entry in registry["models"]}
    old_analysis = read_json(args.original_analysis, ANALYSIS_PIN)
    require(set(old_analysis["models"]) == MODEL_IDS and old_analysis["actual_requests"] == 2880
            and old_analysis["complete_formal_population"] is True
            and old_analysis["source_sha256"] == SOURCE_PIN and old_analysis["registry_sha256"] == REGISTRY_PIN
            and old_analysis["evaluation_declaration_sha256"] == DECLARATION_PIN,
            "Original full gradient analysis no longer matches the registered cohort")
    qualification, qualification_inventory = verified_qualification(collection["qualification"])
    runtime = qualification["runtime"]
    require({key: runtime[key] for key in registry["runtime"]} == registry["runtime"],
            "New reference replay changed the original execution runtime")
    mapping_descriptor = collection["original_snapshots"]
    mapping = read_json(mapping_descriptor["path"], mapping_descriptor["sha256"])
    require(mapping["source_sha256"] == SOURCE_PIN and mapping["registry_sha256"] == REGISTRY_PIN
            and [row["model_id"] for row in mapping["snapshots"]] == ordered,
            "Original snapshot map is not the complete frozen 36-model order")
    locations = {row["model_id"]: row for row in mapping["snapshots"]}
    require(len(collection["shards"]) == 9 and [row["index"] for row in collection["shards"]] == list(range(9)),
            "The complete nine-shard population is required")
    assignments, shard_records = {}, []
    for descriptor in collection["shards"]:
        root = Path(descriptor["root"])
        result = read_json(root / "RESULTS.json", descriptor["results_sha256"])
        plan = read_json(root / "PLAN.json", descriptor["plan_sha256"])
        require(result["schema"] == plan["schema"] == EXECUTION_SCHEMA and result["status"] == "complete"
                and result["source_sha256"] == plan["source_sha256"] == CV_SOURCE
                and plan["mode"] == "posthoc_replay" and plan["protocol_sha256"] == CV_PROTOCOL
                and plan["qualification_sha256"] == collection["qualification"]["sha256"]
                and plan["runtime"] == runtime
                and plan["original_snapshots_sha256"] == mapping_descriptor["sha256"]
                and plan["assigned_model_ids"] == result["assigned_model_ids"]
                and plan["new_scientific_requests"] == plan["optimizer_updates"] == 0
                and result["new_scientific_requests"] == result["optimizer_updates"] == 0
                and result["posthoc_comparison"] is True and result["completed_models"] == 4
                and result["original_requests_replayed"] == 320 and len(result["rows"]) == 4
                and result["all_files_sha256"] == descriptor["all_files_sha256"],
                "A CV shard is incomplete, duplicated, or qualified in another runtime")
        ids = [row["model_id"] for row in result["rows"]]
        require(ids == plan["assigned_model_ids"] == [name for name in ordered if name in ids]
                and len(set(ids)) == 4 and not set(ids).intersection(assignments),
                "A CV snapshot was duplicated/replaced across shards")
        sealed = inventory(root, descriptor["all_files_sha256"], "RESULTS.json")
        for row in result["rows"]:
            directory = root / row["model_id"]
            require(Path(row["directory"]).resolve() == directory.resolve()
                    and sha(directory / "RESULTS.json") == row["result_sha256"]
                    and sha(directory / "GRAM.json") == row["gram_sha256"],
                    "A snapshot was not sealed by its completed shard")
            assignments[row["model_id"]] = directory
        shard_records.append({**descriptor, "inventory_verified": sealed})
    require(set(assignments) == MODEL_IDS, "The complete 36-snapshot cohort is required before any report")
    snapshots, rows = {}, []
    for name in ordered:
        result = collect_snapshot(torch, assignments[name], entries[name], locations[name], old_analysis["models"][name],
                                  Path(args.registry).resolve().parent, source, runtime)
        snapshots[name] = result
        rows.extend(result["rows"])
        event = {"model_id": name, "complete_snapshots": len(snapshots), "verified_original_requests": len(snapshots) * 80,
                 "raw_core_gram_reconstructed": True, "original_reference_core_bitwise_equal": True}
        progress.write(canonical(event) + "\n")
        progress.flush()
        print(canonical(event), flush=True)
    require(len(rows) == 360 and sum(value["replayed_original_requests"] for value in snapshots.values()) == 2880,
            "Final complete comparison denominator changed")
    residuals = {key: [value for snapshot in snapshots.values() for batch in snapshot["batch_reviews"]
                      for value in batch["proxy_values"][key]]
                 for key in ("canonical", "proxy", "residual", "proxy_transport_offset", "reference_media_score_coefficient")}
    verify_source(args.source_manifest)
    files = [Path(__file__), Path(__file__).with_name("review_sampled_ndu_frozen_gradients.py"),
             Path(__file__).with_name("review_sampled_ndu_qualification.py")]
    return {"schema": OUTPUT_SCHEMA, "status": "complete", "source_sha256": CV_SOURCE,
            "protocol_sha256": CV_PROTOCOL, "registry_sha256": REGISTRY_PIN,
            "collection_sha256": args.collection_sha256, "original_analysis_sha256": ANALYSIS_PIN,
            "original_snapshots_sha256": mapping_descriptor["sha256"],
            "qualification_sha256": collection["qualification"]["sha256"],
            "qualified_execution_runtime": runtime, "qualification_inventory_verified": qualification_inventory,
            "read_only_collector_runtime": {"python": platform.python_version(), "torch": str(torch.__version__),
                                            "numpy": str(np.__version__), "threads": torch.get_num_threads(),
                                            "interop_threads": torch.get_num_interop_threads()},
            "collector_source_files": {path.name: sha(path) for path in files},
            "shards": shard_records, "snapshots": snapshots, "snapshot_count": 36, "batch_count": 576,
            "complete_original_requests_replayed": 2880, "new_scientific_requests_by_collector": 0,
            "new_autograd_or_optimizer_steps_by_collector": 0, "failed_or_missing_members_filtered": False,
            "all_576_reference_text_rb_and_anchor_core_tensor_None_patterns_verified": True,
            "all_36_complete_48_by_48_core_Grams_reconstructed": True,
            "all_144_reference_Gram_blocks_compared_with_original_b950": True,
            "old_risk_only_zero_anchor_placeholder_not_compared_to_new_computed_scalar": True,
            "new_anchor_scalar_diagnostic_has_no_independent_old_scalar_comparator": True,
            "all_288_two_objective_summaries_independently_recomputed": True,
            "generator_total_Gram_is_sum_of_disjoint_core_emissions_other_blocks": True,
            "original_episode_TRAJECTORY_and_AUDIT_CLOSE_json_hashes_verified": True,
            "original_media_or_core_trace_file_bytes_rechecked_by_this_collector": False,
            "other_groups_raw_full_vectors_reconstructed": False,
            "maximum_scaled_summary_roundoff_difference": max(value["maximum_scaled_summary_roundoff_difference"] for value in snapshots.values()),
            "overall": overall_descriptions(rows),
            "proxy_descriptions": {key: discrepancy_summary(value) for key, value in residuals.items()},
            "rows": rows, "whole_collector_wall_seconds": time.perf_counter() - started,
            "posthoc_not_independent_confirmatory_superiority": True,
            "iid_population_variance_true_gradient_or_unbiasedness_claimed": False,
            "norm_threshold_is_hypothetical_no_clipping_or_Adam_applied": True,
            "Adam_update_magnitude_not_inferred_from_raw_gradient_clipping_factor": True,
            "training_or_DEV_gain_claimed": False, "cross_model_gradient_angles_available": False}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--collection", required=True)
    parser.add_argument("--collection-sha256", required=True)
    parser.add_argument("--registry", required=True)
    parser.add_argument("--source-manifest", required=True)
    parser.add_argument("--original-analysis", required=True)
    parser.add_argument("--output", required=True)
    args = parser.parse_args()
    output = Path(args.output)
    output.mkdir(parents=True, exist_ok=False)
    try:
        with (output / "PROGRESS.jsonl").open("x") as progress:
            report = collect(args, progress)
        (output / "CV_ANALYSIS.json").write_text(json.dumps(report, sort_keys=True, indent=2, allow_nan=False) + "\n")
        fields = ["model_id", "ancestor", "kind", "family", "arm", "replicate", "group", "objective", "parameter_count",
                  "media_cv_to_text_rb_dispersion_ratio", "empirical_mean_gradient_cosine", "empirical_mean_gradient_angle_degrees",
                  "text_rb_empirical_mean_l2", "media_cv_empirical_mean_l2", "text_rb_batch_gradient_rms",
                  "media_cv_batch_gradient_rms", "paired_difference_rms"]
        with (output / "CV_DESCRIPTIVES.csv").open("w", newline="") as file:
            writer = csv.DictWriter(file, fieldnames=fields)
            writer.writeheader()
            for row in report["rows"]:
                writer.writerow({key: row[key] for key in fields})
        print(canonical({"status": "complete", "snapshot_count": 36, "original_requests": 2880,
                         "analysis_sha256": sha(output / "CV_ANALYSIS.json")}), flush=True)
    except BaseException as error:
        (output / "FAILED.json").write_text(json.dumps({"schema": OUTPUT_SCHEMA + ".failed", "status": "failed",
            "collection_sha256": args.collection_sha256, "type": type(error).__name__, "message": str(error),
            "traceback": traceback.format_exc(), "no_success_subset_dispersion_report": True}, sort_keys=True, indent=2) + "\n")
        raise


if __name__ == "__main__":
    main()
