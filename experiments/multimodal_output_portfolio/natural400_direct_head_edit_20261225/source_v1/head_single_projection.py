"""Finite exact solvers for explicitly restricted single-feature problems.

The numeric solver supports an arbitrary in-box anchor and diagonal metric.
The text construction supports a zero anchor with the same 17-word metric for
each character. It is not a general multi-row 1598-dimensional QP solver.
"""
from fractions import Fraction as Q
from head_edit_contracts import BOX, AUGMENTED, ACTIVE_TEXT, FeatureRow, sparse
from head_edit_certificates import Solution, Farkas, Budget, problem_sha


def _admit(qp, row, budget):
    qp.validate()
    if type(row) is not FeatureRow or type(budget) is not Budget:
        raise TypeError("Explicit feature row and arithmetic budget required")
    if len(qp.provenance) != 1 or any(qp.provenance[0].get(k) != v
                                   for k, v in row.binding().items()):
        raise ValueError("Single feature provenance differs")
    return row.exact()


def numeric_single(qp, row, budget):
    a = _admit(qp, row, budget)
    if len(qp.variables) != AUGMENTED or not 1 <= len(qp.constraints) <= 2:
        raise ValueError("One or two collinear bounds on one 17-word row required")
    lower = upper = lower_id = upper_id = None
    for i, r in enumerate(qp.constraints):
        if r.terms == sparse(a) and upper_id is None:
            upper, upper_id = r.rhs, i
        elif r.terms == sparse(tuple(-v for v in a)) and lower_id is None:
            lower, lower_id = -r.rhs, i
        else:
            raise ValueError("Not the declared single-row slab")
    n, m = AUGMENTED, len(qp.constraints)
    minval = budget.total(budget.mul(v, -BOX if v >= 0 else BOX) for v in a)
    maxval = -minval
    dual = [Q(0)]*m
    ld, ud = [Q(0)]*n, [Q(0)]*n
    if lower is not None and upper is not None and lower > upper:
        dual[lower_id] = dual[upper_id] = Q(1)
        return Farkas(problem_sha(qp), tuple(dual), tuple(ld), tuple(ud))
    if lower is not None and lower > maxval:
        dual[lower_id] = Q(1)
        for j, v in enumerate(a):
            if v >= 0: ud[j] = v
            else: ld[j] = -v
        return Farkas(problem_sha(qp), tuple(dual), tuple(ld), tuple(ud))
    if upper is not None and upper < minval:
        dual[upper_id] = Q(1)
        for j, v in enumerate(a):
            if v >= 0: ld[j] = v
            else: ud[j] = -v
        return Farkas(problem_sha(qp), tuple(dual), tuple(ld), tuple(ud))
    old_value = budget.total(budget.mul(v, w) for v, w in zip(a, qp.anchor))
    if (lower is None or old_value >= lower) and (upper is None or old_value <= upper):
        return Solution(problem_sha(qp), qp.anchor, tuple(dual), tuple(ld), tuple(ud),
                        "already_feasible_zero_change")
    target = lower if lower is not None and old_value < lower else upper
    bound_id = lower_id if lower is not None and old_value < lower else upper_id
    knots = set()
    for j, v in enumerate(a):
        if v:
            for bound in (-BOX, BOX):
                knots.add(budget.div(budget.mul(budget.add(bound, -qp.anchor[j]),
                                                qp.metric_diagonal[j]), v))
    ordered = sorted(knots)
    if not ordered: raise ValueError("Bias makes this case unreachable")
    def words(lam):
        return tuple(min(BOX, max(-BOX, budget.add(qp.anchor[j],
                      budget.div(budget.mul(lam, a[j]), qp.metric_diagonal[j]))))
                     for j in range(n))
    def value(w):
        return budget.total(budget.mul(v, x) for v, x in zip(a, w))
    found, lam, candidate = False, None, None
    previous = None
    for knot in ordered:
        current_words = words(knot)
        current_value = value(current_words)
        if current_value == target:
            lam, candidate, found = knot, current_words, True
            break
        if previous is not None and previous[1] < target < current_value:
            left, left_value = previous
            ratio = budget.div(budget.add(target, -left_value),
                               budget.add(current_value, -left_value))
            lam = budget.add(left, budget.mul(ratio, budget.add(knot, -left)))
            candidate, found = words(lam), True
            break
        previous = knot, current_value
    if not found:
        raise RuntimeError("No finite breakpoint witness; not an infeasibility claim")
    if (bound_id == lower_id and lam < 0) or (bound_id == upper_id and lam > 0):
        raise ArithmeticError("Projection multiplier has the wrong sign")
    dual[bound_id] = lam if bound_id == lower_id else -lam
    for j, x in enumerate(candidate):
        residual = budget.add(budget.mul(lam, a[j]),
                              -budget.mul(qp.metric_diagonal[j],
                                          budget.add(x, -qp.anchor[j])))
        if x == BOX: ud[j] = residual
        elif x == -BOX: ld[j] = -residual
        elif residual: raise ArithmeticError("Interior projection stationarity")
    return Solution(problem_sha(qp), candidate, tuple(dual), tuple(ld), tuple(ud),
                    "finite_sorted_breakpoints_box_projection")


def text_zero_anchor(qp, row, budget):
    a = _admit(qp, row, budget)
    if qp.kind != "text_inner" or any(qp.anchor) or len(qp.constraints) != ACTIVE_TEXT-1:
        raise ValueError("Only one positive-margin zero-anchor text problem is supported")
    n = ACTIVE_TEXT * AUGMENTED
    if len(qp.variables) != n:
        raise ValueError("Complete 94-character variable layout required")
    diagonal = qp.metric_diagonal[:AUGMENTED]
    if any(qp.metric_diagonal[k*AUGMENTED:(k+1)*AUGMENTED] != diagonal
           for k in range(ACTIVE_TEXT)):
        raise ValueError("This closed form requires a common metric across characters")
    target = qp.provenance[0].get("target")
    margin = qp.provenance[0].get("margin")
    if type(target) is not int or not 33 <= target < 127 or type(margin) is not Q or margin <= 0:
        raise ValueError("Admitted target and positive margin required")
    c = budget.total(budget.div(budget.mul(v, v), d) for v, d in zip(a, diagonal))
    lam = budget.div(margin, budget.mul(Q(ACTIVE_TEXT), c))
    words = []
    for char in range(33, 127):
        factor = budget.mul(Q(ACTIVE_TEXT-1 if char == target else -1), lam)
        words.extend(budget.div(budget.mul(factor, v), d) for v, d in zip(a, diagonal))
    if any(abs(x) > BOX for x in words):
        raise RuntimeError("Closed form hits the box; general text solver remains required")
    return Solution(problem_sha(qp), tuple(words), (lam,)*(ACTIVE_TEXT-1),
                    (Q(0),)*n, (Q(0),)*n, "single_feature_zero_anchor_symmetric_text")
