"""Saved-reference exact arithmetic and fixed F64 candidates; no model or LP solver."""
from fractions import Fraction as F
import hashlib
import math
import struct

SEEDS, DIM, RADIUS, BETA = (7103, 8207, 9301), 64, F(1, 16), F(1, 1 << 20)


def need(condition, name):
    if not condition:
        raise ValueError(name)


def fraction(value):
    need(type(value) is dict and set(value) == {"numerator_hex", "denominator_hex"},
         "exact_fraction_fields")
    a, b = value["numerator_hex"], value["denominator_hex"]
    need(type(a) is type(b) is str and len(a) <= 4096 and len(b) <= 4096,
         "bounded_fraction_strings")
    n, d = int(a, 16), int(b, 16)
    need(d > 0 and hex(n) == a and hex(d) == b, "canonical_positive_fraction")
    return F(n, d)


def record(value):
    return dict(numerator_hex=hex(value.numerator), denominator_hex=hex(value.denominator))


def dot(a, b):
    need(len(a) == len(b) == DIM, "fixed_dot_dimension")
    return sum((x * y for x, y in zip(a, b)), F(0))


def vector(value):
    need(type(value) is list and len(value) == DIM, "fixed_vector_dimension")
    return tuple(fraction(v) for v in value)


def bias(value):
    need(type(value) is list and len(value) == DIM
         and all(type(v) is str and len(v) <= 32 for v in value), "fixed_bias_hex")
    result = tuple(float.fromhex(v) for v in value)
    need(all(math.isfinite(v) and v.hex() == h for v, h in zip(result, value)),
         "canonical_finite_bias")
    return result


def admit(certificate):
    data = certificate["input"]
    need(certificate["schema"] == "hepta.interior-guard-patch.seed-certificate.v1"
         and type(certificate["seed"]) is int and certificate["seed"] in SEEDS
         and data["seed"] == certificate["seed"] and fraction(certificate["beta"]) == BETA
         and fraction(certificate["radius"]) == RADIUS
         and certificate["source_binding_passed"] is True
         and certificate["original_failure_unchanged"] is True
         and data["lp_primal_dual_equal"] is True, "fixed_saved_certificate")
    original = bias(data["original_bias_hex"])
    need(len(data["gradients"]) == 3, "three_reference_gradients")
    gradients = tuple(vector(g) for g in data["gradients"])
    lp, ref = vector(data["d_lp"]), vector(data["d_ref"])
    margins = tuple(fraction(v) for v in data["margins"])
    need(len(margins) == 2 and all(m > 0 for m in margins)
         and max(map(abs, lp)) <= RADIUS and max(map(abs, ref)) <= RADIUS,
         "exact_original_direction_domain")
    products = tuple(dot(g, lp) for g in gradients)
    need(products == tuple(fraction(v) for v in data["lp_linear_products"])
         and products == tuple(fraction(v) for v in certificate["lp_products"])
         and products[0] > 0 and dot(gradients[0], ref) > 0
         and all(dot(g, ref) == 2 * m and dot(g, lp) >= m
                 for g, m in zip(gradients[1:], margins)), "unchanged_reference_margins")
    mixed = tuple((1 - BETA) * a + BETA * b for a, b in zip(lp, ref))
    need(mixed == vector(certificate["d_beta"]) and max(map(abs, mixed)) <= RADIUS
         and all(dot(g, mixed) > m for g, m in zip(gradients[1:], margins)),
         "strict_ideal_mixed_guard")
    need(data["original_stored_declared_margin_feasible"] is (data["seed"] != 9301),
         "preserve_original_9301_failure")
    return dict(seed=data["seed"], original=original, gradients=gradients, lp=lp,
                reference=ref, mixed=mixed, margins=margins, lp_value=products[0])


