"""Independent retained-observation math; no model or field module imports."""
import math
import numpy as np
from geometry import classify, integer_row, thresholds


def review_rows(actual, rows, positions, field_path, checks):
    k = len(rows)
    with np.load(field_path, allow_pickle=False) as pack:
        centers, radii, labels = pack["centers"].copy(), pack["radii2"].copy(), pack["labels"].copy()
    if centers.dtype != np.float32 or centers.shape != (33, 128) or not np.isfinite(centers).all():
        raise ValueError("frozen center contract differs")
    with np.load(actual/"OBSERVATIONS.npz", allow_pickle=False) as pack:
        data = {name: pack[name].copy() for name in pack.files}
    hidden = data["hidden"]
    valid = hidden.dtype == np.float32 and hidden.shape == (k, 128) and np.isfinite(hidden).all()
    checks.add("retained_hidden_contract", valid)
    if not valid:
        raise ValueError("malformed retained hidden")
    for key, row_key, dtype in (
        ("label_positions", "label_position", np.int64), ("target_labels", "target_label", np.int64),
        ("active_cells", "active_cell", np.int64), ("minimum_ratios", "minimum_distance2_over_radius2", np.float64),
        ("all_logit_words_equal", "all_logit_words_equal", np.bool_),
        ("parent_alias_returned", "parent_alias_returned", np.bool_),
        ("nll_changes", "nll_change_f64_descriptive", np.float64)):
        expected = np.asarray([row[row_key] for row in rows], dtype=dtype)
        checks.add("jsonl_npz/"+key, data[key].dtype == dtype and data[key].shape == (k,)
                   and np.array_equal(data[key], expected))
    center_ints, limits = [integer_row(row) for row in centers], thresholds(radii)
    counts = {"outside": 0, "inside": 0, "rounding_band": 0, "coordinate_terms": 0}
    mismatches, unresolved, first = [], [], {}
    outside_rows = repeated = 0
    for j, row in enumerate(rows):
        checks.add(f"row/{j}/identity", row["draw"] == j and row["label_position"] == positions[j]
                   and type(row["target_label"]) is int and 0 <= row["target_label"] < 50304
                   and type(row["active_cell"]) is int and -1 <= row["active_cell"] < 33
                   and row["support_hit"] is (row["active_cell"] >= 0))
        position = row["label_position"]
        if position in first:
            prior = first[position]
            repeated += 1
            checks.add(f"row/{j}/repeated_position", rows[prior]["target_label"] == row["target_label"]
                       and np.array_equal(hidden[prior].view(np.uint32), hidden[j].view(np.uint32)))
        else:
            first[position] = j
        exact_h = integer_row(hidden[j])
        statuses = []
        for cell, (center, limit) in enumerate(zip(center_ints, limits)):
            status, terms = classify(exact_h, center, limit)
            statuses.append(status)
            counts[status] += 1
            counts["coordinate_terms"] += terms
            if status == "rounding_band":
                unresolved.append([j, cell])
            if ((status == "inside" and row["active_cell"] != cell)
                    or (status == "outside" and row["active_cell"] == cell)):
                mismatches.append([j, cell, status, row["active_cell"]])
        outside_rows += all(status == "outside" for status in statuses)
        distances = [math.fsum((float(x)-float(y))**2 for x, y in zip(hidden[j], c)) for c in centers]
        minimum = min(d/float(radius) for d, radius in zip(distances, radii))
        checks.close(f"row/{j}/minimum_ratio", row["minimum_distance2_over_radius2"], minimum)
        cell = row["active_cell"]
        if cell < 0:
            checks.add(f"row/{j}/inactive_receipt", row["parent_alias_returned"] is True
                       and row["all_logit_words_equal"] is True and row["changed_label"] == -1
                       and row["effective_f32_logit_increment"] == 0
                       and row["nll_change_f64_descriptive"] == 0
                       and all(row[name] is None for name in ("parent_changed_logit", "parent_target_logit", "parent_logsumexp_f64")))
        else:
            delta = row["effective_f32_logit_increment"]
            lse, old = row["parent_logsumexp_f64"], row["parent_changed_logit"]
            checks.add(f"row/{j}/active_receipt", row["changed_label"] == int(labels[cell])
                       and row["parent_alias_returned"] is False and 0 <= delta <= 17
                       and math.isfinite(lse) and math.isfinite(old)
                       and row["parent_target_logit"] <= lse+1e-12 and old <= lse+1e-12)
            change = math.log1p(math.exp(old-lse)*math.expm1(delta))
            if row["changed_label"] == row["target_label"]:
                change -= delta
            checks.close(f"row/{j}/full_vocab_one_coordinate_nll", row["nll_change_f64_descriptive"], change)
    checks.add("exact_geometry_no_contradictions", not mismatches, mismatches)
    checks.add("exact_geometry_no_unresolved_rounding_pairs", not unresolved, unresolved)
    summary = {
        "minimum_distance2_over_radius2": min((r["minimum_distance2_over_radius2"] for r in rows), default=None),
        "exact_unchanged_logit_rows": sum(r["all_logit_words_equal"] for r in rows),
        "alias_return_rows": sum(r["parent_alias_returned"] for r in rows),
        "mean_nll_change_f64_descriptive": math.fsum(r["nll_change_f64_descriptive"] for r in rows)/k if k else None,
        "maximum_positive_nll_change_f64_descriptive": max([0.0]+[r["nll_change_f64_descriptive"] for r in rows]),
        "all_nll_changes_exact_zero_by_alias": all(r["parent_alias_returned"] and r["all_logit_words_equal"] for r in rows),
    }
    return {"strict_geometry_complete": not unresolved and not mismatches,
            "strictly_outside_all_centers_rows": outside_rows, "exact_geometry_counts": counts,
            "retained_repeated_position_rows": repeated, "observed_summary_recomputed": summary}
