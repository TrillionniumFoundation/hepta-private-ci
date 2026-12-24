"""Exact origin-feasible Bland dictionary, adapted from the frozen three-row kernel."""
from vertex_lp_work import ZERO, ONE, Incomplete, PIVOT_CAP, clean, subtract_multiple, need, record


def solve(coefficients, rhs, objective, work, reserve, emit, progress):
    n, m = len(objective), len(rhs)
    need(m == len(coefficients) and 1 <= n <= 193 and m <= 449
         and all(type(r) is dict and all(type(j) is int and 0 <= j < n for j in r)
                 for r in coefficients)
         and all(value >= 0 for value in rhs), "bounded_origin_feasible_dictionary")
    reservation = {"phase": "dictionary_initialization", "rows": m, "variables": n,
                   "registered_scalar_upper": 0}
    progress.update(active_reservation=reservation)
    reserve(reservation)
    for r in coefficients:
        for a in r.values():
            work.checked(a)
    for a in list(rhs) + list(objective):
        work.checked(a)
    tableau = [clean(dict(r)) for r in coefficients]
    rhs, basic, reduced = list(rhs), list(range(n, n+m)), clean(dict(enumerate(objective)))
    value, pivots = ZERO, 0
    progress.update(status="initialized", completed_pivots=0, basic_variables=list(basic),
                    current_objective=record(value))
    progress.pop("active_reservation", None)
    while True:
        work.checkpoint()
        eligible = [j for j, coefficient in reduced.items() if coefficient > 0]
        if not eligible:
            break
        if work.completed_pivots >= PIVOT_CAP:
            raise Incomplete("pivot_cap")
        entering = min(eligible)
        upper = 2*(m+1)*(n+2) + 2*n + m + 16
        reservation = {"phase": "dictionary_pivot", "pivot": pivots, "entering": entering,
                       "registered_scalar_upper": upper}
        progress.update(status="pivot_reserved", active_reservation=reservation)
        reserve(reservation)
        options = []
        for i, old in enumerate(tableau):
            divisor = old.get(entering, ZERO)
            if divisor > 0:
                options.append((work.div(rhs[i], divisor), basic[i], i))
        need(options, "finite_box_subproblem_cannot_be_unbounded")
        ratio, leaving, selected = min(options)
        divisor = tableau[selected][entering]
        replacement = {j:work.div(a, divisor) for j,a in tableau[selected].items() if j != entering}
        replacement[leaving] = work.div(ONE, divisor)
        replacement, new_rhs = clean(replacement), work.div(rhs[selected], divisor)
        following, following_rhs = [], []
        for i, old in enumerate(tableau):
            work.checkpoint()
            if i == selected:
                following.append(replacement)
                following_rhs.append(new_rhs)
                continue
            multiplier = old.get(entering, ZERO)
            retained = {j:a for j,a in old.items() if j != entering}
            if multiplier:
                following.append(subtract_multiple(retained, multiplier, replacement, work))
                following_rhs.append(work.sub(rhs[i], work.mul(multiplier, new_rhs)))
            else:
                following.append(retained)
                following_rhs.append(rhs[i])
        coefficient = reduced[entering]
        next_reduced = subtract_multiple({j:a for j,a in reduced.items() if j != entering},
                                         coefficient, replacement, work)
        next_value = work.sub(value, work.mul(work.neg(coefficient), new_rhs))
        next_basic = list(basic)
        next_basic[selected] = entering
        need(len(set(next_basic)) == m and all(v >= 0 for v in following_rhs)
             and next_value >= value and all(not set(r) & set(next_basic) for r in following)
             and not set(next_reduced) & set(next_basic), "exact_dictionary_invariants")
        tableau, rhs, basic, reduced, value = following, following_rhs, next_basic, next_reduced, next_value
        pivots += 1
        work.completed_pivots += 1
        event = {"index":pivots-1, "entering":entering, "leaving":leaving,
                 "step":record(ratio), "objective":record(value), "arithmetic":work.report()}
        progress.update(status="pivot_complete", completed_pivots=pivots,
                        last_pivot=event, basic_variables=list(basic), current_objective=record(value))
        progress.pop("active_reservation", None)
        emit(event)
    solution = dict(zip(basic, rhs, strict=True))
    point = tuple(solution.get(j, ZERO) for j in range(n))
    dual = tuple(work.neg(reduced.get(n+i, ZERO)) for i in range(m))
    need(all(v >= 0 for v in point) and all(v >= 0 for v in dual),
         "terminal_nonnegative_variables_and_duals")
    need(work.dot(objective, point) == value, "terminal_objective_identity")
    work.checkpoint()
    progress.update(status="terminal_dictionary", complete=True)
    return point, dual, value, pivots
