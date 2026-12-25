"""Post-return checks on saved nodes/images, using an independent Fraction cell formula."""
from fractions import Fraction

import numpy as np

Q = 1 << 52
ROUTE_MACS = {"STOP": 6080, "T": 9568, "TI": 14496, "I": 11296, "IT": 14496}


def need(ok, name):
    if not bool(ok):
        raise ValueError(name)


def from_hex(value, length):
    a = np.frombuffer(bytes.fromhex(value), dtype="<f8")
    need(a.shape == (length,) and np.isfinite(a).all(), "recorded_f64_layout")
    return a


def counts(probability):
    p = [Fraction.from_float(float(x)) for x in probability]
    need(1 <= len(p) <= 10 and all(0 <= x <= 1 for x in p) and sum(p) > 0, "reference_node")
    total = sum(p)
    p = [x / total for x in p]
    remaining = Q - sum(x > 0 for x in p)
    cumulative, previous, result = Fraction(0), 0, []
    for mass in p:
        cumulative += mass
        midpoint = remaining * cumulative - Fraction(1, 2)
        boundary = min(remaining, max(0, -((-midpoint.numerator) // midpoint.denominator)))
        result.append(int(mass > 0) + boundary - previous)
        previous = boundary
    need(sum(result) == Q and all((v > 0) == (x > 0) for v, x in zip(result, p)), "reference_support")
    return result


def choose(cell_counts, cell):
    need(type(cell) is int and 0 <= cell < Q, "saved_cell_range")
    cumulative = 0
    for i, value in enumerate(cell_counts):
        cumulative += value
        if cell < cumulative:
            return i
    raise ValueError("incomplete_cell_partition")


def compare_path(record, image, saved, row, target, label, audit):
    """No model/forward API; caller retains audit even when a check raises."""
    need(not audit, "fresh_comparison_record")
    audit.update(complete=False, scope="saved nodes on actual visited prefix; no counterfactual model forward", nodes=[])
    need(record["complete"] is True and record["input_id"] == int(saved["id"][row]), "saved_row_identity")
    need(image.shape == (64,) and image.dtype == np.float64 and np.isfinite(image).all()
         and np.array_equal(image.view(np.uint64), from_hex(record["image_f64_le_hex"], 64).view(np.uint64)),
         "returned_image_bits")
    route, arm, draws = record["route"], record["arm"], record["draws"]
    need(route in ROUTE_MACS and arm in ("baseline", "edited") and 2 <= len(draws) <= 4, "route_layout")
    initial = draws[0]["selected"]
    token = initial
    physical = {}
    for draw in draws:
        name, selected, cell = draw["name"], draw["selected"], draw["cell"]
        if name == "p0":
            reference = saved["physical_p0_probability"][row]
        elif name in ("pt", "pit"):
            reference = saved["physical_" + name + "_probability"][row, initial]
        elif name == "actor0":
            reference = saved[arm + "_actor_0_probability"][row, initial]
        elif name == "actorT":
            reference = saved[arm + "_actor_1_probability"][row, initial, token]
        elif name == "actorI":
            reference = saved[arm + "_actor_2_probability"][row, initial]
        else:
            raise ValueError("unexpected_visited_node")
        current = from_hex(draw["probability_f64_le_hex"], len(reference))
        need(np.array_equal(current.view(np.uint64), np.asarray(draw["probability"], dtype=np.float64).view(np.uint64)),
             "draw_probability_bits")
        observed_counts, reference_counts = counts(current), counts(reference)
        need(observed_counts == list(draw["compiled"]["counts"])
             and selected == choose(observed_counts, cell), "independent_actual_cell_choice")
        if record["sampling_mode"] == "pcg64_high52":
            need(type(draw["raw_u64"]) is int and 0 <= draw["raw_u64"] < 1 << 64
                 and draw["raw_u64"] >> 12 == cell, "observed_high52_cell")
        error = float(np.max(np.abs(current - reference)))
        row_result = dict(node=name, probability_max_abs=error,
                          probability_changed_words=int(np.count_nonzero(current.view(np.uint64) != reference.view(np.uint64))),
                          count_changed_positions=sum(a != b for a, b in zip(observed_counts, reference_counts)),
                          count_l1=sum(abs(a - b) for a, b in zip(observed_counts, reference_counts)),
                          actual_selected=selected, saved_selected_same_cell=choose(reference_counts, cell))
        audit["nodes"].append(row_result)
        need(error <= 2e-13, "saved_node_probability_tolerance")
        if name in ("p0", "pt", "pit"):
            token = selected
            physical[name] = current
    need(token == record["token"], "terminal_selected_token")
    first_h, used, spent, prefix = None, [False, False], 5792, ""
    for d in record["decisions"]:
        f = from_hex(d["feature_f64_le_hex"], 96)
        before_image = from_hex(d["image_before_f64_le_hex"], 64)
        need(d["used"] == used and d["legal"] == [True, not used[0], not used[1]]
             and d["state"] == ("actor" + prefix if prefix else "actor0")
             and d["spent_before"] == spent and d["spent_after"] == spent + 288, "decision_prefix_ledger")
        if first_h is None:
            first_h = f[:16].copy()
        need(np.array_equal(first_h.view(np.uint64), f[:16].view(np.uint64))
             and np.array_equal(f[16:26], np.eye(10)[d["token"]])
             and np.array_equal(f[26:90].view(np.uint64), before_image.view(np.uint64))
             and np.array_equal(f[90:93], [*used, (18000 - spent) / 18000]), "public_feature_structure")
        p = physical["pt"] if used[0] else physical["p0"]
        ordered = sorted(map(float, p))
        need(np.array_equal(f[93:], [p[d["token"]], ordered[-1], ordered[-1] - ordered[-2]]),
             "current_confidence_features")
        spent += 288
        if d["action"]:
            letter, fee = ("T", 3200) if d["action"] == 1 else ("I", 4928)
            need(not used[d["action"] - 1], "no_repeated_refinement")
            used[d["action"] - 1] = True
            spent, prefix = spent + fee, prefix + letter
    need((prefix or "STOP") == route and spent == record["macs"] == ROUTE_MACS[route], "selected_route_cost")
    if route in ("STOP", "T"):
        expected_image = saved["image0"][row]
    elif route in ("I", "IT"):
        expected_image = saved["image_i"][row, initial]
    else:
        expected_image = saved["image_ti"][row, token]
    image_error = float(np.max(np.abs(image - expected_image)))
    audit["image_max_abs"] = image_error
    need(image_error <= 2e-11, "saved_terminal_image_tolerance")
    need(target.shape == (64,) and target.dtype == np.float64 and np.isfinite(target).all()
         and ((0 <= target) & (target <= 1)).all() and type(label) is int and 0 <= label < 10,
         "post_return_scoring_input")
    weight = 1 + 3 * target
    pixel_error = float(((image - target) ** 2 * weight).sum() / weight.sum())
    saved_error = float(((expected_image - target) ** 2 * weight).sum() / weight.sum())
    quality, saved_quality = int(token == label) * (1 - pixel_error), int(token == label) * (1 - saved_error)
    audit.update(complete=True,
                 image_changed_words=int(np.count_nonzero(image.view(np.uint64) != expected_image.view(np.uint64))),
                 quality=quality, saved_selected_leaf_quality=saved_quality, quality_difference=quality - saved_quality,
                 pixel_error=pixel_error, correct=token == label, macs=spent, reward=quality - 5e-6 * spent,
                 same_cell_choice_differences=sum(r["actual_selected"] != r["saved_selected_same_cell"] for r in audit["nodes"]))
    return audit
