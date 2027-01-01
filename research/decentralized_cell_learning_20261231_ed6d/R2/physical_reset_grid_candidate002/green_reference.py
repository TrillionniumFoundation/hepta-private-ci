"""Independent exhaustive reference using Green interval integrals.

It does not call the candidate optimizer, its derivative, positive exponential
series or bisection. Shared primitives are Python Fraction and interval arithmetic.
"""
from fractions import Fraction
from rational_intervals import Arithmetic, Refusal, dyadic_interval_json, interval_json, point


def exhaustive_green_reference(request, meter, rows=None):
    m = Arithmetic(meter)
    scale = 1 << request.grid_bits
    e1 = m.exp_negative_reference(Fraction(1), 48)
    rows = [] if rows is None else rows
    winner = None
    feasible = []
    baseline_feasible = False
    for index in range(scale // 4, scale + 1):
        meter.event("reference_grid_row")
        a = Fraction(index, scale)
        total = m.add(Fraction(1), a)
        age = m.div(Fraction(1), total)
        if m.cmp(age, request.age_cap) > 0:
            rows.append({"index": index, "feasible": False, "reason": "AGE"})
            continue
        ea = m.exp_negative_reference(a, 48)
        egap = m.exp_negative_reference(m.sub(Fraction(1), a), 48)
        first = m.sub_interval(point(a), m.sub_interval(point(1), ea))
        second = m.sub_interval(m.sub_interval(point(1), egap), m.sub_interval(ea, e1))
        low_cycle = m.add_interval(first, second)
        tail_cycle = m.sub_interval(egap, e1)
        low = m.div_positive_interval(low_cycle, point(total))
        tail = m.div_positive_interval(tail_cycle, point(total))
        if m.cmp(tail[0], request.tail_cap) > 0:
            rows.append({"index": index, "feasible": False, "reason": "TAIL",
                         "tail": dyadic_interval_json(tail, meter)})
            continue
        if m.cmp(tail[1], request.tail_cap) > 0:
            raise Refusal("REFERENCE_UNCERTAIN_PROTECTION", str(index))
        value = m.add_interval(m.mul_interval(point(request.low_reward), low),
                               m.mul_interval(point(request.age_reward), point(age)))
        sum_occupancy = m.add_interval(m.add_interval(low, tail), point(age))
        if not sum_occupancy[0] <= 1 <= sum_occupancy[1]:
            raise AssertionError("Green occupancy does not enclose total mass one")
        row = {"index": index, "a": str(a), "feasible": True, "age": str(age),
               "low": dyadic_interval_json(low, meter), "tail": dyadic_interval_json(tail, meter),
               "objective": dyadic_interval_json(value, meter)}
        rows.append(row)
        feasible.append(index)
        baseline_feasible = baseline_feasible or index == request.old_index
        if winner is None:
            winner = (index, value)
            continue
        previous_index, previous_value = winner
        if m.cmp(value[0], previous_value[1]) > 0:
            winner = (index, value)
        elif m.cmp(previous_value[0], value[1]) > 0:
            pass
        elif value[0] == value[1] == previous_value[0] == previous_value[1]:
            rank = lambda k: (k != request.old_index, k)
            if rank(index) < rank(previous_index):
                winner = (index, value)
        else:
            raise Refusal("REFERENCE_UNCERTAIN_ORDER", str(index))
    if winner is None:
        return {"state": "INFEASIBLE", "rows": rows, "selected": None}
    if not baseline_feasible:
        return {"state": "BASELINE_NOT_FEASIBLE", "rows": rows, "selected": None,
                "global_feasible_winner": winner[0]}
    return {"state": "OPTIMAL", "rows": rows, "selected": winner[0],
            "objective": interval_json(winner[1]), "feasible_minimum": feasible[0],
            "feasible_maximum": feasible[-1], "feasible_count": len(feasible)}
