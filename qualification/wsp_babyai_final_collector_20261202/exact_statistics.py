"""Exact statistical core for the frozen K10/M31 final family.

This module opens no files, constructs no environments, and performs no inference.
Every inferential decision is made using Fraction/integer comparisons.
"""
from fractions import Fraction
from math import comb


def integer(value, name, lower=0, upper=1024):
    if type(value) is not int or not lower <= value <= upper:
        raise ValueError("invalid "+name)
    return value


def binomial_cdf(n, b, p=Fraction(3, 500)):
    integer(n, "n")
    integer(b, "b", upper=n)
    if not isinstance(p, Fraction) or not 0 < p < 1:
        raise ValueError("p must be an interior exact Fraction")
    a, denominator = p.numerator, p.denominator
    q = denominator-a
    numerator = sum(comb(n, k)*a**k*q**(n-k) for k in range(b+1))
    return Fraction(numerator, denominator**n)


def retention_decision(n, broken):
    """Equivalent to the one-sided exact CP upper bound <=3/500 at alpha1/400."""
    tail = binomial_cdf(n, broken)
    accepted = n > 0 and tail <= Fraction(1, 400)
    return {"N_base_successes": n, "B_candidate_failures_among_base_successes": broken,
            "retention_demonstrated": accepted, "binomial_boundary_tail": tail,
            "per_candidate_alpha": Fraction(1, 400), "risk_limit": Fraction(3, 500),
            "risk": "P(candidate fails | base succeeds)"}


def mcnemar_exact(left_only, right_only):
    integer(left_only, "left_only")
    integer(right_only, "right_only")
    n = left_only+right_only
    if n > 1024:
        raise ValueError("discordances exceed frozen sample size")
    if n == 0:
        return Fraction(1)
    numerator = 2*sum(comb(n, k) for k in range(min(left_only, right_only)+1))
    return min(Fraction(1), Fraction(numerator, 2**n))


def holm31(p_values):
    """All31 named hypotheses remain, including duplicate policy functions."""
    if len(p_values) != 31 or len(set(p_values)) != 31:
        raise ValueError("all31 named hypotheses are required")
    if set(p_values) != {"Q%02d" % (i+1) for i in range(31)}:
        raise ValueError("frozen quality hypothesis IDs")
    if any(not isinstance(p, Fraction) or not 0 <= p <= 1 for p in p_values.values()):
        raise ValueError("exact rational p values required")
    order = sorted(p_values, key=lambda key: (p_values[key], key))
    rejected_prefix, running_adjusted = True, Fraction(0)
    result = {}
    for i, key in enumerate(order):
        multiplier = 31-i
        threshold = Fraction(1, 40*multiplier)
        rejected_prefix = rejected_prefix and p_values[key] <= threshold
        running_adjusted = max(running_adjusted, min(Fraction(1), multiplier*p_values[key]))
        result[key] = {"raw_p": p_values[key], "rank": i+1,
                       "step_down_threshold": threshold, "Holm_adjusted_p": running_adjusted,
                       "reject": rejected_prefix}
        if rejected_prefix != (running_adjusted <= Fraction(1, 40)):
            raise ArithmeticError("Holm dual formulations disagree")
    return result


def bool_vector(values):
    if len(values) != 1024 or any(type(x) is not bool for x in values):
        raise ValueError("exactly1024 Boolean outcomes, with no dropped or imputed seeds")
    return list(values)


def compute_complete_vectors(vectors, design):
    """Pure computation; the caller must authenticate complete source-bound seed records.

    vectors[label][mission] must contain success Booleans in the frozen seed order.
    This function never substitutes missing data and never removes duplicate labels.
    """
    labels = [endpoint["id"] for endpoint in design["endpoints"]]
    if len(labels) != 15 or len(set(labels)) != 15 or set(vectors) != set(labels):
        raise ValueError("all15 endpoint labels required")
    pairs = design["quality_family"]["comparisons"]
    candidates = design["retention_family"]["candidate_ids"]
    if (len(pairs) != 31 or len(candidates) != 10 or len(set(candidates)) != 10
            or design["quality_family"]["alpha_fraction"] != [1, 40]
            or design["retention_family"]["family_alpha_fraction"] != [1, 40]
            or design["retention_family"]["per_candidate_alpha_fraction"] != [1, 400]
            or design["retention_family"]["risk_limit_fraction"] != [3, 500]):
        raise ValueError("frozen statistical family contract")
    if len({tuple(sorted((p["left"], p["right"]))) for p in pairs}) != 31:
        raise ValueError("quality pair labels duplicate or incomplete")
    data = {}
    for label in labels:
        if set(vectors[label]) != {"old", "new"}:
            raise ValueError("both fixed missions required")
        data[label] = {mission: bool_vector(vectors[label][mission]) for mission in ("old", "new")}
    old_base = data["base"]["old"]
    n = sum(old_base)
    retained = {}
    for label in candidates:
        broken = sum(a and not b for a, b in zip(old_base, data[label]["old"]))
        retained[label] = retention_decision(n, broken)
    quality, p_values = {}, {}
    for pair in pairs:
        left, right = data[pair["left"]]["new"], data[pair["right"]]["new"]
        left_only = sum(a and not b for a, b in zip(left, right))
        right_only = sum(b and not a for a, b in zip(left, right))
        p_values[pair["id"]] = mcnemar_exact(left_only, right_only)
        quality[pair["id"]] = {**pair, "left_only": left_only, "right_only": right_only,
                              "both_success": sum(a and b for a, b in zip(left, right)),
                              "both_fail": sum(not a and not b for a, b in zip(left, right)),
                              "left_successes": sum(left), "right_successes": sum(right),
                              "success_rate_difference": Fraction(sum(left)-sum(right), 1024)}
    adjusted = holm31(p_values)
    for key, row in quality.items():
        row.update(adjusted[key])
        row["direction"] = ("left_higher" if row["left_only"] > row["right_only"] else
                            "right_higher" if row["right_only"] > row["left_only"] else "equal_observed_counts")
    return {"schema": "hepta.babyai.final.exact-statistics.v1", "N": 1024, "K": 10, "M": 31,
            "retention": retained, "quality": quality,
            "descriptive_successes": {label: {m: sum(data[label][m]) for m in ("old", "new")} for label in labels},
            "joint_familywise_alpha": Fraction(1, 20),
            "numerical_failures_must_already_be_false_outcomes": True,
            "no_population_equivalence_claim_from_zero_discordance": True,
            "assumptions": "Fixed policies and seed distribution; independent generator worlds or an explicit stated pseudorandom-world independence approximation. Conditional retention uses only base-success worlds; no independence between the two families is needed for the union bound.",
            "authentication_scope": "Pure core. Before calling, an external final collector must verify all16 chunks, exact1024 seed order, no duplicates/drops, original policy/runtime/source manifests, raw numerical-failure semantics and complete provider artifacts."}


def json_safe(value):
    """Decimal is for display only; exact numerators/denominators are authoritative."""
    if isinstance(value, Fraction):
        return {"numerator": str(value.numerator), "denominator": str(value.denominator),
                "display_float": float(value)}
    if isinstance(value, dict):
        return {k: json_safe(v) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [json_safe(v) for v in value]
    return value
