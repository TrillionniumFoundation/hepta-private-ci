"""Independent arithmetic audit of the original 36-snapshot gradient exports.

Reads the complete source-bound Gram matrices; does not import the experiment
analyzer, reconstruct unretained vectors, rerun autograd, or fit a new policy.
All reported ratios/angles are finite-sample descriptions, not population
variance estimates or claims about optimizer or DEV improvement.
"""

from collections import Counter
import csv
import hashlib
import json
import math

from review_sampled_ndu_qualification import ANCESTORS, PROTOCOL, ROOT, RULES, require, sha


ANALYSIS_PIN = "41dffc6c8e65403b5eb879f333f94c876a0e5fd2c816a4a996b5bf6db1f8680a"
SOURCE_PIN = "b950bf2a35d66405110d779e305bb34aeac10f506df435ad5b49d14903ac6de8"
REGISTRY_PIN = "44c95abc1533f09d4edf01b315823af08116c5195531078887b0e9c8ff024799"
DECLARATION_PIN = "2eaa5659b07ed284b37617eb522fac105e5cf6c0e7edbafb7d5444da3a454678"
GROUPS = {"actor": 388103, "core": 8608, "emissions": 434224, "generator_other": 147136}
N = 16


def quantile(values, p):
    """Type-7 linear quantile, fixed before this descriptive calculation."""
    values = sorted(values)
    if not values:
        return None
    index = (len(values) - 1) * p
    low = math.floor(index)
    high = math.ceil(index)
    return values[low] + (index - low) * (values[high] - values[low])


def distribution(values):
    values = list(values)
    finite = [value for value in values if value is not None]
    require(all(math.isfinite(value) for value in finite), "Nonfinite derived description")
    return {"count": len(values), "defined": len(finite), "undefined": len(values) - len(finite),
            "min": min(finite) if finite else None, "q25": quantile(finite, .25),
            "median": quantile(finite, .5), "q75": quantile(finite, .75),
            "max": max(finite) if finite else None}


def linear_block(gram, left, right):
    """Form a gradient linear combination directly from all three blocks."""
    return [[math.fsum(a * b * gram[i + N * k][j + N * l]
                       for k, a in enumerate(left) for l, b in enumerate(right) if a and b)
             for j in range(N)] for i in range(N)]


def moments(left, right, cross):
    totals = [math.fsum(value for row in matrix for value in row) for matrix in (left, right, cross)]
    traces = [math.fsum(matrix[i][i] for i in range(N)) for matrix in (left, right, cross)]
    absolute_scale = max(1., *(math.fsum(abs(value) for row in matrix for value in row)
                               for matrix in (left, right, cross)))
    nonnegative_tolerance = 2e-13 * absolute_scale

    def nonnegative(value, label):
        require(value >= -nonnegative_tolerance, f"Gram-derived {label} is substantially negative")
        # Keep the raw value for audit. Only square-root/angle display uses a
        # zero clamp for a tiny negative attributable to floating arithmetic.
        return value

    def one(total, trace):
        return {"squared_norm_of_empirical_mean": nonnegative(total / N**2, "mean squared norm"),
                "empirical_mean_squared_gradient_norm": nonnegative(trace / N, "mean squared norm"),
                "sample_dispersion_trace_ddof1": nonnegative((trace - total / N) / (N - 1), "sample dispersion")}

    score, rb = one(totals[0], traces[0]), one(totals[1], traces[1])
    difference = nonnegative(math.fsum((totals[0], totals[1], -2 * totals[2])) / N**2, "mean difference")
    paired = nonnegative(math.fsum((traces[0], traces[1], -2 * traces[2])) / N, "paired difference")
    summary = {"score": score, "text_rb": rb,
               "empirical_mean_difference_squared_norm": difference,
               "paired_difference_mean_squared_norm": paired,
               "paired_sample_cross_dispersion_trace_ddof1": (traces[2] - totals[2] / N) / (N - 1)}
    vs, vr = score["sample_dispersion_trace_ddof1"], rb["sample_dispersion_trace_ddof1"]
    denominator = math.sqrt(max(0., totals[0])) * math.sqrt(max(0., totals[1]))
    cosine = totals[2] / denominator if denominator else None
    require(cosine is None or -1 - 1e-10 <= cosine <= 1 + 1e-10, "Mean gradient Cauchy bound failed")
    ratio = vr / vs if vs > 0 else None
    extras = {"text_rb_to_score_dispersion_ratio": ratio,
              "empirical_mean_gradient_cosine": cosine,
              "empirical_mean_gradient_angle_degrees": None if cosine is None else math.degrees(math.acos(max(-1., min(1., cosine)))),
              "score_empirical_mean_l2": math.sqrt(max(0., score["squared_norm_of_empirical_mean"])),
              "text_rb_empirical_mean_l2": math.sqrt(max(0., rb["squared_norm_of_empirical_mean"])),
              "score_batch_gradient_rms": math.sqrt(max(0., score["empirical_mean_squared_gradient_norm"])),
              "text_rb_batch_gradient_rms": math.sqrt(max(0., rb["empirical_mean_squared_gradient_norm"])),
              "paired_difference_rms": math.sqrt(max(0., paired)),
              "arithmetic_nonnegative_tolerance": nonnegative_tolerance,
              "raw_tiny_negative_statistics_retained": any(v < 0 for obj in (score, rb) for v in obj.values())
                  or difference < 0 or paired < 0}
    return summary, extras


