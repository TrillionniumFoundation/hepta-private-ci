"""Sufficient whole-domain continuation-order proof for a shared bias shift.

Exact rational analysis only; failure of this sufficient test means not proved.
No actual bias candidates, forwards, world PMFs or parameter writes.
"""
from fractions import Fraction
from rn64_reference import ContractError, _word, decode_word
from threshold import _scale


def continuation_rank_lock(u3, bias3, old_action, legal_q, exponent):
    if (type(u3) is not tuple or type(bias3) is not tuple
            or len(u3) != 3 or len(bias3) != 3):
        raise ContractError("three u and bias words required as tuples")
    u = tuple(decode_word(_word(w)) for w in u3)
    bias = tuple(decode_word(_word(w)) for w in bias3)
    A, last_word = _scale(exponent)
    if any(abs(v) > A for v in u + bias):
        raise ContractError("rank-lock words exceed common finite scale")
    if (type(legal_q) is not tuple or not 1 <= len(legal_q) <= 3
            or any(type(a) is not int or a not in (1, 2, 3) for a in legal_q)
            or tuple(sorted(set(legal_q))) != legal_q):
        raise ContractError("nonempty sorted unique continuation actions required")
    if type(old_action) is not int or old_action not in legal_q:
        raise ContractError("old action must be a legal continuation")
    # First exact input magnitude <= 9*A; second <= 10*A.
    # Each RN error <= 2^-53*|exact input| + 2^-1075.
    error = 19 * A / (1 << 53) + Fraction(1, 1 << 1074)
    center = tuple(x + y for x, y in zip(u, bias))
    winner = old_action - 1
    rows = []
    for other in legal_q:
        if other == old_action:
            continue
        j = other - 1
        strict = other < old_action
        margin = center[winner] - center[j]
        robust = margin > 2 * error if strict else margin >= 2 * error
        # Componentwise monotonicity yields >=, so only a smaller tie index can
        # use it without an additional strict separation argument.
        dominance = (not strict and u[winner] >= u[j] and bias[winner] >= bias[j])
        basis = ("uniform_rounding_margin" if robust else
                 "componentwise_monotonicity" if dominance else "not_proved")
        rows.append({"other":other,"strict_required":strict,"exact_center_margin":margin,
                     "pair_error_bound":2*error,"uniform_margin_pass":robust,
                     "componentwise_dominance_pass":dominance,"proof_basis":basis,
                     "proved":robust or dominance})
    return {"whole_domain_continuation_order_proved":all(r["proved"] for r in rows),
            "parameter_first_word":0,"parameter_last_word":last_word,
            "old_action":old_action,"legal_q":legal_q,"component_error_bound":error,
            "comparisons":tuple(rows),"RN_operations_executed":0,
            "model_calls":0,"parameter_writes":0,"quality_evaluated":False,
            "scope":"specified two-RN program on supplied fixed u and bias words"}
