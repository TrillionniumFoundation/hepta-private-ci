"""Fixed R5 score summaries and numerical checks; no selection from final scores."""
import numpy as np

from adapter import Q
from experiment_metro_r3 import restore_units
from metro_analysis import iso_week, measures, native_forward


def same_width_check(a, b, stats):
    width, j = len(stats["keep"]), stats["traffic_pos"]
    changed = [4 * width + j, 5 * width + j]
    other = [k for k in range(6 * width) if k not in changed]
    if a["features"].shape != b["features"].shape or a["features"][:, other].tobytes() != b["features"][:, other].tobytes():
        raise AssertionError("R5 changed more than the two specified feature coordinates")
    if any(a[key].tobytes() != b[key].tobytes() for key in ("anchor", "scale", "raw_y")):
        raise AssertionError("R5 arms changed their prediction units or raw observations")
    if a["final_snapshot"]["base"] != b["final_snapshot"]["base"]:
        raise AssertionError("R5 arms changed the underlying state trajectory")
    return {"same_dimensions": True, "unchanged_coordinates_bitwise_equal": True,
            "same_units_and_base_state": True, "replaced_coordinates": changed}


def checked_forward(reader, weights, data):
    scores, floating, check = native_forward(reader, weights, data["features"])
    raw, reference, inverse = restore_units(scores, floating, data["anchor"], data["scale"])
    bound = data["scale"][:, None] * (check["one_quantization_bound"] + 1e-12)
    allowed = bound + inverse["max_host_float64_inverse_roundoff"]
    allowed = allowed + 64 * np.finfo(float).eps * (np.abs(raw) + np.abs(reference) + 1)
    if np.any(np.abs(raw - reference) > allowed):
        raise AssertionError("R5 source-unit numerical error exceeds its mapped bound")
    return scores, raw, reference, {**check, **inverse, "mapped_source_bound_pass": True,
        "max_source_unit_one_quantization_bound": float(np.max(bound))}


def weekly_one_hot(reader, data, past_targets, stats):
    width, j = len(stats["keep"]), stats["traffic_pos"]
    selected = [4 * width + j, 5 * width + j]
    z = (past_targets - data["anchor"][:, None]) / (4 * data["scale"][:, None])
    clipped = np.clip(z, -1, 1)
    if data["features"][:, selected].tobytes() != clipped.tobytes():
        raise AssertionError("R5 B retrieval does not match independently indexed historical targets")
    weights = np.zeros((2, data["features"].shape[1] + 1))
    weights[0, selected[0]], weights[1, selected[1]] = 4, 4
    _, raw, _, check = checked_forward(reader, weights, data)
    source_clipped = data["anchor"][:, None] + 4 * data["scale"][:, None] * clipped
    bound = 2 * data["scale"][:, None] / Q + 64 * np.finfo(float).eps * (np.abs(raw) + np.abs(source_clipped) + 1)
    if np.any(np.abs(raw - source_clipped) > bound):
        raise AssertionError("R5 one-hot retrieval failed the exact-coefficient unit bound")
    raw_errors = []
    for h in range(2):
        mask = np.abs(z[:, h]) <= 1
        raw_errors.append(None if not np.any(mask) else float(np.max(np.abs(raw[mask, h] - past_targets[mask, h]))))
    return {"not_fitted_or_selected": True, "integer_and_source_unit_checks": check,
            "fixed_nonzero_weights": 4, "input_low_per_head": np.sum(z < -1, axis=0).tolist(),
            "input_high_per_head": np.sum(z > 1, axis=0).tolist(),
            "max_error_to_coordinate_clipped_past": float(np.max(np.abs(raw - source_clipped))),
            "max_error_to_raw_past_on_unclipped_rows_per_head": raw_errors,
            "max_specific_source_bound": float(np.max(bound)), "specific_source_bound_pass": True}


def final_report(predictions, floating, truth, variance, low, high, endpoint_clock, selection):
    scores = {name: measures(value, truth, variance) for name, value in predictions.items()}
    candidate, adopted, baseline = selection["candidate"], selection["adopted"], "previous_week"

    def difference(first, second, subset=None):
        x = scores if subset is None else {name: measures(predictions[name][subset], truth[subset], variance)
                                          for name in (first, second)}
        return {"normalized_mse": x[first]["normalized_mse"] - x[second]["normalized_mse"],
                "per_head_normalized_mse": (np.asarray(x[first]["per_head_normalized_mse"]) -
                                             np.asarray(x[second]["per_head_normalized_mse"])).tolist()}

    labels = np.asarray([iso_week(tick) for tick in endpoint_clock])
    weekly = []
    for week in sorted(set(labels)):
        mask = labels == week
        weekly.append({"week": week, "windows": int(np.sum(mask)),
                       "scores": {name: measures(value[mask], truth[mask], variance) for name, value in predictions.items()},
                       "B_minus_A": difference("B", "A", mask),
                       "candidate_minus_previous_week": difference(candidate, baseline, mask)})
    outside = {}
    for name in ("A", "B"):
        raw = predictions[name]
        below, above = np.maximum(low - raw, 0), np.maximum(raw - high, 0)
        outside[name] = {"negative_per_head": np.sum(raw < 0, axis=0).tolist(),
                         "below_fit_range_per_head": np.sum(raw < low, axis=0).tolist(),
                         "above_fit_range_per_head": np.sum(raw > high, axis=0).tolist(),
                         "max_below_distance_per_head": np.max(below, axis=0).tolist(),
                         "max_above_distance_per_head": np.max(above, axis=0).tolist()}
    delta = difference(candidate, baseline)
    return {"scores": scores, "float64_same_models": {name: measures(value, truth, variance) for name, value in floating.items()},
            "B_minus_A": difference("B", "A"), "candidate_minus_previous_week": delta,
            "source_development_positive": delta["normalized_mse"] < 0 and all(x <= 0 for x in delta["per_head_normalized_mse"]),
            "actual_adoption": {"name": adopted, "scores": scores[adopted],
                "delta_against_previous_week": difference(adopted, baseline),
                "learned_candidate_adopted": adopted != baseline,
                "new_head_nmse_reduction": 0.0 if adopted == baseline else -difference(adopted, baseline)["normalized_mse"]},
            "unclipped_output_diagnostics": outside, "weekly_paired": weekly,
            "weekly_directions": {name: {"better": sum(w[name]["normalized_mse"] < 0 for w in weekly),
                "equal": sum(w[name]["normalized_mse"] == 0 for w in weekly),
                "worse": sum(w[name]["normalized_mse"] > 0 for w in weekly)}
                for name in ("B_minus_A", "candidate_minus_previous_week")},
            "target_below_fit_range_per_head": np.sum(truth < low, axis=0).tolist(),
            "target_above_fit_range_per_head": np.sum(truth > high, axis=0).tolist(),
            "post_R4_exposure_development": True, "independent_project_unseen_confirmation": False}