def compare_summary(original, computed):
    errors = []
    for key, value in computed.items():
        if isinstance(value, dict):
            errors.extend(compare_summary(original[key], value))
        else:
            expected = original[key]
            require(type(expected) in (int, float) and math.isfinite(expected), "Missing/nonfinite original statistic")
            scale = max(1., abs(value), abs(expected))
            error = abs(value - expected) / scale
            require(error <= 1e-10, "Original summary disagrees with independent Gram arithmetic")
            errors.append(error)
    return errors


def matrix_checks(gram):
    require(len(gram) == 3 * N and all(len(row) == 3 * N for row in gram), "The 48-by-48 complete Gram is missing")
    require(all(type(v) in (int, float) and math.isfinite(v) for row in gram for v in row), "Nonfinite Gram entry")
    scale = max(1., max(abs(v) for row in gram for v in row))
    asymmetry = max(abs(gram[i][j] - gram[j][i]) for i in range(3 * N) for j in range(3 * N))
    require(asymmetry <= 1e-12 * scale, "A retained Gram is not numerically symmetric")
    require(all(gram[i][i] >= 0 for i in range(3 * N)), "A squared gradient norm is negative")
    for i in range(3 * N):
        for j in range(3 * N):
            upper = math.sqrt(gram[i][i]) * math.sqrt(gram[j][j])
            require(abs(gram[i][j]) <= upper + 1e-12 * scale, "Gram two-vector Cauchy inequality failed")
    return {"maximum_asymmetry": asymmetry,
            "exact_zero_batch_gradient_norms": {name: sum(gram[i][i] == 0 for i in range(k * N, (k + 1) * N))
                                                for k, name in enumerate(("score", "text_rb", "anchor"))},
            "full_psd_certificate_claimed": False}


def grouped_descriptions(rows):
    descriptions = []
    keys = sorted({(r["objective"], r["group"], r["kind"], r["family"], r["arm"]) for r in rows}, key=str)
    for objective, group, kind, family, arm in keys:
        selected = [r for r in rows if (r["objective"], r["group"], r["kind"], r["family"], r["arm"])
                    == (objective, group, kind, family, arm)]
        descriptions.append({"objective": objective, "group": group, "kind": kind, "family": family, "arm": arm,
                             "snapshot_count": len(selected),
                             "ratio": distribution(r["text_rb_to_score_dispersion_ratio"] for r in selected),
                             "cosine": distribution(r["empirical_mean_gradient_cosine"] for r in selected),
                             "score_batch_rms": distribution(r["score_batch_gradient_rms"] for r in selected),
                             "text_rb_batch_rms": distribution(r["text_rb_batch_gradient_rms"] for r in selected)})
    return descriptions


