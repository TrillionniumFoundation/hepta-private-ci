"""Full-eight F64 moment ranking, strictly an unadopted proposal.

No log, head edit, codec, bank, or acceptance gate. The frozen future caller
binds exp/fsum to actual library primitives and supplies a synchronous sink.
"""
import math
from text_replace_cohort import prepare_scores

CANDIDATES = 95
EXP_TERMS = 760
FSUM_CALLS = 95


def choose_moments(moments):
    """Ordering only: incumbent first, then ASCII33..126 on exact F64 ties."""
    if type(moments) is not tuple or len(moments) != CANDIDATES:
        raise ValueError("Incumbent and all94 moments required")
    if any(type(x) is not float or not math.isfinite(x) or x <= 0
           for x in moments):
        raise ValueError("Finite positive represented moments")
    return min(range(CANDIDATES), key=lambda i: (moments[i], i))


def _primitive(role, arguments, function, retain, counts):
    next_id = counts[role + "_attempts"] + 1
    retain("primitive_intent", {"role": role, "ordinal": next_id,
            "arguments": arguments, "counts_before": dict(counts)})
    counts[role + "_attempts"] += 1
    try:
        value = function(*arguments)
    except Exception as exc:
        retain("primitive_exception", {"role": role, "ordinal": next_id,
                "exception_type": type(exc).__name__, "message": str(exc),
                "counts": dict(counts)})
        raise
    counts[role + "_returns"] += 1
    retain("primitive_return", {"role": role, "ordinal": next_id,
            "arguments": arguments, "value": value, "counts": dict(counts)})
    if type(value) is not float or not math.isfinite(value) or value <= 0:
        raise FloatingPointError("Finite positive actual primitive return")
    return value


def propose(rows, position, *, exp, fsum, retain):
    """Prepare all exact rows, evaluate all95 moments once, retain, then rank.

    A primitive or sink exception propagates. No retry, partial-menu choice,
    target-dependent position search or alternative owner is constructed.
    F64 ties use returned words; ideal-real argmin and CE acceptance are absent.
    """
    if not all(callable(x) for x in (exp, fsum, retain)):
        raise TypeError("Two explicit primitives and synchronous retainer")
    exact = prepare_scores(rows, position, retain=retain)
    counts = {"exp_attempts": 0, "exp_returns": 0,
              "fsum_attempts": 0, "fsum_returns": 0}
    scores = []
    for candidate in exact["scores"]:
        arguments = tuple(-4.0 * float(row["net"])
                          for row in candidate["exact_rows"])
        terms = tuple(_primitive("exp", (argument,), exp, retain, counts)
                      for argument in arguments)
        total = _primitive("fsum", (terms,), fsum, retain, counts)
        moment = total / 8.0
        returned = {
            "ordinal": candidate["ordinal"], "code": candidate["code"],
            "arguments": arguments,
            "arguments_f64_hex": tuple(x.hex() for x in arguments),
            "terms": terms, "terms_f64_hex": tuple(x.hex() for x in terms),
            "sum": total, "sum_f64_hex": total.hex(),
            "moment": moment, "moment_f64_hex": moment.hex(),
            "primitive_counts": dict(counts),
        }
        retain("f64_candidate_return", returned)
        if not math.isfinite(moment) or moment <= 0:
            raise FloatingPointError("Represented reduced moment")
        scores.append(returned)
    moments = tuple(item["moment"] for item in scores)
    selected = choose_moments(moments)
    result = {
        "schema": "natural400.fixed-text-coordinate.proposal.v1",
        "status": "unadopted_proposal", "position": position,
        "exact_cohort": exact, "f64_scores": tuple(scores),
        "selected_ordinal": selected,
        "selected_code": scores[selected]["code"],
        "selected_moment_f64": moments[selected],
        "incumbent_moment_f64": moments[0],
        "represented_strict_improvement": moments[selected] < moments[0],
        "primitive_counts": dict(counts),
        "tie_rule": "incumbent, then ascending ASCII",
        "ideal_real_argmin_proved": False, "head_edit_performed": False,
        "hard_generation_performed": False, "adoption_authorized": False,
        "historical_B_and_actual_full8_gate_still_required": True,
        "scope": "one fixed byte position and one common ASCII code on saved train8",
    }
    retain("proposal_return", result)
    return result
