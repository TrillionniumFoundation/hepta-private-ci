"""Deterministic directional whole-curve envelopes; not invoked by v1 finite menu."""
from fractions import Fraction as F


def nonnegative(value):
    if isinstance(value, float) or isinstance(value, bool):
        raise TypeError("exact bound required")
    value = F(value)
    if value < 0:
        raise ValueError("nonnegative uniform bound required")
    return value


def pair_curve_bounds(raw):
    """raw[i]=(sup|l_i|,sup|l_i'|,sup|l_i''|), over the same complete curve."""
    if len(raw) != 2 or any(len(v) != 3 for v in raw):
        raise ValueError("two complete raw-scalar curve triples required")
    triples = [tuple(nonnegative(a) for a in v) for v in raw]
    positive = [(1 + v**2, 2 * v * g, 2 * g**2 + 2 * v * h)
                for v, g, h in triples]
    S0 = sum(a[0] for a in positive)
    S1 = sum(a[1] for a in positive)
    S2 = sum(a[2] for a in positive)
    result = []
    for A0, A1, A2 in positive:
        P1 = (A1 + S1) / 2
        P2 = (A2 + S2 + 2 * P1 * S1) / 2
        lower = 1 / S0
        score = P1 / lower
        log_second = P2 / lower + score**2
        result.append({"lower": lower, "value_upper": F(1),
                       "first": P1, "second": P2,
                       "score": score, "log_second": log_second})
    return tuple(result)


def joint_curve_bounds(gate, conditional, outcome):
    """All factors concern one curve, one fixed support, and the same state/law."""
    if len(gate) != len(conditional) or not gate:
        raise ValueError("latent shape")
    component = []
    products_lower = []
    weighted_lower = F(0)
    for h, branch in enumerate(conditional):
        if len(branch) != len(outcome):
            raise ValueError("conditional shape")
        if any(not isinstance(y, int) or isinstance(y, bool)
               or not 0 <= y < len(branch[m]) for m, y in enumerate(outcome)):
            raise ValueError("outcome outside the complete fixed support")
        factors = [gate[h]] + [branch[m][y] for m, y in enumerate(outcome)]
        for factor in factors:
            if not 0 < factor["lower"] <= 1:
                raise ValueError("strictly positive probability floor required")
            if factor["score"] < 0 or factor["log_second"] < 0:
                raise ValueError("invalid uniform factor bound")
        S = sum(f["score"] for f in factors)
        T = sum(f["log_second"] for f in factors)
        component.append((S, T))
        product_lower = F(1)
        for factor in factors[1:]:
            product_lower *= factor["lower"]
        products_lower.append(product_lower)
        weighted_lower += gate[h]["lower"] * product_lower
    S = max(v[0] for v in component)
    T = max(v[1] for v in component)
    C = max(v[1] + v[0]**2 for v in component)
    return {"joint_probability_lower": max(min(products_lower), weighted_lower),
            "score_abs": S, "log_second_abs": T + S**2,
            "density_second_abs": C,
            "probability_first_abs": S, "probability_second_abs": C,
            "scope": "directional curve derivative, not operator Hessian"}


def conditional_ndu_curve_bound(U0, U1, U2, score, density_second,
                                cost_second, delta, beta):
    """Fixed delta/beta; complete payoff/cost paths. Finite normalized law."""
    U0, U1, U2, S, C, c2, delta, beta = (
        nonnegative(a) for a in (U0, U1, U2, score, density_second,
                                 cost_second, delta, beta))
    if delta == 0:
        raise ValueError("strictly positive fixed delta required")
    mu1 = U1 + U0 * S
    mu2 = U2 + 2 * U1 * S + U0 * C
    nu1 = 2 * U0 * U1 + U0**2 * S
    nu2 = 2 * U1**2 + 2 * U0 * U2 + 4 * U0 * U1 * S + U0**2 * C
    variance1 = nu1 + 2 * U0 * mu1
    variance2 = nu2 + 2 * mu1**2 + 2 * U0 * mu2
    bound = mu2 + beta * variance2 / 2 + beta * variance1**2 / (4 * delta) + c2
    return {"mean_first": mu1, "mean_second": mu2, "second_moment_first": nu1,
            "second_moment_second": nu2, "variance_first": variance1,
            "variance_second": variance2, "objective_second": bound,
            "scope": "conditional static NDU-minus-cost; no recursive driver substitution"}

def ten_head_curve_bounds(raw, curve_ref):
    """Compose ten certified full-curve triples into all four outcome bounds."""
    if len(raw) != 10 or not isinstance(curve_ref, str) or not curve_ref:
        raise ValueError("ten full-curve bounds and an external curve identity required")
    pairs = tuple(pair_curve_bounds(raw[2 * i:2 * i + 2]) for i in range(5))
    gate = pairs[0]
    conditional = ((pairs[1], pairs[2]), (pairs[3], pairs[4]))
    rows = []
    for y0 in range(2):
        for y1 in range(2):
            rows.append({"outcome": (y0, y1),
                         **joint_curve_bounds(gate, conditional, (y0, y1))})
    return {"curve_ref": curve_ref, "gate": gate, "conditional": conditional,
            "outcomes": rows, "score_abs_uniform_in_y": max(a["score_abs"] for a in rows),
            "density_second_abs_uniform_in_y": max(a["density_second_abs"] for a in rows),
            "external_precondition": "Every raw triple bounds the same complete real curve; a point jet is inadmissible.",
            "execution_status": "computed only when the caller invokes this source-only interface"}
