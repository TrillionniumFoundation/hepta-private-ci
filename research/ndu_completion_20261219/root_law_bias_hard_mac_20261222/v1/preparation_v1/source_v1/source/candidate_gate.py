"""Source only: one-round stored candidates and the additional actual mean-MAC gate."""
from fractions import Fraction as F
import math
from exact_cost import DIM, need, number, record, vector, word
from direction_certificate import dot

RADIUS = F(1, 16)


def candidate(original_bias_hex, direction, gradients, k):
    need(type(original_bias_hex) is list and len(original_bias_hex) == DIM,
         "complete_original_bias")
    need(type(k) is int and 0 <= k <= 7, "fixed_eight_steps")
    need(type(gradients) in (list, tuple) and len(gradients) == 4, "g0_g1_g2_cost")
    old, d = tuple(map(word, original_bias_hex)), vector(direction)
    g = tuple(vector(row) for row in gradients)
    need(max(abs(v) for v in d) <= RADIUS, "exact_direction_box")
    scale, proposed, steps, corrections = F(1, 1 << k), [], [], []
    for j, (baseline, value) in enumerate(zip(old, d)):
        rounded = float(baseline + scale * value)
        need(math.isfinite(rounded), "finite_stored_candidate")
        actual = F.from_float(rounded) - baseline
        if abs(actual) > scale * RADIUS:
            rounded = math.nextafter(rounded, float(baseline))
            actual = F.from_float(rounded) - baseline
            corrections.append(j)
        need(abs(actual) <= scale * RADIUS, "one_inward_adjustment_suffices")
        proposed.append(rounded.hex())
        steps.append(actual)
    products = tuple(dot(row, steps) for row in g)
    gates = dict(root_positive=products[0] > 0, quality_nondecrease=products[1] >= 0,
                 minus_pixel_nondecrease=products[2] >= 0, cost_nonincrease=products[3] <= 0)
    return dict(k=k, scale=record(scale), original_bias_hex=list(original_bias_hex),
        proposed_bias_hex=proposed, actual_steps=[record(v) for v in steps],
        actual_products=[record(v) for v in products], algebraic_gates=gates,
        algebraically_eligible=all(gates.values()), inward_adjustments=corrections,
        changed_coordinates=sum(v != 0 for v in steps),
        armijo_reference_threshold=record(products[0] / 4),
        endpoint_evaluated=False, quantized_success_guaranteed=False)


def inner_actual_gates(summary, root_prediction):
    need(type(root_prediction) is F and root_prediction > 0, "positive_saved_prediction")
    need(type(summary) is dict and summary.get("rows") == 512, "complete_root_summary")
    ids = summary.get("input_ids")
    need(type(ids) is list and len(ids) == 512
         and all(type(v) is int for v in ids) and len(set(ids)) == 512, "unique_ids")
    gain = summary["root_net_CE_gain"]
    need(type(gain) is dict and set(gain) == {"lo", "hi", "denominator_power"}
         and type(gain["denominator_power"]) is int and gain["denominator_power"] == 160,
         "original_interval_scale")
    endpoints = []
    for name in ("lo", "hi"):
        item = gain[name]
        need(type(item) is str and len(item) <= 256, "bounded_interval_integer")
        value = int(item)
        need(str(value) == item, "canonical_interval_integer")
        endpoints.append(value)
    lower, upper = endpoints
    need(lower <= upper, "ordered_root_interval")
    delta = summary["mean_delta"]
    need(set(delta) == {"quality", "reward", "correct", "pixel_error", "macs"},
         "all_original_mean_metrics")
    values = {name: number(value) for name, value in delta.items()}
    gates = dict(root_net_CE_strict_increase=lower > 0,
        mean_quality_nondecrease=values["quality"] >= 0,
        mean_pixel_error_nonincrease=values["pixel_error"] <= 0,
        reference_Armijo=F(lower, 1 << 160) >= root_prediction / 4,
        mean_path_MAC_nonincrease=values["macs"] <= 0)
    return dict(gates=gates, all_five_inner_gates=all(gates.values()),
        complete_success=False,
        scope="An inner scientific predicate only; original owner, IO, full-row, role and outer closure remain mandatory.")
