"""Unexecuted, bounded exact active-set proposer; not a model/BP optimizer.
It yields durable-ready intents/returns. A separately reviewed owner must preserve
every yielded event and enforce actual CPU/wall/output bounds. No file IO here.
"""
from fractions import Fraction
from .primary12_algebra import (
    DIM, BoundStop, need, bounded, add, mul, dot, vector,
    validate_domain, slacks, objective)

def divide(x, y):
    need(y != 0, "Zero pivot/denominator")
    return bounded(x/y, True)

def solve_square(matrix, rhs):
    """Deterministic exact Gauss-Jordan, dimension <=24; no SVD/pseudoinverse."""
    n = len(matrix)
    need(1 <= n <= 2*DIM and len(rhs) == n, "Bounded square system")
    need(all(len(row) == n for row in matrix), "Square matrix")
    a = [[bounded(x, True) for x in row]+[bounded(b, True)]
         for row, b in zip(matrix, rhs)]
    for col in range(n):
        pivot = next((i for i in range(col,n) if a[i][col] != 0), None)
        need(pivot is not None, "ALGORITHM_LINEAR_SYSTEM_SINGULAR_NOT_INFEASIBLE")
        a[col], a[pivot] = a[pivot], a[col]
        scale = a[col][col]
        a[col] = [divide(x, scale) for x in a[col]]
        for i in range(n):
            if i == col or a[i][col] == 0:
                continue
            factor = a[i][col]
            a[i] = [add(x, -mul(factor,y)) for x,y in zip(a[i],a[col])]
    return tuple(a[i][-1] for i in range(n))

def direction(rows, point, working, obj):
    zero, one = Fraction(), Fraction(1)
    quadratic = obj["kind"] == "MIN_PARENT_POSTERIOR_WEIGHTED_L2"
    diagonal = obj["diagonal"] if quadratic else tuple(one for _ in range(DIM))
    grad = tuple(add(mul(obj["diagonal"][j],point[j]),obj["linear"][j])
                 for j in range(DIM))
    k = len(working)
    need(k <= DIM, "Independent working set bound")
    matrix = []
    for j in range(DIM):
        matrix.append(tuple(diagonal[j] if j == q else zero for q in range(DIM))
                      +tuple(-rows[i]["coefficients"][j] for i in working))
    for i in working:
        matrix.append(rows[i]["coefficients"]+tuple(zero for _ in working))
    answer = solve_square(tuple(matrix),
                          tuple(-x for x in grad)+tuple(zero for _ in working))
    p, lam = answer[:DIM], answer[DIM:]
    need(all(dot(rows[i]["coefficients"],p) == 0 for i in working),
         "Working-set direction residual")
    # This is the analytic objective identity, not a model gradient.
    need(dot(grad,p) == -sum((mul(diagonal[j],mul(p[j],p[j]))
                              for j in range(DIM)),zero),
         "Projected descent identity")
    return p, lam

def propose_events(domain, kind, *, max_iterations=64):
    """Finite attempt; degeneration/bit caps return incomplete, never infeasible.

    The caller must consume this generator once, journal every yielded event,
    and independently verify a final KKT candidate. Abandoning it is incomplete.
    """
    need(type(max_iterations) is int and 1 <= max_iterations <= 64,
         "Predeclared iteration budget")
    rows = validate_domain(domain)
    obj = objective(domain, kind)
    point, working = domain["a0"], []
    need(all(x >= 0 for x in slacks(domain, point)), "Frozen start not feasible")
    counts = dict(iterations_started=0,linear_system_attempts=0,
                  linear_system_returns=0,feasibility_row_checks_completed=len(rows),
                  direction_row_dots_completed=0,steps_completed=0,
                  working_rows_added=0,working_rows_removed=0)
    def event(phase, **values):
        return dict(schema="hepta.primary12.active-set-event.v1",kind=kind,phase=phase,
                    counts=dict(counts),**values)
    yield event("STARTED", point=point, working_names=())
    try:
        for iteration in range(max_iterations):
            counts["iterations_started"] += 1
            counts["linear_system_attempts"] += 1
            yield event("LINEAR_SYSTEM_INTENT", iteration=iteration,
                        point=point, working_names=tuple(rows[i]["name"] for i in working),
                        dimension=DIM+len(working))
            p, lam = direction(rows, point, tuple(working), obj)
            counts["linear_system_returns"] += 1
            yield event("LINEAR_SYSTEM_RETURNED", iteration=iteration,
                        zero_direction=all(x == 0 for x in p))
            if all(x == 0 for x in p):
                bad = [i for i,l in zip(working,lam) if l < 0]
                if not bad:
                    multipliers = {rows[i]["name"]:bounded(l) for i,l in zip(working,lam) if l != 0}
                    yield event("TERMINAL", status="KKT_CANDIDATE_REQUIRES_INDEPENDENT_CHECK",
                                point=point, multipliers=multipliers,
                                physical_candidate_materialized=False,
                                actual_readout_checked=False)
                    return
                remove = min(bad)
                working.remove(remove)
                counts["working_rows_removed"] += 1
                yield event("WORKING_ROW_REMOVED", name=rows[remove]["name"])
                continue
            current_slacks = slacks(domain, point)
            counts["feasibility_row_checks_completed"] += len(rows)
            need(all(x >= 0 for x in current_slacks), "Internal feasibility failure")
            candidates = []
            for j,row in enumerate(rows):
                v = dot(row["coefficients"],p)
                counts["direction_row_dots_completed"] += 1
                if v < 0:
                    need(j not in working, "Tangent row became blocking")
                    candidates.append((divide(current_slacks[j],-v),j))
            quadratic = kind == "MIN_PARENT_POSTERIOR_WEIGHTED_L2"
            if quadratic:
                step, blocker = Fraction(1), None
                if candidates:
                    first = min(candidates)
                    if first[0] <= 1:
                        step, blocker = first
            else:
                need(bool(candidates), "Bounded-domain contradiction, not unbounded proof")
                step, blocker = min(candidates)
            need(step >= 0, "Negative feasible step")
            trial = tuple(add(x,mul(step,y)) for x,y in zip(point,p))
            vector(trial)
            next_slacks = slacks(domain, trial)
            counts["feasibility_row_checks_completed"] += len(rows)
            need(all(x >= 0 for x in next_slacks), "Exact feasible step rejected")
            point = trial
            if blocker is not None:
                need(next_slacks[blocker] == 0 and blocker not in working,
                     "New blocking row must be active and new")
                # G_blocker p<0 but G_W p=0 proves linear independence.
                working.append(blocker);working.sort()
                need(len(working) <= DIM, "Independent working-set overflow")
                counts["working_rows_added"] += 1
            counts["steps_completed"] += 1
            yield event("FEASIBLE_STEP", iteration=iteration,step=step,point=point,
                        blocker=None if blocker is None else rows[blocker]["name"],
                        working_names=tuple(rows[i]["name"] for i in working))
        yield event("TERMINAL",status="NOT_CHECKED_ITERATION_LIMIT",point=point,
                    mathematical_infeasibility_claimed=False,
                    physical_candidate_materialized=False)
    except BoundStop as error:
        yield event("TERMINAL",status="NOT_CHECKED_SIZE_LIMIT",message=str(error),
                    point=point,mathematical_infeasibility_claimed=False,
                    physical_candidate_materialized=False)
    except (ValueError,ZeroDivisionError) as error:
        yield event("TERMINAL",status="SOURCE_OR_ALGORITHM_FAILURE",message=str(error),
                    point=point,mathematical_infeasibility_claimed=False,
                    physical_candidate_materialized=False)
