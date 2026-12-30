"""Predeclared small public controls. Import does not execute any control."""
from fractions import Fraction

from scalar_arithmetic import (binary64_ratio, divide_by_positive_interval, exact_binary64,
                               interval, outward_q128, quantize_binary64, require,
                               round_even_ratio, sqrt_interval)
from scalar_moments import (direct_polynomial_sample, integer_moments, polynomial_at,
                            sample_polynomial, validate_polynomial)
from scalar_objective import FixedSpeechObjective
from scalar_search import GAP_TARGET, solve_concave


def rejected(action):
    try:
        action()
    except ValueError:
        return True
    return False


def quadratic_oracle(optimum, scale=Fraction(1), reverse_derivative=False):
    def evaluate(k):
        y = -scale * (k - optimum) ** 2
        dy = -2 * scale * (k - optimum)
        if reverse_derivative:
            dy = -dy
        return {"k": k, "value_interval": (y, y), "derivative_interval": (dy, dy)}
    return evaluate


def run_controls(bounds, on_control=None, guard=None):
    records = []

    def check(name, action, cases=1):
        if guard is not None:
            guard()
        passed = action() is True
        record = {"name": name, "passed": passed, "public_subcases": cases}
        records.append(record)
        if on_control is not None:
            on_control(record)
        require(passed, "public control failed: " + name)

    ties = [(1, 0), (3, 2), (5, 2), (7, 4), (-1, 0), (-3, -2), (-5, -2), (-7, -4)]
    check("nearest_even_positive_and_negative_ties",
          lambda: all(round_even_ratio(n, 2) == answer for n, answer in ties), 8)
    check("nearest_even_non_ties",
          lambda: all(round_even_ratio(n, 4) == answer
                      for n, answer in [(5, 1), (7, 2), (-5, -1), (-7, -2)]), 4)
    check("binary64_zero_subnormal_and_signed_dyadic",
          lambda: exact_binary64(0) == 0 and exact_binary64(1 << 63) == 0
          and exact_binary64(1) == Fraction(1, 1 << 1074)
          and exact_binary64(0xBFD0000000000000) == -Fraction(1, 4), 4)
    check("nonfinite_binary64_rejected",
          lambda: all(rejected(lambda w=w: binary64_ratio(w))
                      for w in (0x7FF0000000000000, 0xFFF0000000000000, 0x7FF8000000000001)), 3)
    qties = [((1023 - 49) << 52, 0), (((1023 - 48) << 52) | (1 << 51), 2),
             (((1023 - 47) << 52) | (1 << 50), 2), (((1023 - 47) << 52) | (3 << 50), 4)]
    check("binary64_to_Q48_signed_ties",
          lambda: all(quantize_binary64(w | sign, bounds["A64"]) == (-answer if sign else answer)
                      for w, answer in qties for sign in (0, 1 << 63)), 8)
    check("strict_A64_outside_rejected",
          lambda: rejected(lambda: quantize_binary64(0x3FE0000000000000, bounds["A64"])))
    check("sqrt_zero_and_exact_squares",
          lambda: all(sqrt_interval(x * x) == (x, x)
                      for x in (Fraction(0), Fraction(1), Fraction(3, 2), Fraction(3, 1 << 128))), 4)

    def sqrt_non_squares():
        for x in (Fraction(2), Fraction(2, 1 << 256), Fraction((1 << 256) - 1, 1 << 256)):
            lo, hi = sqrt_interval(x)
            if not (lo * lo < x < hi * hi and hi - lo == Fraction(1, 1 << 128)):
                return False
        return True
    check("sqrt_adjacent_Q128_square_endpoints", sqrt_non_squares, 3)
    check("negative_sqrt_and_reversed_interval_rejected",
          lambda: rejected(lambda: sqrt_interval(-1)) and rejected(lambda: interval((1, 0))), 2)
    check("outward_Q128_signed_rounding",
          lambda: outward_q128((Fraction(-5, 1 << 129), Fraction(3, 1 << 129)))
          == (Fraction(-3, 1 << 128), Fraction(2, 1 << 128)))
    check("reciprocal_interval_uses_numerator_sign",
          lambda: divide_by_positive_interval(3, (2, 4)) == (Fraction(3, 4), Fraction(3, 2))
          and divide_by_positive_interval(-3, (2, 4)) == (-Fraction(3, 2), -Fraction(3, 4)), 2)
    check("complete_degree50_ODE_residual",
          lambda: len(bounds["residual"]) == 51 and all(v == 0 for v in bounds["residual"][:26])
          and {j for j, v in enumerate(bounds["residual"]) if v} == set(range(26, 51, 2))
          and bounds["coefficients"][:3] == (Fraction(1), -Fraction(1, 3), Fraction(2, 15)))

    words = (0x3FD0000000000000, 0xBFC0000000000000, 0x3FB0000000000000, 0x7FF8000000000001)
    targets = (8192, -4096, 1024, 0)
    qs = (1 << 46, -(1 << 45), 1 << 44)
    moments = integer_moments(words, targets, 3, bounds, guard)
    check("masked_integer_moments_exclude_padding",
          lambda: moments["Q_power_sums"] == tuple(sum(q ** p for q in qs) for p in range(51))
          and moments["target_Q_odd_sums"] == {p: sum(t * q ** p for t, q in zip(targets, qs))
                                               for p in range(1, 26, 2)}
          and moments["target_square_sum"] == sum(t * t for t in targets[:3])
          and moments["valid_length"] == 3 and moments["padding_excluded"] == 1)
    check("nonzero_target_padding_rejected",
          lambda: rejected(lambda: integer_moments(words, targets[:3] + (1,), 3, bounds)))
    check("empty_valid_prefix_rejected",
          lambda: rejected(lambda: integer_moments(words, targets, 0, bounds)))
    check("valid_nonfinite_z_rejected",
          lambda: rejected(lambda: integer_moments(words, targets, 4, bounds)))
    sample = sample_polynomial(moments, bounds)

    def exact_moment_identity():
        for k in (Fraction(0), Fraction(1, 4), Fraction(1)):
            direct = direct_polynomial_sample(qs, targets[:3], k, bounds)
            indirect = (polynomial_at(sample["y_coefficients"], k),
                        polynomial_at(sample["derivative_coefficients"], k))
            if direct != indirect:
                return False
        return True
    check("rational_moment_expansion_matches_direct_P_and_derivative", exact_moment_identity, 3)
    wrong = {**sample, "derivative_coefficients": tuple(-v for v in sample["derivative_coefficients"])}
    check("negative_derivative_coefficient_sign_rejected", lambda: rejected(lambda: validate_polynomial(wrong)))
    zeros = sample_polynomial(integer_moments((0,), (0,), 1, bounds), bounds)
    zero_objective = FixedSpeechObjective((Fraction(-1, 4),) * 64, (zeros,) * 64, bounds)

    def zero_value_enclosure():
        e = zero_objective.evaluate(Fraction(1))
        return (e["polynomial_mean"] == -Fraction(1, 4) and e["polynomial_variance"] == 0
                and e["polynomial_derivative_numerator"] == 0
                and e["value_interval"][0] <= -Fraction(1, 4) <= e["value_interval"][1]
                and e["derivative_interval"][0] <= 0 <= e["derivative_interval"][1])
    check("fixed_law_zero_speech_exact_value_enclosed", zero_value_enclosure)
    mixed = FixedSpeechObjective((Fraction(-1, 2),) * 64, (sample,) * 64, bounds)

    def two_group_identity():
        k = Fraction(1, 3)
        e = mixed.evaluate(k)
        y = polynomial_at(sample["y_coefficients"], k)
        dy = polynomial_at(sample["derivative_coefficients"], k)
        return (e["polynomial_mean"] == (y - Fraction(1, 2)) / 2
                and e["polynomial_variance"] == (y + Fraction(1, 2)) ** 2 / 4
                and e["polynomial_derivative_numerator"] == (y + Fraction(1, 2)) * dy / 4)
    check("fixed_law_two_group_mean_variance_derivative_identity", two_group_identity)

    def line(slope):
        return lambda k: {"k": k, "value_interval": (slope * k, slope * k),
                          "derivative_interval": (slope, slope)}
    check("concave_increasing_selects_one", lambda: solve_concave(line(Fraction(1)))["selected_k"] == 1)
    check("concave_decreasing_selects_zero", lambda: solve_concave(line(Fraction(-1)))["selected_k"] == 0)
    check("flat_objective_keeps_original_one",
          lambda: solve_concave(line(Fraction(0)))["selected_k"] == 1)

    def interior(optimum):
        result = solve_concave(quadratic_oracle(optimum), guard)
        if not result["resolved"]:
            return False
        k = result["selected_k"]
        return ((k - optimum) ** 2 <= result["selected_global_gap_upper_bound"] <= GAP_TARGET
                and result["bisections_completed"] <= 48)
    check("concave_interior_exact_and_non_dyadic_optimum", lambda: interior(Fraction(1, 2)) and interior(Fraction(1, 3)), 2)
    broad = lambda k: {"k": k, "value_interval": (Fraction(0), Fraction(0)),
                       "derivative_interval": (Fraction(-1), Fraction(1))}
    check("ambiguous_endpoint_interval_not_used_for_direction",
          lambda: solve_concave(broad)["status"] == "UNRESOLVED_ENDPOINT_DERIVATIVE")

    def ambiguous_midpoint(k):
        y = -(k - Fraction(1, 2)) ** 2
        derivative = ((Fraction(-2), Fraction(-1)) if k == 1 else
                      ((Fraction(1), Fraction(2)) if k == 0 else (Fraction(-1), Fraction(1))))
        return {"k": k, "value_interval": (y, y), "derivative_interval": derivative}
    check("ambiguous_interior_stops_without_float_sign",
          lambda: solve_concave(ambiguous_midpoint)["status"] == "UNRESOLVED_INTERVAL_CONTAINS_ZERO")
    check("fixed_48_bisection_limit_retains_unresolved",
          lambda: solve_concave(quadratic_oracle(Fraction(1, 3), Fraction(10 ** 6)), guard)["status"]
          == "UNRESOLVED_BISECTION_LIMIT")

    def wrong_oracle_detected():
        bad = solve_concave(quadratic_oracle(Fraction(1, 3), reverse_derivative=True))
        return bad["selected_k"] == 1 and (bad["selected_k"] - Fraction(1, 3)) ** 2 > GAP_TARGET
    check("negative_wrong_oracle_exposed_by_known_function_gap", wrong_oracle_detected)
    return {"schema": "hepta.speech-exact-scalar.public-controls.v1", "records": records,
            "control_count": len(records), "all_passed": all(r["passed"] for r in records),
            "model_or_real_TRAIN_data_used": False,
            "wrong_oracle_scope": "The controller assumes valid derivatives; the deliberate wrong-sign oracle is exposed by the independent known quadratic, not accepted as a valid scientific oracle."}
