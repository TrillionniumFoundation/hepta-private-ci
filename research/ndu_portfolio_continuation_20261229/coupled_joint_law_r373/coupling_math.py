"""Exact finite joint-coupling inputs and arithmetic; no model or sampling."""
from fractions import Fraction as F
from probability_interval_v2 import solve, sqrt_interval

ZERO = F(0)
ONE = F(1)


def need(ok, message):
    if not ok:
        raise ValueError(message)


def rat(value):
    need(type(value) in (str, int, F), "exact rational required")
    if type(value) is str:
        need(len(value) <= 2048, "rational text limit")
    result = F(value)
    need(max(result.numerator.bit_length(), result.denominator.bit_length()) <= 4096,
         "input rational bit limit")
    return result


def law(raw, budget):
    p = tuple(map(rat, raw["p"]))
    obs = raw["observations"]
    need(1 <= len(p) <= 16 and len(obs) == len(p), "aligned bounded support")
    need(all(v >= 0 for v in p) and sum(p) == 1, "normalized nonnegative law")
    need(len({o["id"] for o in obs}) == len(obs), "unique atom identities")
    values = []
    parsed = []
    for o in obs:
        need(o["next_mode"] in ("stop", "continue"), "valid child mode")
        need(isinstance(o["next_state"], str) and bool(o["next_state"]),
             "explicit next state")
        r, c, g, u = (rat(o[k]) for k in
                       ("reward", "cost", "discount", "continuation"))
        need(0 <= c <= budget and 0 <= g <= 1, "finite budget/discount domain")
        # Cost is paid at this stage, before the identity outer map.
        values.append(r - c + g * u)
        parsed.append({**o, "reward": r, "cost": c, "discount": g,
                       "continuation": u, "remaining_budget": budget - c})
    return {"p": p, "values": tuple(values), "observations": parsed}


def pair(raw):
    beta, delta, budget = (rat(raw[k]) for k in ("beta", "delta", "budget"))
    need(beta >= 0 and delta > 0 and budget >= 0, "risk/budget domain")
    left, right = law(raw["left"], budget), law(raw["right"], budget)
    n, m = len(left["p"]), len(right["p"])
    matrix = raw["coupling"]
    need(len(matrix) == n and all(len(row) == m for row in matrix),
         "coupling shape")
    matrix = tuple(tuple(map(rat, row)) for row in matrix)
    need(all(v >= 0 for row in matrix for v in row), "nonnegative coupling")
    need(tuple(sum(row) for row in matrix) == left["p"], "row marginal")
    need(tuple(sum(matrix[i][j] for i in range(n)) for j in range(m))
         == right["p"], "column marginal")
    entries = tuple((i, j, matrix[i][j]) for i in range(n)
                    for j in range(m) if matrix[i][j] > 0)
    differences = tuple(left["values"][i] - right["values"][j]
                        for i, j, _ in entries)
    weights = tuple(v for _, _, v in entries)
    mean = sum((p * d for p, d in zip(weights, differences)), ZERO)
    variance = sum((p * (d - mean) ** 2 for p, d in
                    zip(weights, differences)), ZERO)
    second = sum((p * d * d for p, d in zip(weights, differences)), ZERO)
    need(variance >= 0 and second == variance + mean * mean, "central moments")
    return {"id": raw["id"], "beta": beta, "delta": delta, "budget": budget,
            "left": left, "right": right, "matrix": matrix,
            "entries": entries, "weights": weights, "differences": differences,
            "mean": mean, "variance": variance, "second": second}


def enclose_sqrt(value, menu, work):
    work["bound_sqrt_calls_started"] += 1
    result = sqrt_interval(value, menu["sqrt_bits"])
    work["bound_sqrt_calls_completed"] += 1
    return result


def transport_bound(parsed, menu, work):
    b2 = parsed["beta"] ** 2 * parsed["delta"]
    centered = enclose_sqrt(b2 * parsed["variance"], menu, work)
    coarse = enclose_sqrt((1 + b2) * parsed["second"], menu, work)
    mean = parsed["mean"]
    return {"mean": mean, "variance": parsed["variance"],
            "second": parsed["second"], "radius_squared": b2,
            "centered_radius": centered, "coarse_absolute": coarse,
            "signed_interval": (mean - centered[1], mean + centered[1]),
            "absolute_upper": min(abs(mean) + centered[1], coarse[1])}


def risk(p, values, beta, delta, menu, work, tag):
    selected = tuple(i for i, pi in enumerate(p) if pi > 0)
    need(bool(selected), "nonempty positive support")
    work["current_solve"] = tag
    work["risk_solve_calls_started"] += 1
    result = solve([p[i] for i in selected], [values[i] for i in selected],
                   beta, delta, root_bits=menu["root_bits"],
                   sqrt_bits=menu["sqrt_bits"],
                   maximum_iterations=menu["maximum_iterations"])
    work["risk_solve_calls_completed"] += 1
    work["risk_bisection_iterations"] += result["iterations"]
    work["risk_bracket_expansions"] += result["bracket_expansions"]
    result["source_support_indices"] = selected
    # Zero nominal mass is pruned, never assigned a risk density.
    full_q = [ZERO] * len(p)
    for i, qi in zip(selected, result["feasible_q"]):
        full_q[i] = qi
    result["full_feasible_q"] = tuple(full_q)
    work["current_solve"] = None
    return result


def interval_difference(left, right):
    return left[0] - right[1], left[1] - right[0]


def overlaps(left, right):
    return max(left[0], right[0]) <= min(left[1], right[1])


def lifted_density(p, q, entries, side):
    density = tuple(q[i] / p[i] if p[i] else ZERO for i in range(len(p)))
    result = tuple(density[ij[side]] for ij in entries)
    return result


def divergence(weights, density):
    return sum((p * (h - 1) ** 2 for p, h in zip(weights, density)), ZERO)


def marginal(obs, p, fields):
    result = {}
    for o, pi in zip(obs, p):
        key = tuple(o[k] for k in fields)
        result[key] = result.get(key, ZERO) + pi
    return result


def to_json(value):
    if isinstance(value, F):
        return str(value)
    if isinstance(value, dict):
        return {str(k): to_json(v) for k, v in value.items()}
    if isinstance(value, (tuple, list)):
        return [to_json(v) for v in value]
    return value