def review():
    directory = ROOT / "runtime/complete_gradient_metadata"
    manifest = json.loads((directory / "MANIFEST.json").read_text())
    require(len(manifest["files"]) == 3, "Gradient metadata bundle population differs")
    for entry in manifest["files"]:
        path = directory / entry["path"]
        require(path.stat().st_size == entry["bytes"] and sha(path) == entry["sha256"], "Original metadata changed")
    path = directory / "GRADIENT-analysis/GRADIENT_ANALYSIS.json"
    require(sha(path) == ANALYSIS_PIN, "Frozen gradient analysis pin differs")
    data = json.loads(path.read_text())
    registry_path = ROOT / "experiments/sampled_ndu_training/evidence/MODEL_REGISTRY.json"
    require(sha(registry_path) == REGISTRY_PIN, "Frozen full endpoint registry differs")
    registry = json.loads(registry_path.read_text())
    entries = {entry["model_id"]: entry for entry in registry["models"]}
    expected = {a + "--initial" for a in ANCESTORS} | {
        f"{a}--r{seed}--{arm}" for a in ANCESTORS for seed in (2026120701, 2026120702) for arm in RULES}
    require(set(entries) == set(data["models"]) == expected and len(registry["models"]) == 36, "A registered endpoint is missing/replaced")
    collection_path = directory / "analysis-inputs-GRADIENT-v1/GRADIENT_COLLECTION.json"
    collection = json.loads(collection_path.read_text())
    require(data["source_sha256"] == collection["source_sha256"] == SOURCE_PIN
            and data["protocol_sha256"] == PROTOCOL
            and data["registry_sha256"] == collection["registry_sha256"] == REGISTRY_PIN
            and data["evaluation_declaration_sha256"] == DECLARATION_PIN
            and data["collection_sha256"] == sha(collection_path)
            and collection["role"] == "GRADIENT" and collection["selection_sha256"] is None
            and len(collection["shards"]) == 9,
            "Source/protocol/registry/full-collection binding differs")
    require(data["actual_requests"] == 2880 and data["batches_each"] == N and data["snapshots"] == 36
            and data["complete_formal_population"] is True and data["complete_population"] is True
            and data["qualification"] is False and data["optimizer_updates"] == 0
            and data["success_filter_used"] is False and data["auto_promotion"] is False
            and data["iid_or_unbiased_population_variance_claimed"] is False
            and data["L2_theorem_or_performance_claimed"] is False
            and data["parameter_groups"] == list(GROUPS), "Full frozen diagnostic scope differs")
    require(data["execution_runtime"] == registry["runtime"], "Diagnostic execution runtime differs from the registered CPU runtime")
    rows, model_checks, errors, zero_core_receipts = [], {}, [], []
    zero_counts = {group: Counter() for group in (*GROUPS, "generator_total")}
    for name in sorted(expected):
        entry, observed = entries[name], data["models"][name]
        require(observed["model"] == entry, "A diagnostic snapshot differs from the complete frozen registry entry")
        history = entry["history"]
        baseline = observed["baseline"]
        history_pin = hashlib.sha256(json.dumps(history, sort_keys=True, allow_nan=False).encode()).hexdigest()
        updates = 0 if entry["kind"] == "initial" else 32
        require(history["completed_updates"] == baseline["prior_updates"] == baseline["update"] == updates
                and history["completed_episodes"] == baseline["prior_episodes"] == 5 * updates
                and baseline["history_sha256"] == history_pin and baseline["mean"] == history["mean"]
                and baseline["strength"] == history["strength"] == 1.
                and baseline["expected_episodes"] == 5
                and baseline["information_scope"] == "completed_prior_batches_only; frozen_before_current_requests",
                "The diagnostic used a nonhistorical or mutable baseline")
        require(observed["core_gram_reconstructed_from_raw_tensors"] is True
                and [r["batch"] for r in observed["raw_core_batches"]] == list(range(N)),
                "A complete raw-core verification receipt is missing")
        for raw in observed["raw_core_batches"]:
            require(len(raw["raw_core_gradients_sha256"]) == 64
                    and set(raw["unused_parameter_names"]) == {"score", "text_rb", "anchor"}
                    and all(len(names) == len(set(names)) for names in raw["unused_parameter_names"].values()),
                    "A raw-core/unused-gradient receipt is malformed")
        require(set(observed["gram"]) == set(GROUPS), "The complete disjoint parameter partition differs")
        matrices, checks = {}, {}
        for group, size in GROUPS.items():
            item = observed["gram"][group]
            require(item["parameter_count"] == size and item["batch_count"] == N
                    and item["gram_order"] == [f"{estimator}:{i}" for estimator in ("score", "text_rb", "anchor") for i in range(N)],
                    "Gram axis labels/parameter count differ")
            matrices[group] = item["complete_three_estimator_gram"]
        matrices["generator_total"] = [[math.fsum(matrices[g][i][j] for g in ("core", "emissions", "generator_other"))
                                        for j in range(3 * N)] for i in range(3 * N)]
        for group, gram in matrices.items():
            checks[group] = matrix_checks(gram)
            zero_counts[group].update(checks[group]["exact_zero_batch_gradient_norms"])
            if group == "core":
                for batch in range(N):
                    if gram[batch][batch] == 0:
                        original_unused = observed["raw_core_batches"][batch]["unused_parameter_names"]
                        counts = {estimator: sum(name.startswith("core.") for name in names)
                                  for estimator, names in original_unused.items()}
                        zero_core_receipts.append({"model_id": name, "batch": batch,
                                                   "unused_core_tensor_counts": counts,
                                                   "all_three_estimators_core_norm_exact_zero": all(
                                                       gram[batch + N * k][batch + N * k] == 0 for k in range(3))})
            prior_summary = None
            for objective, weight in (("risk_only_primary", 0.), ("risk_plus_point05_anchor_supplement", .05)):
                score_coeff, rb_coeff = (1., 0., weight), (0., 1., weight)
                summary, extras = moments(linear_block(gram, score_coeff, score_coeff),
                                          linear_block(gram, rb_coeff, rb_coeff),
                                          linear_block(gram, score_coeff, rb_coeff))
                if group in GROUPS:
                    original = observed["gram"][group][objective]
                    require(original["finite_sample_only"] is True and original["L2_theorem_or_superiority_claimed"] is False,
                            "Original summary overclaims its finite sample")
                    errors.extend(compare_summary(original, summary))
                if prior_summary is not None:
                    for key in ("empirical_mean_difference_squared_norm", "paired_difference_mean_squared_norm"):
                        # Both estimators receive the identical anchor gradient,
                        # so their difference must be invariant up to rounding.
                        scale = max(1., abs(prior_summary[key]), abs(summary[key]))
                        require(abs(summary[key] - prior_summary[key]) <= 1e-9 * scale,
                                "Adding the same anchor changed an estimator difference")
                prior_summary = summary
                rows.append({"model_id": name, "ancestor": entry["ancestor"], "kind": entry["kind"],
                             "family": "hepta" if entry["ancestor"].startswith("hepta-") else "ordinary",
                             "arm": entry["arm"], "replicate": entry["replicate"], "group": group,
                             "parameter_count": GROUPS.get(group, sum(GROUPS[g] for g in ("core", "emissions", "generator_other"))),
                             "objective": objective, "baseline_mean": baseline["mean"],
                             "summary_recomputed": summary, **extras})
        model_checks[name] = {"model_sha256": entry["model_sha256"], "baseline_history_sha256": history_pin,
                              "all_16_raw_core_verification_receipts_present": True,
                              "matrices": checks}
    overall = []
    for objective in ("risk_only_primary", "risk_plus_point05_anchor_supplement"):
        for group in (*GROUPS, "generator_total"):
            for kind in ("all", "initial", "trained"):
                selected = [r for r in rows if r["objective"] == objective and r["group"] == group
                            and (kind == "all" or r["kind"] == kind)]
                overall.append({"objective": objective, "group": group, "kind": kind, "snapshots": len(selected),
                                "ratios_below_one": sum(r["text_rb_to_score_dispersion_ratio"] is not None
                                                        and r["text_rb_to_score_dispersion_ratio"] < 1 for r in selected),
                                "negative_empirical_mean_cosines": sum(r["empirical_mean_gradient_cosine"] is not None
                                                                        and r["empirical_mean_gradient_cosine"] < 0 for r in selected),
                                "dispersion_ratio": distribution(r["text_rb_to_score_dispersion_ratio"] for r in selected),
                                "mean_cosine": distribution(r["empirical_mean_gradient_cosine"] for r in selected)})
    return {"schema": "hepta.independent-original-frozen-gradient-review.v1", "analysis_sha256": ANALYSIS_PIN,
            "source_sha256": SOURCE_PIN, "protocol_sha256": PROTOCOL, "registry_sha256": REGISTRY_PIN,
            "collection_sha256": data["collection_sha256"], "execution_runtime": data["execution_runtime"],
            "original_requests": 2880, "snapshots": 36, "batches_each": N, "original_parameter_groups": GROUPS,
            "original_48_by_48_matrices_checked": 144, "original_objective_group_summaries_recomputed": 288,
            "derived_generator_total_uses_disjoint_parameter_direct_sum": True,
            "maximum_scaled_summary_roundoff_difference": max(errors),
            "all_complete_registry_and_fixed_history_bindings_verified": True,
            "all_common_anchor_estimator_difference_identities_verified": True,
            "exact_zero_batch_gradient_norms_over_576_batches": zero_counts,
            "exact_zero_core_batch_receipts": zero_core_receipts,
            "overall": overall, "grouped_descriptions": grouped_descriptions(rows), "model_checks": model_checks, "rows": rows,
            "new_requests_or_autograd_or_optimizer_steps": 0,
            "raw_full_vectors_reconstructed_by_this_review": False,
            "raw_core_bytes_rechecked_by_this_review": False,
            "original_core_reconstruction_receipt_checked_only": True,
            "population_variance_or_iid_or_unbiasedness_claimed": False,
            "confidence_intervals_or_multiple_testing_claimed": False,
            "cross_model_gradient_angles_available": False,
            "DEV_results_used": False,
            "interpretation": "paired finite-batch dispersion and empirical-mean angles conditional on each frozen model/history; no population gradient, clipping effect, or performance conclusion"}


