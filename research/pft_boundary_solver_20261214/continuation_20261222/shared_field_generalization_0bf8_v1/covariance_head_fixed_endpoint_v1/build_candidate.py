"""Construction stage: fixed cached inputs only, no validation dataset access."""
import math
from pathlib import Path
import numpy as np
from boundary_core import row_metrics
from execution_support import (array_identity, checked_file, digest_file, load_parent,
                               ModelAccounting, runtime_info, save_npz, write_json)
from metric_core import construct_fixed_endpoint, energy
from independent_checks import kkt_reference_checks, independent_metrics
from prior_run_boundary import backbone_hash, full_rollout

def finite_tree(value):
    if isinstance(value, dict):
        return all(finite_tree(v) for v in value.values())
    if isinstance(value, (list, tuple)):
        return all(finite_tree(v) for v in value)
    if isinstance(value, (float, np.floating)):
        return math.isfinite(float(value))
    return True

def run(out, protocol, record, ledger):
    import json
    paths, inputs = protocol["paths"], protocol["inputs"]
    identities = {}
    with ledger.phase("fixed_original_inputs_and_cost_provenance"):
        for key, spec in inputs.items():
            directory = paths["study"] if key in ("observations", "study_results") else paths["direct"]
            identities[key] = checked_file(Path(directory) / spec["name"], spec["sha256"])
        with np.load(identities["observations"]["path"], allow_pickle=False) as stored:
            train_hidden = stored["train_hidden"].copy()
            train_tasks = stored["train_task"].copy()
        if train_hidden.shape != (64, 128) or train_hidden.dtype != np.float32:
            raise ValueError("cached training hidden shape/dtype changed")
        unique, counts = np.unique(train_tasks, return_counts=True)
        if not np.array_equal(unique, np.arange(32)) or not np.array_equal(counts, np.full(32, 2)):
            raise ValueError("exact original 32 training tasks with two rows required")
        with np.load(identities["prepatch"]["path"], allow_pickle=False) as stored:
            fixed = {name: stored[name].copy() for name in stored.files}
        with np.load(identities["factors"]["path"], allow_pickle=False) as stored:
            endpoint = stored["D"].copy()
            right_e = stored["U_plus"].copy()
        with np.load(identities["euclidean_head"]["path"], allow_pickle=False) as stored:
            stored_e = stored["weight"].copy()
        if stored_e.shape != (50304, 128) or stored_e.dtype != np.float32:
            raise ValueError("stored Euclidean reference shape/dtype changed")
        if array_identity(stored_e)["sha256"] != protocol["parent"]["euclidean_head_array_sha256"]:
            raise ValueError("stored Euclidean reference array identity mismatch")
        if not np.array_equal(fixed["target_labels"], fixed["solution_tokens"]):
            raise ValueError("fixed target labels differ from known solution")
        prior_direct = json.loads(Path(identities["direct_results"]["path"]).read_text())
        prior_study = json.loads(Path(identities["study_results"]["path"]).read_text())
        original_costs = {
            "new_covariance_hidden_observations": 0, "new_covariance_input_tokens": 0,
            "source_file_identities": identities,
            "original_direct": {name: prior_direct.get(name) for name in [
                "counts", "instrumented_module_counts", "environment", "model",
                "wall_seconds_before_final_artifacts", "cpu_seconds_before_final_artifacts",
                "independent_score_reconstruction_cost"]},
            "original_language_observations": {name: prior_study.get(name) for name in [
                "timing", "model", "environment"]},
            "reused_observations_are_not_claimed_cost_free": True}
        write_json(out / "ORIGINAL_COSTS.json", original_costs)
        record["original_input_identities"] = identities
        record["input_array_identities"] = {
            "train_hidden": array_identity(train_hidden), "train_task": array_identity(train_tasks),
            "D": array_identity(endpoint), "right_E": array_identity(right_e),
            **{name: array_identity(value) for name, value in fixed.items()}}
        save_npz(out / "CONSTRUCTION_INPUTS.npz", train_hidden=train_hidden,
                 train_task=train_tasks, D=endpoint, right_E=right_e, **fixed)
    with ledger.phase("parent_model_load_and_identity"):
        frozen, parent, parent_info = load_parent(protocol)
        record["parent"] = parent_info
        record["runtime_before"] = runtime_info(2)
    accounting = ModelAccounting(frozen)
    record["model_counts"] = accounting.counts
    record["instrumented_model_counts"] = accounting.observed
    try:
        with ledger.phase("fixed_endpoint_weighted_solution_and_three_dense_energy_passes"):
            delta_q, delta_e, factors, construction = construct_fixed_endpoint(
                train_hidden, fixed["target_hidden"], fixed["protection_hidden"],
                endpoint, right_e, protocol["algebra"])
            ledger.add("core_dense_endpoint_patch_products", 2)
            ledger.add("core_full_vocab_empirical_score_products", len(construction["energy"]))
            ledger.add("core_full_vocab_empirical_score_rows", 64 * len(construction["energy"]))
            ledger.add("core_full_head_covariance_products", len(construction["energy"]))
            ledger.add("core_full_head_metric_orthogonality_products", 1)
            ledger.add("core_covariance_gram_products", 1)
            ledger.add("core_eigenvalue_decompositions", 2)
            ledger.add("core_full_vocab_constraint_GEMMs", 4)
            ledger.add("core_full_vocab_constraint_score_rows", 80)
            ledger.add("core_explicit_svd_calls", 3)
            ledger.add("core_spectral_norm_calls_using_svd", 2)
            ledger.add("core_cholesky_calls", 1)
            ledger.add("core_triangular_system_solve_calls", 2)
        with ledger.phase("materialize_candidate_before_independent_checks"):
            stored_q = np.asarray(parent.astype(np.float64) + delta_q, dtype=np.float32)
            if not np.isfinite(stored_q).all():
                raise ValueError("nonfinite F32 candidate refused")
            head_artifact = save_npz(out / "AQ_HEAD.npz", weight=stored_q)
            factors_artifact = save_npz(out / "FACTORS.npz", **factors)
            candidate = {"head_file": head_artifact, "head_array": array_identity(stored_q),
                         "factors_file": factors_artifact, "candidate": "AQ",
                         "no_new_validation_reads": True}
            write_json(out / "CANDIDATE_IDENTITY.json", candidate)
            record["candidate"] = candidate
        if not finite_tree(construction):
            raise ValueError("nonfinite construction energy/identity diagnostic")
        record["construction"] = construction
        with ledger.phase("independent_two_original_coordinate_KKT_and_all_patch_coordinates"):
            independent = kkt_reference_checks(
                train_hidden, fixed["target_hidden"], fixed["protection_hidden"],
                endpoint, factors["right_Q"], right_e, factors["C"])
            ledger.add("independent_covariance_outer_products", 64)
            ledger.add("independent_KKT_solve_calls", 2)
            ledger.add("independent_KKT_condition_svd_calls", 2)
            ledger.add("independent_patch_block_GEMMs", 100)
            ledger.add("independent_patch_coordinates_compared",
                       sum(independent[name]["all_patch_coordinates_checked"]
                           for name in ("weighted", "euclidean")))
            record["independent_KKT"] = independent
        if not finite_tree(independent):
            raise ValueError("nonfinite independent KKT diagnostic")
        with ledger.phase("actual_stored_F32_reference_and_candidate_energy"):
            w0 = parent.astype(np.float64)
            stored_delta_e = stored_e.astype(np.float64) - w0
            stored_delta_q = stored_q.astype(np.float64) - w0
            stored_energy = {
                "euclidean": energy(stored_delta_e, np.asarray(train_hidden, dtype=np.float64),
                                    factors["C"], construction["epsilon"]),
                "weighted": energy(stored_delta_q, np.asarray(train_hidden, dtype=np.float64),
                                   factors["C"], construction["epsilon"])}
            ledger.add("stored_head_empirical_score_products", 2)
            ledger.add("stored_head_empirical_score_rows", 128)
            ledger.add("stored_head_covariance_products", 2)
            reconstructed_e = np.asarray(w0 + delta_e, dtype=np.float32)
            old_reconstruction_equal = (
                array_identity(reconstructed_e) == array_identity(stored_e))
            record["stored_head_energy"] = stored_energy
            record["stored_head_rounding"] = {
                "euclidean_max_abs_rounding": float(np.max(np.abs(stored_delta_e - delta_e))),
                "weighted_max_abs_rounding": float(np.max(np.abs(stored_delta_q - delta_q))),
                "euclidean_exact_reconstruction": bool(old_reconstruction_equal),
                "risk_uses_actual_archived_F32_weights_in_F64_arithmetic": True}
        if not finite_tree(stored_energy):
            raise ValueError("nonfinite actual stored-head energy diagnostic")
        combined_hidden = np.concatenate((fixed["target_hidden"], fixed["protection_hidden"]))
        with ledger.phase("native_F32_head_write_and_full_vocabulary_cached_scores"):
            accounting.install(stored_q)
            z_parent = accounting.functional_scores(parent, combined_hidden)
            z_e = accounting.functional_scores(stored_e, combined_hidden)
            z_q = accounting.module_scores(combined_hidden)
            record["native_target"] = row_metrics(
                z_parent[:8], z_q[:8], fixed["target_labels"], fixed["target_tasks"])
            record["native_protection"] = row_metrics(
                z_parent[8:], z_q[8:], fixed["protection_labels"], fixed["protection_tasks"])
            record["native_euclidean_target_reference"] = row_metrics(
                z_parent[:8], z_e[:8], fixed["target_labels"], fixed["target_tasks"])
            record["native_euclidean_protection_reference"] = row_metrics(
                z_parent[8:], z_e[8:], fixed["protection_labels"], fixed["protection_tasks"])
            margins = []
            for row, label in zip(z_q[:8], fixed["target_labels"]):
                margins.append(float(row[label] - np.max(np.delete(row, label))))
            record["native_target_margins"] = margins
            ledger.add("native_full_softmax_metric_evaluations", 4)
            ledger.add("native_metric_edited_rows", 80)
            ledger.add("native_metric_full_vocabulary_normalizer_rows", 160)
        with ledger.phase("actual_AQ_greedy_eight_steps_and_finite_protection_forward"):
            record["weighted_rollout"] = full_rollout(
                frozen, fixed["prefix_tokens"].tolist(), 8, accounting.counts)
            record["prior_euclidean_rollout_reference"] = prior_direct["edited_rollout"]
            record["prior_parent_rollout_reference"] = prior_direct["parent_rollout"]
            record["rollout_references_were_not_recomputed"] = True
            torch = frozen.torch
            probe_tokens = prior_direct["protected_articles"][0]["tokens"][:128]
            with torch.inference_mode():
                ids = torch.tensor([probe_tokens], dtype=torch.long)
                output = frozen.model(ids, attention_mask=torch.ones_like(ids),
                                      use_cache=False, return_dict=True)
                protection_probe = output.logits[0, [63, 127], :].cpu().numpy().copy()
            accounting.counts["full_model_calls"] += 1
            accounting.counts["backbone_calls"] += 1
            accounting.counts["head_calls"] += 1
            accounting.counts["head_rows"] += 128
            accounting.counts["input_tokens"] += 128
            record["protection_full_forward_probe_max_error"] = float(
                np.max(np.abs(protection_probe - z_q[8:10])))
        with ledger.phase("independent_F64_row_scores_and_separate_protection_metrics"):
            independent_scores = {}
            for name, weight, observed in [("parent", parent, z_parent),
                                           ("euclidean", stored_e, z_e),
                                           ("weighted", stored_q, z_q)]:
                weight64 = np.asarray(weight, dtype=np.float64)
                scores = np.stack([weight64 @ np.asarray(row, dtype=np.float64)
                                   for row in combined_hidden])
                ledger.add("independent_full_vocab_row_matvecs", len(combined_hidden))
                ledger.add("independent_full_vocab_score_coordinates", scores.size)
                independent_scores[name] = scores
                record.setdefault("independent_score_audit", {})[name] = {
                    "coordinates_checked": int(scores.size),
                    "max_abs_difference": float(np.max(np.abs(scores - observed)))}
            metrics = {}
            for name, observed_name in [("weighted", "native_protection"),
                                       ("euclidean", "native_euclidean_protection_reference")]:
                check = independent_metrics(
                    independent_scores["parent"][8:], independent_scores[name][8:],
                    fixed["protection_labels"], fixed["protection_tasks"])
                check["native_mean_delta_difference"] = abs(
                    check["mean_delta_nll"] - record[observed_name]["mean_delta_nll"])
                check["native_mean_kl_difference"] = abs(
                    check["mean_kl"] - record[observed_name]["mean_kl"])
                metrics[name] = check
            record["independent_protection_metrics"] = metrics
            ledger.add("independent_full_softmax_metric_evaluations", 2)
            ledger.add("independent_metric_edited_rows", 64)
            ledger.add("independent_metric_full_vocabulary_normalizer_rows", 128)
        with ledger.phase("raw_native_scores_and_final_model_identity"):
            save_npz(out / "NATIVE_SCORES.npz", parent=z_parent, euclidean=z_e, weighted=z_q,
                     protection_full_forward_probe=protection_probe)
            record["model_accounting_verified"] = accounting.check()
            after_backbone, _ = backbone_hash(frozen)
            record["backbone_after"] = after_backbone
            record["full_state_after"] = frozen.state_digest()
            if after_backbone != protocol["parent"]["backbone_sha256"]:
                raise ValueError("backbone parameters changed")
            checked_file(Path(protocol["paths"]["model_cache"]) / "model.safetensors",
                         protocol["model"]["files"]["model.safetensors"])
            record["runtime_after"] = runtime_info(2)
        a = protocol["algebra"]
        gate = protocol["gates"]
        eq_names = ["weighted_target_equality_max", "weighted_protection_equality_max",
                    "euclidean_target_equality_max", "euclidean_protection_equality_max",
                    "right_target_equality_max", "right_protection_equality_max"]
        ve = construction["energy"]["euclidean"]
        vq = construction["energy"]["weighted"]
        vd = construction["energy"]["difference"]
        scale = max(1.0, *(abs(v[k]) for v in (ve, vq, vd)
                           for k in ("empirical_logit_mse", "frobenius_squared",
                                     "regularized_energy_twice")))
        independent_scale = max(1.0, float(np.max(np.abs(delta_e))),
                                float(np.max(np.abs(delta_q))))
        strict = a["strict_risk_margin_scale"]
        checks = {
            "fixed_D_unchanged": np.array_equal(factors["D"], endpoint),
            "f64_target_and_protection_equalities":
                max(construction[name] for name in eq_names) <= a["equality_atol"],
            "metric_condition_bound":
                construction["metric_condition"] <= 129 * (1 + 1e-10),
            "risk_identities_13_to_15":
                max(abs(v) for v in construction["identities"].values())
                <= a["identity_scaled_tolerance"] * scale,
            "core_and_stored_trace_energy_identities":
                max(v["trace_identity_absolute_error"]
                    for v in list(construction["energy"].values()) + list(stored_energy.values()))
                <= a["identity_scaled_tolerance"] * scale,
            "independent_covariance":
                independent["covariance_outer_product_max_abs_difference"]
                <= a["independent_scaled_tolerance"] * max(1.0, float(np.max(np.abs(factors["C"])))),
            "independent_KKT_full_coordinate_checks":
                all(independent[name]["all_patch_coordinates_checked"] == 50304 * 128
                    and independent[name]["all_patch_coordinates_max_abs_difference"]
                        <= a["independent_scaled_tolerance"] * independent_scale
                    and independent[name]["stationarity_and_constraints_max_residual"]
                        <= a["independent_scaled_tolerance"]
                    for name in ("weighted", "euclidean")),
            "f64_empirical_risk_strictly_decreased":
                ve["empirical_logit_mse"] - vq["empirical_logit_mse"]
                > strict * max(1.0, ve["empirical_logit_mse"]),
            "f64_regularized_energy_strictly_decreased":
                ve["regularized_energy_twice"] - vq["regularized_energy_twice"]
                > strict * max(1.0, ve["regularized_energy_twice"]),
            "actual_stored_F32_empirical_risk_strictly_decreased":
                stored_energy["euclidean"]["empirical_logit_mse"]
                - stored_energy["weighted"]["empirical_logit_mse"]
                > strict * max(1.0, stored_energy["euclidean"]["empirical_logit_mse"]),
            "original_Euclidean_F32_reference_reconstructed": bool(old_reconstruction_equal),
            "target_exact_eight_token_rollout":
                record["weighted_rollout"]["tokens"] == fixed["solution_tokens"].tolist(),
            "target_teacher_forced_margin":
                min(margins) >= gate["target_teacher_forced_minimum_margin"],
            "protected_argmax_unchanged": record["native_protection"]["argmax_changes"] == 0,
            "protected_max_logit_change":
                record["native_protection"]["max_logit_change"] <= gate["protected_max_logit_delta"],
            "protected_full_forward_probe":
                record["protection_full_forward_probe_max_error"] <= gate["protected_full_forward_probe_error"],
            "independent_native_full_vocabulary_scores":
                all(v["max_abs_difference"] <= gate["independent_score_max_error"]
                    for v in record["independent_score_audit"].values()),
            "independent_protection_metrics":
                all(v["native_mean_delta_difference"] <= gate["independent_metric_difference"]
                    and v["native_mean_kl_difference"] <= gate["independent_metric_difference"]
                    for v in record["independent_protection_metrics"].values())}
        record["construction_and_native_gates"] = {k: bool(v) for k, v in checks.items()}
        record["construction_and_native_gates_passed"] = all(checks.values())
        record["primary_success"] = None
        record["primary_success_requires_unread_fresh_evaluation"] = True
        record["new_validation_or_test_reads"] = 0
        record["new_covariance_hidden_observations"] = 0
        record["gradient_calls"] = 0
        record["optimizer_calls"] = 0
        record["energy_definition"] = protocol["algebra"]["empirical_risk_definition"]
        record["partial_kernel_counts_on_exception_are_unknown"] = False
        if not finite_tree(record):
            raise ValueError("nonfinite final construction diagnostic")
    finally:
        record["partial_model_counts"] = {"manual": dict(accounting.counts),
                                          "instrumented": dict(accounting.observed)}
        accounting.close()
