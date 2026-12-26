"""One constant image-code proposal on exactly eight retained rows.

No bank/model/codec calls, no parameter edit and no acceptance decision.
Caller retains each primitive return and the complete evaluate_code return.
"""
from dataclasses import dataclass
from fractions import Fraction as Q
import math

IMAGE_DENOMINATOR = 3072 * 255 * 255
EXPECTED_EVALUATIONS = 257
EXPECTED_EXP_TERMS = 2056
EXPECTED_FSUM_CALLS = 257

@dataclass(frozen=True)
class Row:
    image_q: Q
    other_q: tuple
    old_code: int
    target_code: int
    missing: bool
    fee: Q

def _qword(value):
    return str(value.numerator) + "/" + str(value.denominator)

def admit_rows(rows):
    if type(rows) is not tuple or len(rows) != 8:
        raise ValueError("Exactly eight ordered rows")
    for row in rows:
        if type(row) is not Row or type(row.other_q) is not tuple or len(row.other_q) != 3:
            raise TypeError("Exact Row and three other qualities")
        if type(row.missing) is not bool:
            raise TypeError("Exact missing flag")
        for code in (row.old_code, row.target_code):
            if type(code) is not int or not 0 <= code <= 255:
                raise ValueError("Image codes are integers 0..255; bool is not a code")
        for value in (row.image_q, *row.other_q, row.fee):
            if type(value) is not Q:
                raise TypeError("Exact Fraction qualities and fee")
            if not 0 <= value <= 1:
                raise ValueError("Qualities and fixed fee in [0,1]")
            if max(abs(value.numerator).bit_length(), value.denominator.bit_length()) > 256:
                raise ValueError("Input Fraction bit bound")
        sse = (1 - row.image_q) * IMAGE_DENOMINATOR
        rest = sse - (row.old_code - row.target_code) ** 2
        if sse.denominator != 1 or rest.denominator != 1:
            raise ValueError("Image quality and this coordinate must have integer SSE")
        if not 0 <= rest <= 3071 * 255 * 255:
            raise ValueError("Remaining3071-pixel SSE range")
    return rows

def _binding(rows):
    return tuple((_qword(r.image_q), tuple(map(_qword, r.other_q)),
                  r.old_code, r.target_code, r.missing, _qword(r.fee)) for r in rows)

def evaluate_code(rows, code_or_None, *, exp, fsum):
    """One complete score: eight exp calls, one fsum, no log.

    exp and fsum are required wrappers around the actual selected F64 library
    primitives. They must retain requests/returned values before validation,
    count real attempts and returns, and enforce the caller's deadline/caps.
    A callback/primitive failure propagates; no retry or substitute score.
    """
    admit_rows(rows)
    code = code_or_None
    if code is not None and (type(code) is not int or not 0 <= code <= 255):
        raise ValueError("None is incumbent; otherwise integer code0..255")
    if not callable(exp) or not callable(fsum):
        raise TypeError("Two explicit recorded primitive wrappers")
    exact = []
    for index, row in enumerate(rows):
        q = row.image_q
        if code is not None and row.missing:
            delta = (code - row.target_code) ** 2 - (row.old_code - row.target_code) ** 2
            q -= Q(delta, IMAGE_DENOMINATOR)
        all_q = (q, *row.other_q)
        gross = sum(all_q, Q()) / 8 + min(all_q) / 2
        net = gross - row.fee
        exact.append({"row": index, "image_q": q, "other_q": row.other_q,
                      "joint": gross, "fee": row.fee, "net": net,
                      "exp_argument_exact": -4 * net,
                      "missing": row.missing, "old_code": row.old_code,
                      "target_code": row.target_code})
    arguments = tuple(float(item["exp_argument_exact"]) for item in exact)
    terms = []
    for argument in arguments:
        value = exp(argument)
        if type(value) is not float or not math.isfinite(value) or value <= 0:
            raise FloatingPointError("Positive finite actual float exponential")
        terms.append(value)
    total = fsum(tuple(terms))
    if type(total) is not float or not math.isfinite(total) or total <= 0:
        raise FloatingPointError("Positive finite actual float sum")
    moment = total / 8.0
    return {"schema": "natural400.constant-image-code.score.v1",
            "code": code, "rows_binding": _binding(rows),
            "exact_rows": tuple(exact), "exp_arguments": arguments,
            "exp_arguments_f64_hex": tuple(x.hex() for x in arguments),
            "terms": tuple(terms), "terms_f64_hex": tuple(x.hex() for x in terms),
            "fsum": total, "fsum_f64_hex": total.hex(),
            "moment": moment, "moment_f64_hex": moment.hex(),
            "context_weight": Q(1, 8), "eta": 4,
            "exp_returns": 8, "fsum_returns": 1,
            "meaning": "F64 approximation of the saved exact-row constant-code moment"}

