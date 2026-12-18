"""Post-generation quality and cost reports; this module never calls the model."""
import math

from admission import evaluation_inputs


def mean_or_none(values):
    present = [float(value) for value in values if value is not None]
    return math.fsum(present) / len(present) if present else None


def verify_run(ctx, cases, meter, completed, boundary_checks):
    if (len(cases), meter.calls, completed, meter.macs, len(boundary_checks)) != (
            24, 384, 384, 210788941824, 4):
        raise AssertionError("Registered output/work/boundary totals differ")
    if any(row["status"] != "complete" or not row["execution"]["complete"] for row in cases):
        raise AssertionError("Every registered cohort/method must complete")
    fields = sum(len(row["execution"]["fields"]) for row in cases)
    steps = sum(len(row["execution"]["accepted_steps"]) for row in cases)
    endpoints = sum(row["execution"]["endpoint_field_calls"] for row in cases)
    if (fields, steps, endpoints, len(meter.trace)) != (192, 144, 24, 384):
        raise AssertionError("Field, accepted-step or endpoint coverage differs")
    decoder = next(row for row in ctx["definition"]["bindings"] if row["model"] == "image_decoder_net")
    shapes = {row["parameter"]: row["shape"] for row in decoder["tensor_bindings"]}
    mac, linear_calls = 0, 0
    for name, layer in meter.by_layer.items():
        out_features, in_features = shapes[name + ".weight"]
        calls = 192 if name.startswith("context_proj.") else 384
        expected_mac = 8 * calls * in_features * out_features
        if (layer["calls"], layer["in_features"], layer["out_features"], layer["mac"]) != (
                calls, in_features, out_features, expected_mac):
            raise AssertionError("Per-layer real cost differs from bound shapes")
        mac += expected_mac
        linear_calls += calls
    if (len(meter.by_layer), mac, linear_calls) != (37, 210788941824, 13824):
        raise AssertionError("Full conditional/unconditional linear cost differs")
    return {
        "new_batch_nfe": 384, "new_sample_nfe": 3072,
        "new_linear_mac": mac, "linear_layer_invocations": linear_calls,
        "fresh_field_evaluations": fields, "accepted_steps": steps,
        "model_calls_at_u1": endpoints,
        "output_paths": 24, "images_per_path": 8,
    }


def score(ctx, cases, endpoints):
    data, metrics = evaluation_inputs(ctx)
    target = data["inputs"]["standardized_target"]
    gallery = data["inputs"]["raw_clip_features"]
    mean, std = data["inputs"]["original_mean"], data["inputs"]["original_std"]
    arrays, rows, baselines, paired = {}, [], [], []
    keys = [row["key"] for row in ctx["prefix_result"]["cases"]]

    def row_for(key, method, nfe, output):
        values = metrics.evaluate(output, target, gallery, mean, std)
        row = {
            "key": key, "method": method, "actual_single_path_batch_nfe": nfe,
            "context": "matched" if "_matched_" in key else "cyclic_shift_1",
            "posterior": "mean" if "_mean_" in key else "sampled",
            "quality": metrics.summarize(values),
            "per_image_mse": values["standardized_mse"].tolist(),
            "per_image_cosine": [
                float(value) if defined else None
                for value, defined in zip(values["raw_target_cosine"], values["target_defined"], strict=True)
            ],
            "per_image_target_rank": values["target_rank"].tolist(),
        }
        return row, values

    for case in cases:
        if case["status"] != "complete":
            continue
        label = case["key"] + "__" + case["method"]
        row, values = row_for(case["key"], case["method"], 16, endpoints[label])
        case["quality"] = row["quality"]
        rows.append(row)
        arrays.update({label + "__" + name: value for name, value in values.items()})
    for key in keys:
        references = (
            ("prefix7_finish", 16, data["finish"][key + "__finish7__generated_standardized"]),
            ("uniform7_euler", 14, data["outputs"][key.replace("_steps25", "_steps7") + "__generated_standardized"]),
            ("uniform25_euler", 50, data["outputs"][key + "__generated_standardized"]),
        )
        for method, nfe, output in references:
            row, _ = row_for(key, method, nfe, output)
            baselines.append(row)
    for row in rows:
        for baseline in baselines:
            if row["key"] != baseline["key"]:
                continue
            a, b = row["quality"], baseline["quality"]
            ac, bc = a["raw_target_cosine_valid_mean"], b["raw_target_cosine_valid_mean"]
            paired.append({
                "key": row["key"], "candidate": row["method"], "baseline": baseline["method"],
                "batch_nfe_difference": row["actual_single_path_batch_nfe"] - baseline["actual_single_path_batch_nfe"],
                "mse_difference": a["standardized_mse"] - b["standardized_mse"],
                "cosine_difference": None if ac is None or bc is None else ac - bc,
            })
    groups, combined = [], rows + baselines
    for method in sorted({row["method"] for row in combined}):
        for context in ("matched", "cyclic_shift_1"):
            for posterior in ("mean", "sampled", "both"):
                selected = [
                    row for row in combined if row["method"] == method and row["context"] == context
                    and (posterior == "both" or row["posterior"] == posterior)
                ]
                if not selected:
                    continue
                cosines = [row["quality"]["raw_target_cosine_valid_mean"] for row in selected]
                groups.append({
                    "method": method, "context": context, "posterior": posterior,
                    "cohorts": len(selected), "defined_cohort_cosines": sum(x is not None for x in cosines),
                    "single_path_batch_nfe": selected[0]["actual_single_path_batch_nfe"],
                    "mean_mse": mean_or_none([row["quality"]["standardized_mse"] for row in selected]),
                    "mean_defined_cohort_cosine": mean_or_none(cosines),
                    "descriptive_only_same_eight_content_items": True,
                })
    diagnostics = {}
    for label, output in (("zero_standardized", ctx["np"].zeros_like(target)), ("identity_input", target)):
        diagnostics[label] = metrics.summarize(metrics.evaluate(output, target, gallery, mean, std))
    return arrays, {
        "new_rows": rows, "historical_baseline_rows": baselines,
        "paired_comparisons": paired, "groups": groups,
        "reference_diagnostics": diagnostics,
        "quality_improvement_required_for_completion": False,
        "independent_content_generalization_claim": False,
        "targets_opened_only_after_generation_ended": True,
    }
