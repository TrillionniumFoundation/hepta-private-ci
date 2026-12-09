"""Conservative inversion of the original fixed 13-bet, downward-Q64 process.

Pure readback arithmetic: it neither samples a model nor selects a candidate.
Use only complete observations whose original law and interval validity hold.
"""

from fractions import Fraction as F


def require(condition, message):
    if not condition:
        raise ValueError(message)


def prefixes(values, query, upper, *, capital_bits=64):
    """Unlatched capital components for testing E[Y] >= query, at every prefix."""
    query, upper = F(query), F(upper)
    require(query < upper and type(capital_bits) is int and 1 <= capital_bits <= 256,
            "A query strictly below the deterministic upper bound and valid precision are required")
    scale = 1 << capital_bits
    capital = [scale] * 13
    distance = upper - query
    for index, raw in enumerate(values, 1):
        observed = F(raw)
        require(observed <= upper, "Observation exceeds the deterministic support bound")
        ratio = (query - observed) / distance
        for j, value in enumerate(capital):
            denominator = ratio.denominator << j
            numerator = denominator + ratio.numerator
            require(numerator >= 0, "A betting factor is negative")
            capital[j] = value * numerator // denominator
        yield index, tuple(capital)


def first_cross(values, query, upper, alpha, *, capital_bits=64):
    alpha = F(alpha)
    require(0 < alpha < 1, "Use a fixed one-sided error allocation")
    denominator = 13 * (1 << capital_bits)
    for index, capital in prefixes(values, query, upper, capital_bits=capital_bits):
        total = sum(capital)
        if total * alpha.numerator >= denominator * alpha.denominator:
            return {"prefix": index, "capital_lower": str(F(total, denominator))}
    return None


def upper_bound(values, lower, upper, alpha, *, query_steps=40, observation_bits=None):
    """An exact rational, conservative upper confidence endpoint.

    Each query uses the same registered stakes, original order and error budget.
    Retrospective query choice is justified by monotonicity in the null mean,
    not by treating multiple queried hypotheses as independent observations.
    """
    lower, upper, alpha = F(lower), F(upper), F(alpha)
    values = tuple(map(F, values))
    require(values and lower < upper and all(lower <= x <= upper for x in values),
            "Complete bounded nonempty observations are required")
    require(0 < alpha < 1 and type(query_steps) is int and 1 <= query_steps <= 64,
            "Invalid fixed error allocation or endpoint resolution")
    original = values
    if observation_bits is not None:
        require(type(observation_bits) is int and 1 <= observation_bits <= 256,
                "Invalid optional outward observation precision")
        scale = 1 << observation_bits
        values = tuple(min(upper, F(-((-x.numerator * scale) // x.denominator), scale)) for x in values)
        require(all(old <= new <= upper for old, new in zip(original, values, strict=True)),
                "Observation coarsening must be outward")
    left, right, witness = lower, upper, None
    for _ in range(query_steps):
        middle = (left + right) / 2
        crossed = first_cross(values, middle, upper, alpha)
        if crossed is None:
            left = middle
        else:
            right, witness = middle, crossed
    return {"schema": "hepta.fixed-mixture.mean-upper-bound.v1",
            "observations": len(values), "lower_support": str(lower), "upper_support": str(upper),
            "alpha": str(alpha), "upper_confidence_endpoint": str(right),
            "last_not_rejected_query": str(left), "endpoint_bracket_width": str(right - left),
            "trivial_support_bound": right == upper, "crossing_witness": witness,
            "capital_bits": 64, "bet_fractions": [str(F(1, 1 << j)) for j in range(13)],
            "mixture_weights": ["1/13"] * 13, "query_steps": query_steps,
            "outward_observation_bits": observation_bits,
            "maximum_observation_coarsening": str(max(b - a for a, b in zip(original, values, strict=True))),
            "independent_new_data_or_alpha_reserved": False}


def joint_effect_bounds(differences, risks, *, alpha_ndu, alpha_risk, cap_bias, root_upper,
                        difference_width=F(8, 19), query_steps=40, observation_bits=48):
    """Readback bounds for the original mean inverse difference and absolute risk.

    All physical/model/law/alpha prerequisites remain external and explicit.
    This function cannot create a publishable model-selection receipt.
    """
    differences, risks = tuple(differences), tuple(risks)
    require(len(differences) == len(risks), "Both observations must come from the same complete block population")
    cap_bias, root_upper, difference_width = F(cap_bias), F(root_upper), F(difference_width)
    require(cap_bias >= 0 and root_upper > 0 and difference_width > 0, "Invalid original deterministic constants")
    options = {"query_steps": query_steps, "observation_bits": observation_bits}
    ndu = upper_bound(differences, -difference_width, difference_width, alpha_ndu, **options)
    risk = upper_bound(risks, F(-1, 4), F(2), alpha_risk, **options)
    inverse_upper = F(ndu["upper_confidence_endpoint"]) + cap_bias
    gain_lower = -inverse_upper / root_upper**2 if inverse_upper < 0 else None
    return {"schema": "hepta.original-joint-gate.effect-upper-bounds.v1", "inverse_difference": ndu,
            "absolute_risk": risk, "original_cap_bias": str(cap_bias),
            "true_inverse_difference_upper": str(inverse_upper),
            "positive_global_harmonic_utility_gain_lower": None if gain_lower is None else str(gain_lower),
            "new_scientific_observations": 0, "alpha_newly_reserved": False,
            "changes_original_gate_or_candidate_selection": False,
            "interpretation_requires_original_total_law_and_valid_conditionally_fresh_observations": True}
