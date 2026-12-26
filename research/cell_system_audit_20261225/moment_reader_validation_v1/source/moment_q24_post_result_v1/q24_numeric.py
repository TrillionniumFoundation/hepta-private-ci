"""Exact final-Q24 diagonal normal bounds; no solver, Reader or label access."""
from fractions import Fraction as F
import math

Q = 1 << 24
METHOD = "T1_schur_moment_ridge_v1"
VERIFICATION = "q24_diagonal_normal_bound_post_result_v1"
WIDTH, ROWS = 25, 256
LOWER, UPPER = [F(-1)] * 24 + [F(1, 4)], [F(1)] * 24 + [F(3, 4)]
MAX_GAP = F(1, 1 << 30)


def require(ok, message):
    if not ok:
        raise ValueError(message)


def ratio(value):
    return {"numerator_hex": hex(value.numerator), "denominator_hex": hex(value.denominator),
            "approximate_float_not_exact_bound": float(value)}


def from_ratio(value):
    n, d = value["numerator_hex"], value["denominator_hex"]
    require(type(n) is type(d) is str and len(n) <= 65536 and len(d) <= 65536, "bounded ratio text")
    numerator, denominator = int(n, 16), int(d, 16)
    require(denominator > 0, "positive ratio denominator")
    result = F(numerator, denominator)
    require(result.numerator == numerator and result.denominator == denominator, "canonical retained ratio")
    return result


def dot(a, b):
    return sum((x * y for x, y in zip(a, b, strict=True)), F())


def mean(values):
    require(len(values) == ROWS, "all original 256 rows")
    return sum(values, F()) / ROWS