def candidate(admitted, k):
    need(type(k) is int and 0 <= k < 8, "frozen_step_index")
    t = F(1, 1 << k)
    values, steps, errors, inward = [], [], [], []
    original = tuple(F.from_float(v) for v in admitted["original"])
    for j, (old, direction) in enumerate(zip(original, admitted["mixed"])):
        value = float(old + t * direction)
        need(math.isfinite(value), "finite_single_rounded_candidate")
        if abs(F.from_float(value) - old) > t * RADIUS:
            value = math.nextafter(value, admitted["original"][j])
            inward.append(j)
        step = F.from_float(value) - old
        values.append(value)
        steps.append(step)
        errors.append(step - t * direction)
    products = tuple(dot(g, steps) for g in admitted["gradients"])
    slack = tuple(v - t * m for v, m in zip(products[1:], admitted["margins"]))
    radius_ok, guard_ok = max(map(abs, steps)) <= t * RADIUS, all(v >= 0 for v in slack)
    loss = t * admitted["lp_value"] - products[0]
    loss_identity = t * BETA * (admitted["lp_value"]
                    - dot(admitted["gradients"][0], admitted["reference"])) \
                    - dot(admitted["gradients"][0], errors)
    need(loss == loss_identity, "exact_mixing_and_rounding_loss")
    coarse = [sum(abs(g * e) for g, e in zip(row, errors)) <= t * BETA * m
              for row, m in zip(admitted["gradients"][1:], admitted["margins"])]
    return dict(schema="hepta.root-law-bias.backtrack-candidate.v1", seed=admitted["seed"], k=k,
        step=record(t), beta=record(BETA), original_bias_hex=[v.hex() for v in admitted["original"]],
        proposed_bias_hex=[v.hex() for v in values], actual_steps=[record(v) for v in steps],
        rounding_errors=[record(v) for v in errors], inward_nextafter_coordinates=inward,
        actual_directional_products=[record(v) for v in products],
        actual_guard_slack=[record(v) for v in slack], actual_radius=record(max(map(abs, steps))),
        scaled_radius=record(t * RADIUS), conservative_rounding_sufficient=coarse,
        LP_prediction_loss=record(loss),
        relative_LP_prediction_loss=record(loss / (t * admitted["lp_value"])), radius_feasible=radius_ok,
        actual_guard_feasible=guard_ok, positive_reference_prediction=products[0] > 0,
        qualified=radius_ok and guard_ok and products[0] > 0,
        candidate_bias_sha256=hashlib.sha256(struct.pack("<64d", *values)).hexdigest(),
        new_gradient_calls=0, integer_qplus_gradient_claimed=False)


def match_saved(proposed, expected):
    need(expected["seed"] == proposed["seed"] and expected["k"] == proposed["k"]
         and expected["endpoint_evaluated"] is False
         and expected["t"] == proposed["step"]
         and expected["actual_guard"] == [fraction(v) >= 0 for v in proposed["actual_guard_slack"]]
         and expected["root_positive"] is proposed["positive_reference_prediction"]
         and expected["bias_hex"] == proposed["proposed_bias_hex"]
         and expected["actual_products"] == proposed["actual_directional_products"]
         and expected["actual_guard_slacks"] == proposed["actual_guard_slack"]
         and expected["nextafter_corrections"] == len(proposed["inward_nextafter_coordinates"])
         and expected["algebraic_eligible"] is proposed["qualified"]
         and fraction(expected["radius"]) == fraction(proposed["scaled_radius"])
         and expected["coarse_sufficient_guard"] == proposed["conservative_rounding_sufficient"]
         and fraction(expected["armijo_reference_threshold"])
             == fraction(proposed["actual_directional_products"][0]) / 4,
         "actual_candidate_matches_predeclared_theory_bytes")


def assess(summary, proposed):
    gain = summary["root_net_CE_gain"]
    need(set(gain) == {"lo", "hi", "denominator_power"}
         and type(gain["denominator_power"]) is int and gain["denominator_power"] == 160
         and type(gain["lo"]) is type(gain["hi"]) is str, "actual_root_interval_fields")
    low, high = int(gain["lo"]), int(gain["hi"])
    need(low <= high and proposed["qualified"] is True and summary["rows"] == 512
         and summary["seed"] == proposed["seed"], "complete_qualified_root_candidate")
    prediction = fraction(proposed["actual_directional_products"][0])
    need(prediction > 0, "positive_actual_reference_prediction")
    checks = dict(root_net_CE_strict_increase=low > 0,
        mean_quality_nondecrease=fraction(summary["mean_delta"]["quality"]) >= 0,
        mean_pixel_error_nonincrease=fraction(summary["mean_delta"]["pixel_error"]) <= 0)
    need(summary["independent_acceptance_checks"] == checks
         and summary["accepted_for_retained_training_domain"] is all(checks.values()),
         "original_three_actual_gates_agree")
    checks["actual_reference_Armijo_quarter"] = low * 4 * prediction.denominator >= \
        prediction.numerator * (1 << 160)
    return dict(checks=checks, accepted=all(checks.values()), actual_root_gain=dict(gain),
        reference_prediction=record(prediction), armijo_rhs=record(prediction / 4),
        finite_search_success_guaranteed=False, actual_qplus_gradient_claimed=False,
        real_holdout_qualified=False, production_adopted=False)
