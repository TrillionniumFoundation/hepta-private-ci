"""One public graph, two frozen assessor laws; neither law changes the actor."""
import math

from .attempt import CohortAttempt


def evaluate_model(model, arm, bank, budget, writer, state, label):
    attempt = CohortAttempt(model, arm, budget, label)
    state["attempt"] = attempt
    attempt.capture()
    attempt.value(bank, ("train", "eval"))
    attempt.finish_evaluation()
    report = attempt.report()
    budget.add("attempt_records", 1)
    saved = writer.json(label + "-attempt.json", report, maximum=524288)
    result = {"label": label, "arm": arm, "source_attempt": saved,
        "public_roots": report["public_roots"], "same_public_graph_for_both_splits": True,
        "fresh_holdout": False, "independence_claim": False, "splits": {}}
    for split, value in report["observations"].items():
        result["splits"][split] = {
            "root_values": value["root_values"],
            "cohort_ndu_values": value["cohort_ndu_node_values"]["0"],
            "cohort_risk_neutral_values": value["cohort_rn_node_values"]["0"],
            "row_first_minus_cohort": value["jensen_gap"]["0"],
            "gap_lower": value["jensen_lower"]["0"], "gap_upper": value["jensen_upper"]["0"],
            "mean_gap": math.fsum(value["jensen_gap"]["0"]) / 4,
            "mean_gap_lower": math.fsum(value["jensen_lower"]["0"]) / 4,
            "mean_gap_upper": math.fsum(value["jensen_upper"]["0"]) / 4,
            "world_context_indices": value["world_context_indices"],
            "world_weights": value["world_weights"], "cohort_weights": value["cohort_weights"],
            "additive_per_world_ndu_decomposition_claim": False}
    writer.json(label + "-evaluation.json", result, maximum=32768)
    state["attempt"] = None
    return result


def mean_feature_baseline(bank, budget, writer, state):
    """Train-only constant predictor and public STOP; no model allocation or call."""
    import struct
    from .config import DIMENSION, MODEL_ORDER
    from .io_bound import sha

    budget.add("baseline_calls", 1)
    train = tuple(c for c in bank.contexts if c.split == "train")
    if len(train) != 8:
        raise ValueError("baseline_world_count")
    centers = []
    progress = {"phase": "fit", "centers": centers, "world_modality_mse": {}}
    state["baseline_prefix"] = progress
    for mode in range(4):
        vector = []
        centers.append(vector)
        for coordinate in range(DIMENSION):
            budget.add("baseline_fit_scalar_terms", 8)
            value = math.fsum(c.values[mode][coordinate] for c in train) / 8.0
            if not math.isfinite(value):
                raise ValueError("baseline_mean_finite")
            budget.add("baseline_mean_coordinates", 1)
            vector.append(value)
    budget.add("baseline_output_words", 4 * DIMENSION)
    raw = struct.pack("<3072d", *(x for vector in centers for x in vector))
    file = writer.write("MEAN_FEATURE_BASELINE.f64le", raw)
    predictor = [{"modality": MODEL_ORDER[m], "shape": [DIMENSION],
        "offset": m * DIMENSION * 8, "bytes": DIMENSION * 8,
        "sha256": sha(raw[m * DIMENSION * 8:(m + 1) * DIMENSION * 8])} for m in range(4)]
    result = {"schema": "ndu.public-cohort.mean-stop.v1", "model_entries": 0,
        "fit_world_context_indices": [c.index for c in train],
        "prediction_file": file, "predictor": predictor,
        "policy": "always STOP, independent of hidden world and split",
        "bounded_loss_proper_squared_estimand_claim": False, "splits": {}}
    for split in ("train", "eval"):
        progress["phase"] = split
        contexts = tuple(c for c in bank.contexts if c.split == split)
        mode_errors = []
        progress["world_modality_mse"][split] = mode_errors
        for context in contexts:
            row = []
            mode_errors.append(row)
            for mode in range(4):
                budget.add("baseline_squared_error_cells", DIMENSION)
                row.append(math.fsum((x - y)**2 for x, y in zip(centers[mode], context.values[mode])) / DIMENSION)
        values = []
        for cue in range(4):
            world_values = []
            for errors in mode_errors:
                scaled = DIMENSION * math.fsum(errors[m] for m in range(4) if m != cue) / 3.0
                world_values.append(-scaled / (1.0 + scaled))
            values.append({"cue": cue, "world_terminal": world_values,
                           "cohort_value": math.fsum(world_values) / 8.0})
        result["splits"][split] = {"cohorts": values,
            "root_value": math.fsum(row["cohort_value"] for row in values) / 4.0,
            "world_context_indices": [c.index for c in contexts],
            "world_modality_mse": mode_errors, "fresh_holdout": False, "independence_claim": False}
    progress["phase"] = "complete"
    writer.json("MEAN_FEATURE_BASELINE.json", result, maximum=32768)
    return result