def select_completed(scores):
    """Select only from the already retained incumbent+all256 score returns.

    No exponential/logarithm or model execution occurs here. This function does
    not authenticate external data provenance or arbitrary fabricated records.
    The frozen caller binds actual rows, owners, primitive wrappers and receipts.
    """
    if type(scores) is not tuple or len(scores) != EXPECTED_EVALUATIONS:
        raise ValueError("Incumbent then all256 code scores are required")
    if type(scores[0]) is not dict:
        raise ValueError("Complete incumbent score dictionary")
    binding = scores[0].get("rows_binding")
    if type(binding) is not tuple or len(binding) != 8 or scores[0].get("code") is not None:
        raise ValueError("Complete eight-row incumbent first")
    for position, item in enumerate(scores):
        if type(item) is not dict or item.get("schema") != "natural400.constant-image-code.score.v1":
            raise ValueError("Actual complete score return")
        if item.get("rows_binding") != binding:
            raise ValueError("Same ordered rows, old output, targets, masks and fixed fees")
        if position and (type(item.get("code")) is not int or item["code"] != position - 1):
            raise ValueError("All codes once in ascending order")
        if item.get("eta") != 4 or item.get("context_weight") != Q(1, 8):
            raise ValueError("Same eta and context weighting")
        if item.get("exp_returns") != 8 or item.get("fsum_returns") != 1:
            raise ValueError("All declared primitives returned")
        terms = item.get("terms")
        if type(terms) is not tuple or len(terms) != 8:
            raise ValueError("Eight complete terms")
        if any(type(x) is not float or not math.isfinite(x) or x <= 0 for x in terms):
            raise ValueError("Finite positive saved terms")
        for field in ("fsum", "moment"):
            value = item.get(field)
            if type(value) is not float or not math.isfinite(value) or value <= 0:
                raise ValueError("Finite positive saved moment")
        if item["moment"] != item["fsum"] / 8.0:
            raise ValueError("Saved fixed-weight reduction")
    code = min(range(256), key=lambda c: (scores[c + 1]["moment"], c))
    candidate, incumbent = scores[code + 1], scores[0]
    return {"schema": "natural400.constant-image-code.proposal.v1",
            "status": "unadopted_proposal",
            "selected_code": code, "chosen_score_index": code + 1, "incumbent_score_index": 0,
            "rows_binding": binding,
            "candidate_moment_f64": candidate["moment"],
            "incumbent_moment_f64": incumbent["moment"],
            "saved_F64_moment_strictly_lower": candidate["moment"] < incumbent["moment"],
            "evaluations_returned": EXPECTED_EVALUATIONS,
            "exp_returns": EXPECTED_EXP_TERMS, "fsum_returns": EXPECTED_FSUM_CALLS,
            "tie_rule": "Lowest integer code among equal returned F64 moments",
            "ideal_real_argmin_proved": False, "head_edit_performed": False,
            "hard_generation_or_acceptance_performed": False,
            "fixed_baseline_and_incumbent_fallback_required": True,
            "comparison_scope": "One shared constant image-code subclass on these eight saved rows"}