def fixed_inputs(original, parent):
    phi = []
    require(len(original["exact_phi"]) == len(original["targets"]) == ROWS, "original T1 population")
    for row in original["exact_phi"]:
        require(type(row) is list and len(row) == WIDTH, "fixed feature width")
        values = []
        for pair in row:
            require(type(pair) is list and len(pair) == 2
                    and all(type(v) is int for v in pair) and pair[1] > 0, "literal rational feature")
            value = F(*pair)
            require([value.numerator, value.denominator] == pair, "canonical original fraction")
            values.append(value)
        require(values[-1] == 1 and all(abs(v) <= F(Q // 48, 2 * Q) for v in values[:24])
                and sum(map(abs, values[:24]), F()) <= F(1, 4), "same original affine domain")
        phi.append(values)
    y = original["targets"]
    require(type(y) is list and all(type(t) is int and t in (0, 1) for t in y), "original T1 targets")
    p = parent["value_q24"] + parent["local_q24"] + [parent["bias_q24"]]
    require(len(p) == WIDTH and all(type(v) is int and lo * Q <= v <= hi * Q
            for v, lo, hi in zip(p, LOWER, UPPER, strict=True)), "same original parent box")
    return phi, y, p


def diagonal_from_T1(phi):
    bias = F(1, 1024)
    mu = [mean([row[j] for row in phi]) for j in range(24)]
    trace_a, mean2 = mean([dot(row[:24], row[:24]) for row in phi]), dot(mu, mu)
    trace_cov, trace_s = trace_a - mean2, trace_a - mean2 / (1 + bias)
    require(0 <= trace_cov <= trace_s <= trace_a, "same PSD Schur scale")
    eta = trace_s / 24
    require(eta > 0, "this preserved actual solve has positive scale; no new eta-zero behavior")
    return [eta * bias] * 24 + [bias], {
        "trace_A": trace_a, "mean_nonbias_squared_norm": mean2,
        "trace_centered_covariance": trace_cov, "trace_S": trace_s,
        "eta": eta, "lambda_nonbias": eta * bias, "lambda_bias": bias}


def project_original_raw(raw_x):
    require(type(raw_x) is list and len(raw_x) == WIDTH
            and all(type(v) is float and math.isfinite(v) for v in raw_x), "original finite binary64 raw x")
    q24 = []
    for value, lo, hi in zip(raw_x, LOWER, UPPER, strict=True):
        exact = F.from_float(value) * Q
        floor, remainder = divmod(exact.numerator, exact.denominator)
        twice = 2 * remainder
        rounded = (floor if twice < exact.denominator else floor + 1 if twice > exact.denominator
                   else floor + (floor & 1))
        q24.append(min(int(hi * Q), max(int(lo * Q), rounded)))
    return q24


def _literal_hex(value):
    require(type(value) is str and len(value) <= 64, "bounded actual binary64 hex")
    decoded = float.fromhex(value)
    require(math.isfinite(decoded) and decoded.hex() == value, "canonical finite actual binary64")
    return decoded


def actual_augmented_consistency(phi, y, parent_q24, diagonal, actual, raw):
    require(raw["success"] is True and type(raw["status"]) is int and raw["status"] in (1, 2, 3)
            and type(raw["nit"]) is int and 0 <= raw["nit"] <= 525, "same original successful bounded solver return")
    x = raw["x"]
    require(type(x) is list and len(x) == WIDTH
            and all(type(v) is float and math.isfinite(v) for v in x), "same finite raw vector")
    violation = max([0.0] + [float(lo) - v for lo, v in zip(LOWER, x)]
                    + [v - float(hi) for v, hi in zip(x, UPPER)])
    require(violation <= 1e-12, "unchanged raw primal tolerance")
    require(actual["solver_arguments"] == {"method": "bvls", "lsq_solver": "exact",
                "tol": 1e-10, "max_iter": 500, "verbose": 0}, "original unchanged unique solver arguments")
    require(actual["lower_float64_hex"] == [float(v).hex() for v in LOWER]
            and actual["upper_float64_hex"] == [float(v).hex() for v in UPPER], "unchanged actual box")
    top = [[_literal_hex(v) for v in row] for row in actual["actual_binary64_top_design_hex"]]
    top_y = [_literal_hex(v) for v in actual["actual_binary64_top_response_hex"]]
    s = [_literal_hex(v) for v in actual["actual_binary64_ridge_scale_hex"]]
    t = [_literal_hex(v) for v in actual["actual_binary64_ridge_response_hex"]]
    require(len(top) == len(top_y) == ROWS and all(len(row) == WIDTH for row in top)
            and len(s) == len(t) == WIDTH, "whole actual augmented design")
    require([[v.hex() for v in row] for row in top]
                == [[(float(v) / 16.0).hex() for v in row] for row in phi]
            and [v.hex() for v in top_y] == [(float(v) / 16.0).hex() for v in y]
            and actual["intended_diagonal_float64_hex"] == [float(v).hex() for v in diagonal]
            and [v.hex() for v in s] == [math.sqrt(float(v)).hex() for v in diagonal]
            and [v.hex() for v in t] == [(sj * (float(p) / Q)).hex() for sj, p in zip(s, parent_q24)],
            "actual rounded matrix/response are exactly the retained original problem")
    fun, cost = raw["fun"], raw["cost"]
    require(type(fun) is list and len(fun) == ROWS + WIDTH
            and all(type(v) is float and math.isfinite(v) for v in fun)
            and type(cost) is float and math.isfinite(cost), "complete original raw residual/cost")
    fx = list(map(F.from_float, x))
    residual = [dot(list(map(F.from_float, row)), fx) - F.from_float(target)
                for row, target in zip(top, top_y, strict=True)]
    bottom = [F.from_float(sj) * v - F.from_float(tj) for sj, v, tj in zip(s, fx, t, strict=True)]
    errors = [abs(F.from_float(got) - expected)
              for got, expected in zip(fun, residual + bottom, strict=True)]
    maximum = max(errors)
    cost_float_error = abs(cost - 0.5 * math.fsum(v * v for v in fun))
    require(maximum <= F(1, 10 ** 12) and cost_float_error <= 1e-12,
            "unchanged actual augmented residual/cost consistency tolerances")
    return {"max_exact_raw_fun_consistency_error": ratio(maximum),
            "raw_cost_float_consistency_error": cost_float_error,
            "actual_augmented_objective_at_raw": ratio((dot(residual, residual) + dot(bottom, bottom)) / 2),
            "raw_primal_violation_float": violation, "raw_status": raw["status"], "raw_nit": raw["nit"],
            "bottom_uses_actual_rounded_s_times_x_minus_t": True,
            "actual_augmented_gradient_is_not_used_for_intended_objective_bound": True}


def verify(original, parent, actual, raw_record, old_fit):
    phi, y, parent_q24 = fixed_inputs(original, parent)
    diagonal, scale = diagonal_from_T1(phi)
    require(actual["fixed_parent_q24"] == old_fit["fixed_parent_q24"] == parent_q24
            and actual["targets"] == old_fit["targets"] == y, "same actual parent and T1 labels")
    for key, exact in scale.items():
        require(from_ratio(actual["scale"][key]) == from_ratio(old_fit["scale"][key]) == exact,
                "unchanged exact T1-only scale: " + key)
    raw = raw_record["original_raw_solver_result"]
    require(raw == old_fit["original_raw_solver_result"], "same unmodified raw solver return")
    augmented = actual_augmented_consistency(phi, y, parent_q24, diagonal, actual, raw)
    q24 = project_original_raw(raw["x"])
    q, p = [F(v, Q) for v in q24], [F(v, Q) for v in parent_q24]
    residual = [dot(row, q) - target for row, target in zip(phi, y, strict=True)]
    gradient = [mean([row[j] * r for row, r in zip(phi, residual, strict=True)])
                + diagonal[j] * (q[j] - p[j]) for j in range(WIDTH)]
    normal_residual = [min(g, 0) if v == lo else max(g, 0) if v == hi else g
                       for v, g, lo, hi in zip(q, gradient, LOWER, UPPER, strict=True)]
    normal = [r - g for r, g in zip(normal_residual, gradient, strict=True)]
    terms, coordinates = [], []
    for j, (v, g, r, n, d, lo, hi) in enumerate(zip(
            q, gradient, normal_residual, normal, diagonal, LOWER, UPPER, strict=True)):
        require(lo <= v <= hi and d > 0
                and (n <= 0 if v == lo else n >= 0 if v == hi else n == 0),
                "actual final-point feasible box normal")
        term = r * r / (2 * d)
        terms.append(term)
        coordinates.append({"coordinate": j, "q24": q24[j], "position":
                            "lower" if v == lo else "upper" if v == hi else "interior",
                            "gradient": ratio(g), "normal_cone_component": ratio(n),
                            "normal_residual": ratio(r), "diagonal_ridge": ratio(d),
                            "weighted_gap_term": ratio(term)})
    gap = sum(terms, F())
    objective = mean([v * v for v in residual]) / 2 + dot(
        diagonal, [(a - b) ** 2 for a, b in zip(q, p, strict=True)]) / 2
    old_bounds = old_fit["exact_intended_objective_bounds"]
    require(from_ratio(old_bounds["q24_objective"]) == objective,
            "same final Q24 point/objective already analyzed in original failed fit")
    require(from_ratio(old_bounds["q24_gap_gate_max"]) == MAX_GAP
            and old_bounds["q24_gap_gate_passed"] is False
            and from_ratio(old_bounds["q24_gap_upper_bound"]) > MAX_GAP,
            "original looser rejection remains a true recorded rejection")
    return {
        "schema": "hepta.learn.moment-q24-diagonal-bounds.v1", "method": METHOD, "verification": VERIFICATION,
        "theta_q24": q24, "exact_T1_scale": {key: ratio(v) for key, v in scale.items()},
        "exact_coordinates_at_final_q24": coordinates,
        "q24_objective": ratio(objective), "exact_gap_upper_bound": ratio(gap),
        "fixed_gap_gate_max": ratio(MAX_GAP), "q24_gap_gate_passed": gap <= MAX_GAP,
        "original_rejected_gap_upper_bound": old_bounds["q24_gap_upper_bound"],
        "original_fit_status_unchanged": old_fit["status"],
        "actual_augmented_consistency": augmented,
        "new_solver_calls": 0, "new_Reader_calls": 0, "new_native_calls": 0,
        "V1_V2_E_payload_reads": 0, "bound_applies_directly_to_final_q24_point": True,
        "additional_raw_to_q24_bound_added": False,
        "intended_Fraction_objective_not_binary64_augmented_objective": True,
        "integer_grid_exact_optimality_claimed": False,
        "V2_generalization_established": False, "adoption_authority": False}
