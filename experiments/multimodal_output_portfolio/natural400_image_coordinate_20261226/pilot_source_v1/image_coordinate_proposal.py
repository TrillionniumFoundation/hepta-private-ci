"""Finite shared-image-coordinate proposal. Draft; no bank/model/codec/adoption.

The caller must authenticate the live owner, complete actual eight-row scores,
target law and input-only masks; public Python fields alone are not provenance.
"""
from dataclasses import dataclass
from fractions import Fraction as Q
import math
from constant_image_proposal import admit_rows, evaluate_code

COORDINATES = (792, 795, 888, 891)
MAX_STEPS = 2
SCORES_PER_STEP = 1 + 256 * len(COORDINATES)

@dataclass(frozen=True)
class State:
    rows_by_coordinate: tuple
    owner_identity: str
    actual_tree_identity: str
    target_law_identity: str
    baseline_binding_identity: str

def _hex(value):
    if type(value) is not str or len(value) != 64 or any(c not in "0123456789abcdef" for c in value):
        raise ValueError("Complete identity required")
    return value

def admit(state):
    if type(state) is not State or type(state.rows_by_coordinate) is not tuple:
        raise TypeError("Exact fixed coordinate state")
    if len(state.rows_by_coordinate) != len(COORDINATES):
        raise ValueError("All four predeclared coordinates")
    for name in ("owner_identity", "actual_tree_identity", "target_law_identity", "baseline_binding_identity"):
        _hex(getattr(state, name))
    base = None
    for rows in state.rows_by_coordinate:
        admit_rows(rows)
        if not all(row.missing is True for row in rows):
            raise ValueError("All eight input masks must contain every coordinate")
        common = tuple((r.image_q, r.other_q, r.fee) for r in rows)
        if base is None:
            base = common
        elif common != base:
            raise ValueError("Same complete incumbent image/other qualities and fees")
    for i in range(8):
        total_sse = (1 - state.rows_by_coordinate[0][i].image_q) * (3072 * 255 * 255)
        selected = sum((rows[i].old_code-rows[i].target_code)**2 for rows in state.rows_by_coordinate)
        rest = total_sse - selected
        if rest.denominator != 1 or not 0 <= rest <= (3072-len(COORDINATES))*255*255:
            raise ValueError("The four distinct coordinate contributions require one consistent image SSE")
    return state

def _rows_binding(rows):
    def qword(q):
        return str(q.numerator) + "/" + str(q.denominator)
    return tuple((qword(r.image_q), tuple(qword(x) for x in r.other_q),
                  r.old_code, r.target_code, r.missing, qword(r.fee)) for r in rows)

def entries():
    return ((None, None),) + tuple((j, c) for j in range(len(COORDINATES)) for c in range(256))

def evaluate_entry(state, entry, *, exp, fsum):
    admit(state)
    if type(entry) is not tuple or len(entry) != 2:
        raise TypeError("Exact coordinate/code entry")
    j, code = entry
    if j is None:
        if code is not None:
            raise ValueError("Incumbent has no coordinate or code")
    elif (type(j) is not int or not 0 <= j < len(COORDINATES)
          or type(code) is not int or not 0 <= code <= 255):
        raise ValueError("Fixed coordinate ordinal and integer code")
    rows = state.rows_by_coordinate[0 if j is None else j]
    value = evaluate_code(rows, code, exp=exp, fsum=fsum)
    return {"schema": "natural400.image-coordinate.score.draft.v1",
            "entry": entry, "coordinate": None if j is None else COORDINATES[j],
            **{k: getattr(state, k) for k in ("owner_identity", "actual_tree_identity",
                "target_law_identity", "baseline_binding_identity")},
            "score": value, "adoption_performed": False}

def select_completed(state, scores):
    """Minimum retained F64 moment, incumbent first on a tie; no exp/log."""
    admit(state)
    order = entries()
    if type(scores) is not tuple or len(scores) != len(order):
        raise ValueError("Incumbent plus all1024 ordered coordinate/code returns")
    moments = []
    for item, entry in zip(scores, order):
        j, code = entry
        if (type(item) is not dict or item.get("schema") != "natural400.image-coordinate.score.draft.v1"
                or type(item.get("entry")) is not tuple or item.get("entry") != entry
                or (j is not None and any(type(v) is not int for v in item["entry"]))
                or item.get("coordinate") != (None if j is None else COORDINATES[j])
                or any(item.get(k) != getattr(state, k) for k in
                       ("owner_identity", "actual_tree_identity", "target_law_identity",
                        "baseline_binding_identity"))):
            raise ValueError("Same retained incumbent, law and exact ordered entry")
        value = item.get("score")
        rows = state.rows_by_coordinate[0 if j is None else j]
        if (type(value) is not dict or value.get("schema") != "natural400.constant-image-code.score.v1"
                or value.get("code") != code or (code is not None and type(value.get("code")) is not int)
                or value.get("rows_binding") != _rows_binding(rows)
                or value.get("context_weight") != Q(1, 8) or value.get("eta") != 4
                or value.get("exp_returns") != 8 or value.get("fsum_returns") != 1):
            raise ValueError("Same-eight quality/code/fee binding")
        terms = value.get("terms")
        if (type(terms) is not tuple or len(terms) != 8
                or any(type(v) is not float or not math.isfinite(v) or v <= 0 for v in terms)):
            raise ValueError("Eight positive actual F64 terms")
        for key in ("moment", "fsum"):
            v = value.get(key)
            if type(v) is not float or not math.isfinite(v) or v <= 0:
                raise ValueError("Positive finite actual F64 reduction")
        if value["moment"] != value["fsum"] / 8.0:
            raise ValueError("Fixed eight-row reduction")
        moments.append(value["moment"])
    chosen = min(range(len(order)), key=lambda i: (moments[i], i))
    entry = order[chosen]
    return {"schema": "natural400.image-coordinate.proposal.draft.v1",
            "status": "retain_incumbent" if chosen == 0 else "unadopted_pair_proposal",
            "selected_score_index": chosen, "entry": entry,
            "coordinate": None if chosen == 0 else COORDINATES[entry[0]],
            "incumbent_score_index": 0, "all_scores_returned": len(scores),
            "exp_returns": 8 * len(scores), "fsum_returns": len(scores),
            "selected_moment": moments[chosen], "incumbent_moment": moments[0],
            "tie_rule": "incumbent, then frozen coordinate order, then smaller code",
            "ideal_real_minimum_claimed": False,
            "hard_owner_generation_or_acceptance_performed": False,
            "next_state_requires_complete_actual_hard_return": True}
