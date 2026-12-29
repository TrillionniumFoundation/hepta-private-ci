"""Risk-safe finite-bit probabilities for an exact declared visible-class LP.

No random draw, media lookup, model, exponentials or deployment occurs here.
The original solver/verification module is copied without changes.
"""
from fractions import Fraction as Q
import conditional_route_lp as lp

def round_risk_safe(problem, result, bits):
    if type(bits) is not int or not 0 <= bits <= 32:
        raise ValueError("An exact integer bit count from 0 through 32 is required")
    lp.verify_relaxed(problem, result)
    if result.get("feasible") is not True:
        raise ValueError("Only a feasible verified original LP witness can be rounded")
    c = lp.compile_problem(problem)
    scale = 1 << bits
    q = list(result["probabilities"])
    changes = []
    for index, (value, row) in enumerate(zip(q, c["free"])):
        if not Q(0) < value < Q(1):
            continue
        scaled = value * scale
        if row["b"] > 0:
            integer = scaled.numerator // scaled.denominator
            direction = "floor"
        elif row["b"] < 0:
            integer = -((-scaled.numerator) // scaled.denominator)
            direction = "ceil"
        else:
            integer = 0
            direction = "zero-risk-tie-to-static"
        replacement = Q(integer, scale)
        q[index] = replacement
        changes.append({"class_index": index, "before": value, "after": replacement,
                        "integer": integer, "direction": direction,
                        "a": row["a"], "b": row["b"]})
    q = tuple(q)
    if len(changes) > 1:
        raise ValueError("At most one fractional class in the declared extreme witness")
    loss = c["A0"] + sum((row["a"]*x for row, x in zip(c["free"], q)), Q())
    external = c["E0"] + sum((row["b"]*x for row, x in zip(c["free"], q)), Q())
    delta = loss - result["loss"]
    bound = sum((abs(row["a"])/scale for row in changes), Q())
    by_id = {}
    for row in c["mapping"]:
        value = row["fixed"] if row["free_index"] is None else q[row["free_index"]]
        for identity in row["rows"]:
            by_id[identity] = value
    row_probabilities = tuple((row.identity, by_id[row.identity]) for row in problem.rows)
    if (any(type(x) is not Q or not Q(0) <= x <= Q(1) or (x*scale).denominator != 1 for x in q)
            or external > result["external"] or external > problem.ceiling
            or not Q(0) <= delta <= bound):
        raise ArithmeticError("Exact risk-safe rounding equations failed")
    for value in (loss, external, delta, bound, *q):
        if max(abs(value.numerator).bit_length(), value.denominator.bit_length()) > lp.RESULT_BITS:
            raise ArithmeticError("Rounding arithmetic domain exhausted")
    return {"owner_identity": problem.owner_identity, "contract_identity": problem.contract_identity,
            "bits": bits, "denominator": scale, "probabilities": q,
            "row_probabilities": row_probabilities, "changes": tuple(changes),
            "loss": loss, "external": external, "ceiling": problem.ceiling,
            "original_loss": result["loss"], "original_external": result["external"],
            "loss_increase": delta, "loss_increase_bound": bound,
            "rng_calls": 0, "model_calls": 0,
            "scope": "Declared rational coefficient table; no sampled router or original-model guarantee"}
