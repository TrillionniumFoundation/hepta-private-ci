"""Direct log-ratio envelopes. Additive v1.1; immutable v1 bounds remain unchanged."""
from fractions import Fraction as F
from bounds import nonnegative, pair_curve_bounds, joint_curve_bounds


def tight_pair_curve_bounds(raw):
    old = pair_curve_bounds(raw)
    triples = tuple(tuple(nonnegative(a) for a in row) for row in raw)
    first = sum(row[1] for row in triples)
    second = sum(2 * row[1]**2 + row[2] for row in triples)
    answer = []
    for i in range(2):
        j = 1 - i
        V = triples[i][0]
        lower = max(old[i]["lower"], 1 / (2 + triples[j][0]**2))
        upper = min(old[i]["value_upper"], (1 + V**2) / (2 + V**2))
        answer.append({
            "lower": lower, "value_upper": upper,
            "first": min(old[i]["first"], first / 4),
            "second": min(old[i]["second"], second / 4 + first**2 / 10),
            "score": min(old[i]["score"], (1 - lower) * first),
            "log_second": min(old[i]["log_second"], (1 - lower) * second + first**2 / 4),
            "log_ratio_first": first, "log_ratio_second": second,
            "proof": "log(1+l^2) then binary logistic; no division by probability floor"})
    return tuple(answer)


def tight_ten_head_curve_bounds(raw, curve_ref):
    if len(raw) != 10 or not isinstance(curve_ref, str) or not curve_ref:
        raise ValueError("ten full-curve triples and external curve identity required")
    pairs = tuple(tight_pair_curve_bounds(raw[2 * i:2 * i + 2]) for i in range(5))
    gate = pairs[0]
    conditional = ((pairs[1], pairs[2]), (pairs[3], pairs[4]))
    rows = tuple({"outcome": (a, b), **joint_curve_bounds(gate, conditional, (a, b))}
                 for a in range(2) for b in range(2))
    return {"curve_ref": curve_ref, "gate": gate, "conditional": conditional,
            "outcomes": rows,
            "score_abs_uniform_in_y": max(a["score_abs"] for a in rows),
            "density_second_abs_uniform_in_y": max(a["density_second_abs"] for a in rows),
            "precondition": "same complete real curve parameter t; not point derivatives"}


def fixed_payoff_ndu_bound(width, score_squared, density_second,
                           delta, beta, cost_second=F(0)):
    width, S2, C, delta, beta, c2 = (
        nonnegative(a) for a in (width, score_squared, density_second,
                                 delta, beta, cost_second))
    if delta == 0:
        raise ValueError("positive fixed delta required")
    bound = (width * C / 2 + beta * width**2 * C / 8
             + beta * width**2 * S2 / 4
             + beta * width**4 * S2 / (64 * delta) + c2)
    return {"objective_second": bound, "payoff_range_width": width,
            "score_squared": S2, "density_second": C,
            "precondition": "payoff independent of these parameters; complete fixed law/fees; same curve"}


def frozen_feature_head_operator_bound(c_upper, width, delta, beta,
                                       cost_second=F(0)):
    c = nonnegative(c_upper)
    if c < 1:
        raise ValueError("c=1+sum(feature^2) upper bound must be at least one")
    S2, C = 6 * c, F(17, 2) * c
    answer = fixed_payoff_ndu_bound(width, S2, C, delta, beta, cost_second)
    answer.update({"head_parameter_dimension": 90, "c_upper": c,
                   "operator_scope": "fixed eight features; disjoint ten affine readout rows",
                   "excludes": "body/encoder updates, head feedback, parameter-dependent payoff"})
    return answer
