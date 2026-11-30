"""Exact arithmetic description of one unchanged nonnegative dual vector."""
from fractions import Fraction
import math

ACTIONS = ("STOP", "WAIT", "READ", "REPAIR", "SUBMIT_0", "SUBMIT_1")
COLUMNS, WIDTH, MAX_BITS = 147, 49, 8192


def bounded(value):
    if (not isinstance(value, Fraction) or
            max(value.numerator.bit_length(), value.denominator.bit_length()) > MAX_BITS):
        raise ValueError("bounded exact rational required")
    return value


def pair(value):
    value = bounded(value)
    return {"numerator": str(value.numerator), "denominator": str(value.denominator)}


def unpack(value):
    if type(value) is not dict or set(value) != {"numerator", "denominator"}:
        raise ValueError("exact rational object")
    if any(type(value[k]) is not str or len(value[k]) > 2500 for k in value):
        raise ValueError("bounded rational encoding")
    result = bounded(Fraction(int(value["numerator"]), int(value["denominator"])))
    if pair(result) != value:
        raise ValueError("canonical reduced rational required")
    return result


def word(value):
    if type(value) is not float or not math.isfinite(value):
        raise ValueError("finite original binary64 word")
    return Fraction.from_float(value)


def attribute(matrix, rhs, multipliers, identities, budget=lambda: None, progress=None):
    """No solver, threshold, model or dynamic-programming call."""
    rows = len(matrix)
    if not 1 <= rows <= 657 or any(len(x) != rows for x in (rhs, multipliers, identities)):
        raise ValueError("complete aligned row arrays")
    for i, row in enumerate(matrix):
        if len(row) != COLUMNS:
            raise ValueError("147 Q coordinates")
        for value in row:
            word(value)
        word(rhs[i])
        if word(multipliers[i]) < 0:
            raise ValueError("original nonnegative multipliers")
        budget()
    state = progress if progress is not None else {}
    g, alpha, support, semantic = [Fraction()] * COLUMNS, Fraction(), [], {}
    state.update(rows_completed=0, exact_g_partial=g, alpha_partial=alpha,
                 all_positive_rows_completed=False)
    for i, lam_word in enumerate(multipliers):
        if lam_word == 0.0:
            continue
        identity = identities[i]
        if (type(identity) is not dict or set(identity) != {
                "world_index", "node", "winner", "rival", "strict_tie_margin_required"}
                or any(type(identity[k]) is not int for k in ("world_index", "node", "winner", "rival"))
                or identity["world_index"] < 0 or identity["node"] < 0):
            raise ValueError("original row identity")
        winner, rival = identity["winner"], identity["rival"]
        if (not 0 <= winner < 6 or not 0 <= rival < 6 or winner == rival
                or identity["strict_tie_margin_required"] is not (winner > rival)
                or winner in (0, 4, 5) and rival in (0, 4, 5)):
            raise ValueError("mutable action comparison and original tie order")
        lam = word(lam_word)
        alpha = bounded(alpha + bounded(lam * word(rhs[i])))
        for j, value in enumerate(matrix[i]):
            g[j] = bounded(g[j] + bounded(lam * word(value)))
        support.append({"row": i, "lambda": pair(lam), "identity": dict(identity)})
        key = winner, rival
        bucket = semantic.setdefault(key, {"rows": 0, "lambda_sum": Fraction()})
        bucket["rows"] += 1
        bucket["lambda_sum"] = bounded(bucket["lambda_sum"] + lam)
        state.update(rows_completed=len(support), alpha_partial=alpha)
        budget()
    norms = [bounded(sum((bounded(x*x) for x in g[k*WIDTH:(k+1)*WIDTH]), Fraction()))
             for k in range(3)]
    beta = bounded(sum(norms, Fraction()))
    if beta <= 0:
        raise ValueError("this original certificate has a nonzero exact dual vector")
    lower = bounded(alpha - beta/2)
    channels = [{"action": ACTIONS[k+1], "columns": [k*WIDTH, (k+1)*WIDTH],
                 "squared_norm": pair(norms[k]), "squared_norm_share": pair(norms[k]/beta),
                 "nonzero_coordinates": sum(x != 0 for x in g[k*WIDTH:(k+1)*WIDTH])}
                for k in range(3)]
    aggregate = {"alpha": pair(alpha), "beta": pair(beta), "dual_lower_bound": pair(lower),
                 "positive_rows": len(support),
                 "unique_decisions": len({(x["identity"]["world_index"], x["identity"]["node"],
                                          x["identity"]["winner"]) for x in support}),
                 "channels": channels, "semantic_comparisons": [
                     {"winner": ACTIONS[w], "rival": ACTIONS[r], "rows": v["rows"],
                      "lambda_sum": pair(v["lambda_sum"])}
                     for (w, r), v in sorted(semantic.items())]}
    if sum((unpack(x["squared_norm_share"]) for x in channels), Fraction()) != 1:
        raise ArithmeticError("exact block partition")
    state["all_positive_rows_completed"] = True
    budget()
    return aggregate, {"g": [pair(x) for x in g], "positive_multipliers": support}


def same_old_certificate(aggregate, alpha, beta, lower):
    if (unpack(aggregate["alpha"]) != unpack(alpha) or
            unpack(aggregate["beta"]) != unpack(beta) or
            unpack(aggregate["dual_lower_bound"]) != unpack(lower)):
        raise ValueError("unchanged original alpha/beta/L identity")
