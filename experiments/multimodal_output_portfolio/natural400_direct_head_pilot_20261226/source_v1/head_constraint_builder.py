"""Callable source-only construction of conditional head-edit QPs.

No file access, fitting, QP solve, head forward, hard compose or CE evaluation.
Rows must already be bound externally to retained full400 features and an
input-only admitted missing-position mask. This module does not certify that
provenance merely from a caller's string identifier.
"""
from fractions import Fraction as Q
from head_edit_contracts import (
    AUGMENTED, ACTIVE_TEXT, ASCII_FIRST, ASCII_STOP, TEXT_POSITIONS, BOX,
    OUTPUT_LENGTHS, QP, SparseRow, admitted_rows, objective_words, rational, sparse)
from head_quantization import numeric_cell, DEFAULT_QUANTIZER_GUARD, DEFAULT_TEXT_MARGIN
from head_atanh_enclosure import enclose_atanh


def numeric_qp(mode, offset, rows, targets, anchor_words, diagonal, *,
               kind="inner", guard=DEFAULT_QUANTIZER_GUARD):
    """One numeric coordinate, shared 17-word head, selected missing rows.

    inner: positive quantizer guard plus inward-safe inverse bounds.
    outer: zero guard and outward-safe closed relaxation of the exact cells.
    An infeasible inner problem is not an infeasibility certificate for the
    original quantizer. An outer witness is not a valid repaired output.
    """
    if type(mode) is not int or mode not in OUTPUT_LENGTHS:
        raise ValueError("Numeric mode required")
    if type(offset) is not int or not 0 <= offset < OUTPUT_LENGTHS[mode]:
        raise ValueError("Original output coordinate required")
    if kind not in ("inner", "outer"):
        raise ValueError("Explicit inner or outer construction")
    guard = rational(guard, "guard")
    if kind == "inner" and not 0 < guard < Q(1, 2):
        raise ValueError("Inner construction requires predeclared positive guard")
    if kind == "outer" and guard != 0:
        raise ValueError("Outer relaxation must use original zero-guard cells")
    features = admitted_rows(rows)
    if type(targets) is not tuple or len(targets) != len(rows):
        raise ValueError("One explicit integer target per selected missing row")
    old, metric = objective_words(anchor_words, diagonal, AUGMENTED)
    constraints, provenance, certificates = [], [], []
    for row, a, target in zip(rows, features, targets):
        cell = numeric_cell(mode, target, guard)
        provenance.append({**row.binding(), "mode": mode, "offset": offset,
                           "target": target, "cell": vars(cell)})
        if not cell.lower_is_unbounded_preactivation():
            cert = enclose_atanh(cell.y_lower)
            bound = cert.upper if kind == "inner" else cert.lower
            constraints.append(SparseRow(sparse(tuple(-x for x in a)), -bound,
                                         row.identifier + ":lower"))
            certificates.append({"row": row.identifier, "side": "lower", **vars(cert)})
        if not cell.upper_is_unbounded_preactivation():
            cert = enclose_atanh(cell.y_upper)
            bound = cert.lower if kind == "inner" else cert.upper
            constraints.append(SparseRow(sparse(a), bound, row.identifier + ":upper"))
            certificates.append({"row": row.identifier, "side": "upper", **vars(cert)})
    variables = tuple("weight:" + str(j) for j in range(16)) + ("bias",)
    return QP("numeric_" + kind, variables, old, metric,
              (-BOX,) * AUGMENTED, (BOX,) * AUGMENTED, tuple(constraints),
              tuple(provenance), tuple(certificates)).validate()


def text_qp(position, rows, targets, active_anchor_words, diagonal, *,
            kind="inner", margin=DEFAULT_TEXT_MARGIN):
    """One character position, 94 interacting character heads (1598 variables).

    Active anchor layout is ASCII-major: original sixteen weights then bias.
    All 163 unconsumed logits at this position must remain byte-identical in the
    later materializer. Unselected character positions likewise remain fixed.
    """
    if type(position) is not int or not 0 <= position < TEXT_POSITIONS:
        raise ValueError("Original text position required")
    if kind not in ("inner", "outer"):
        raise ValueError("Explicit inner or outer text construction")
    margin = rational(margin, "text margin")
    if (kind == "inner" and margin <= 0) or (kind == "outer" and margin != 0):
        raise ValueError("Positive sufficient margin or zero-margin necessary relaxation")
    features = admitted_rows(rows)
    if (type(targets) is not tuple or len(targets) != len(rows)
            or any(type(t) is not int or not ASCII_FIRST <= t < ASCII_STOP for t in targets)):
        raise ValueError("Only the 94 consumed ASCII target bytes are allowed")
    n = ACTIVE_TEXT * AUGMENTED
    old, metric = objective_words(active_anchor_words, diagonal, n)
    variables = tuple(str(c) + ":" + ("bias" if j == 16 else "weight:" + str(j))
                      for c in range(ASCII_FIRST, ASCII_STOP) for j in range(AUGMENTED))
    constraints, provenance = [], []
    for row, a, target in zip(rows, features, targets):
        provenance.append({**row.binding(), "position": position, "target": target,
                           "kind": kind, "margin": margin})
        for competitor in range(ASCII_FIRST, ASCII_STOP):
            if competitor == target:
                continue
            terms = []
            for char, sign in ((competitor, Q(1)), (target, Q(-1))):
                start = (char - ASCII_FIRST) * AUGMENTED
                terms.extend((start + j, sign * x) for j, x in enumerate(a) if x)
            constraints.append(SparseRow(tuple(sorted(terms)), -margin,
                               row.identifier + ":beats:" + str(competitor)))
    return QP("text_" + kind, variables, old, metric,
              (-BOX,) * n, (BOX,) * n, tuple(constraints),
              tuple(provenance), ()).validate()
