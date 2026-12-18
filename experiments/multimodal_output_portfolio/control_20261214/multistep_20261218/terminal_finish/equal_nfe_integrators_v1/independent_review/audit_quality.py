"""Recompute every candidate and baseline using independent scalar feature sums."""
import numpy as np

from audit_metrics import average, measure, summarize


def row_for(key, method, cost, values):
    return {
        "key": key, "method": method, "actual_single_path_batch_nfe": cost,
        "context": "matched" if "_matched_" in key else "cyclic_shift_1",
        "posterior": "mean" if "_mean_" in key else "sampled",
        "quality": summarize(values), "per_image_mse": values["standardized_mse"].tolist(),
        "per_image_cosine": [float(x) if valid else None for x, valid in
                             zip(values["raw_target_cosine"], values["target_defined"], strict=True)],
        "per_image_target_rank": values["target_rank"].tolist(),
    }


def audit_quality(data, record):
    inputs = data["inputs"]
    target, gallery = inputs["standardized_target"], inputs["raw_clip_features"]
    mean, std = inputs["original_mean"], inputs["original_std"]
    result, saved = data["result"], data["result"]["post_generation_quality"]
    rows, baselines, expected_arrays = [], [], set()
    for case in result["cases"]:
        key, method = case["key"], case["method"]
        label = key + "__" + method
        values = measure(data["outputs"][label + "__generated_standardized"], target, gallery, mean, std)
        for name, value in values.items():
            array_key = label + "__" + name
            expected_arrays.add(array_key)
            record.compare("metric_array", array_key, data["outputs"][array_key], value)
        row = row_for(key, method, 16, values)
        for name, value in row["quality"].items():
            record.compare("case_summary", label + "/" + name, case["quality"][name], value)
        rows.append(row)
    keys = [c["key"] for c in data["prefix"]["results/RESULT.json"]["cases"]]
    for key in keys:
        sources = (
            ("prefix7_finish", 16, data["finish_outputs"], key + "__finish7__generated_standardized"),
            ("uniform7_euler", 14, data["old_outputs"],
             key.replace("_steps25", "_steps7") + "__generated_standardized"),
            ("uniform25_euler", 50, data["old_outputs"], key + "__generated_standardized"),
        )
        for method, cost, arrays, array_key in sources:
            values = measure(arrays[array_key], target, gallery, mean, std)
            baselines.append(row_for(key, method, cost, values))
    paired = []
    for row in rows:
        references = [r for r in baselines if r["key"] == row["key"]]
        for reference in references:
            left, right = row["quality"], reference["quality"]
            a, b = left["raw_target_cosine_valid_mean"], right["raw_target_cosine_valid_mean"]
            paired.append({
                "key": row["key"], "candidate": row["method"], "baseline": reference["method"],
                "batch_nfe_difference": row["actual_single_path_batch_nfe"] - reference["actual_single_path_batch_nfe"],
                "mse_difference": left["standardized_mse"] - right["standardized_mse"],
                "cosine_difference": None if a is None or b is None else a - b,
            })
    combined, groups = rows + baselines, []
    for method in sorted({row["method"] for row in combined}):
        for context in ("matched", "cyclic_shift_1"):
            for posterior in ("mean", "sampled", "both"):
                selected = [r for r in combined if r["method"] == method and r["context"] == context
                            and (posterior == "both" or r["posterior"] == posterior)]
                cosines = [r["quality"]["raw_target_cosine_valid_mean"] for r in selected
                           if r["quality"]["raw_target_cosine_valid_mean"] is not None]
                groups.append({
                    "method": method, "context": context, "posterior": posterior,
                    "cohorts": len(selected), "defined_cohort_cosines": len(cosines),
                    "single_path_batch_nfe": selected[0]["actual_single_path_batch_nfe"],
                    "mean_mse": average([r["quality"]["standardized_mse"] for r in selected]),
                    "mean_defined_cohort_cosine": average(cosines) if cosines else None,
                    "descriptive_only_same_eight_content_items": True,
                })
    diagnostics = {name: summarize(measure(value, target, gallery, mean, std))
                   for name, value in (("zero_standardized", np.zeros_like(target)), ("identity_input", target))}
    for category, expected, saved_key, count in (
            ("quality_row", rows, "new_rows", 24),
            ("baseline_row", baselines, "historical_baseline_rows", 36),
            ("paired_quality", paired, "paired_comparisons", 72),
            ("quality_group", groups, "groups", 30)):
        actual = saved[saved_key]
        if len(expected) != count or len(actual) != count:
            raise ValueError("All registered quality rows required: " + saved_key)
        for i, (a, b) in enumerate(zip(actual, expected, strict=True)):
            record.compare(category, str(i), a, b)
    if set(saved["reference_diagnostics"]) != set(diagnostics):
        raise ValueError("Both fixed diagnostics are required")
    for name, value in diagnostics.items():
        record.compare("diagnostic", name, saved["reference_diagnostics"][name], value)
    record.check("quality_coverage", "arrays_and_scope",
                 set(data["outputs"]) == expected_arrays and len(expected_arrays) == 360
                 and saved["quality_improvement_required_for_completion"] is False
                 and saved["independent_content_generalization_claim"] is False
                 and saved["targets_opened_only_after_generation_ended"] is True)
    return {"metric_arrays_recomputed": 336, "generated_arrays_identity_compared": 24,
            "case_summary_fields_recomputed": 264,
            "new_quality_rows_recomputed": 24, "historical_rows_recomputed": 36,
            "paired_comparisons_recomputed": 72, "groups_recomputed": 30,
            "rows": rows, "historical_baselines": baselines,
            "paired_comparisons": paired, "groups": groups, "diagnostics": diagnostics}