if __name__ == "__main__":
    report = review()
    output = ROOT / "portfolio_math/SAMPLED_NDU_FROZEN_GRADIENT_REVIEW.json"
    output.write_text(json.dumps(report, sort_keys=True, indent=2, allow_nan=False) + "\n")
    csv_path = output.with_suffix(".csv")
    fields = ["model_id", "ancestor", "kind", "family", "arm", "replicate", "group", "parameter_count", "objective",
              "baseline_mean", "text_rb_to_score_dispersion_ratio", "empirical_mean_gradient_cosine",
              "empirical_mean_gradient_angle_degrees", "score_empirical_mean_l2", "text_rb_empirical_mean_l2",
              "score_batch_gradient_rms", "text_rb_batch_gradient_rms", "paired_difference_rms"]
    with csv_path.open("w", newline="") as file:
        writer = csv.DictWriter(file, fieldnames=fields)
        writer.writeheader()
        for row in report["rows"]:
            writer.writerow({key: row[key] for key in fields})
    print(json.dumps({key: report[key] for key in ("schema", "analysis_sha256", "original_requests", "snapshots",
                                                  "original_48_by_48_matrices_checked", "original_objective_group_summaries_recomputed",
                                                  "maximum_scaled_summary_roundoff_difference", "overall")}, indent=2))
