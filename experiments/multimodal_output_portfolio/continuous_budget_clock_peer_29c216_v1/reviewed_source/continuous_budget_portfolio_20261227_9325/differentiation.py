"""Exact marginal-value derivatives for the fixed feasible rate polytope."""
from fractions import Fraction as F
from itertools import combinations
from allocator import solve


def _vector(v, n):
    if type(v) is not tuple or len(v) != n or any(type(x) is not F for x in v):
        raise TypeError("Exact, complete marginal direction or cotangent")
    if any(max(abs(x.numerator).bit_length(), x.denominator.bit_length()) > 256 for x in v):
        raise ValueError("Bounded rational derivative input profile")


def _dot(x, y):
    return sum((a * b for a, b in zip(x, y)), F(0))


def _independent_rows(rows, n):
    rows = [list(r) for r in rows if any(r)]
    pivot = 0
    for col in range(n):
        found = next((j for j in range(pivot, len(rows)) if rows[j][col]), None)
        if found is None:
            continue
        rows[pivot], rows[found] = rows[found], rows[pivot]
        divisor = rows[pivot][col]
        rows[pivot] = [x / divisor for x in rows[pivot]]
        for j in range(len(rows)):
            if j != pivot and rows[j][col]:
                factor = rows[j][col]
                rows[j] = [x - factor * y for x, y in zip(rows[j], rows[pivot])]
        pivot += 1
    return tuple(tuple(r) for r in rows[:pivot])


def _solve_positive(matrix, rhs):
    n = len(rhs)
    rows = [list(r) + [b] for r, b in zip(matrix, rhs)]
    for col in range(n):
        # Independent-row Gram matrices under positive weights are SPD.
        divisor = rows[col][col]
        if divisor <= 0:
            raise ArithmeticError("Independent positive Gram pivot required")
        rows[col] = [x / divisor for x in rows[col]]
        for j in range(col + 1, n):
            factor = rows[j][col]
            rows[j] = [x - factor * y for x, y in zip(rows[j], rows[col])]
    result = [F(0)] * n
    for j in range(n - 1, -1, -1):
        result[j] = rows[j][-1] - sum((rows[j][k] * result[k] for k in range(j + 1, n)), F(0))
    return tuple(result)


def _equality_projection(direction, curvature, rows):
    n = len(direction)
    basis = _independent_rows(rows, n)
    free = tuple(h / d for h, d in zip(direction, curvature))
    gram = tuple(tuple(sum((e[k] * f[k] / curvature[k] for k in range(n)), F(0))
                       for f in basis) for e in basis)
    multipliers = _solve_positive(gram, tuple(_dot(e, free) for e in basis))
    return tuple(free[k] - sum((e[k] * lam for e, lam in zip(basis, multipliers)), F(0))
                 / curvature[k] for k in range(n))


def rates_directional(p, direction):
    """One-sided derivative in A, including bound and budget transitions.

    D, resource weights, bounds, budget and activation fee remain fixed.
    This differentiates the continuous optimizer, not the potentially
    discontinuous startup decision's chosen rate vector.
    """
    answer = solve(p)
    n = len(p.marginal)
    _vector(direction, n)
    rates = answer["continuous_rates"]
    gradient = tuple(a - d * r for a, d, r in zip(p.marginal, p.curvature, rates))
    equalities = [gradient]
    inequalities = []
    for i, (r, u) in enumerate(zip(rates, p.upper)):
        axis = tuple(F(int(j == i)) for j in range(n))
        if u == 0:
            equalities.append(axis)
        elif r == 0:
            inequalities.append(tuple(-x for x in axis))
        elif r == u:
            inequalities.append(axis)
    if answer["kkt"]["budget_slack"] == 0:
        inequalities.append(p.resource)
    best = None
    examined = feasible = 0
    for count in range(len(inequalities) + 1):
        for indices in combinations(range(len(inequalities)), count):
            examined += 1
            v = _equality_projection(direction, p.curvature,
                                     equalities + [inequalities[i] for i in indices])
            if any(_dot(row, v) > 0 for row in inequalities):
                continue
            if any(_dot(row, v) != 0 for row in equalities):
                raise ArithmeticError("Critical-cone equality lost")
            feasible += 1
            objective = _dot(direction, v) - sum((d * x * x / 2
                                                for d, x in zip(p.curvature, v)), F(0))
            if best is None or objective > best[0]:
                best = (objective, v)
            elif objective == best[0] and v != best[1]:
                raise ArithmeticError("Positive curvature requires one cone optimizer")
    if best is None:
        raise ArithmeticError("The critical cone contains zero")
    gross_direction = _dot(rates, direction)
    gap = answer["continuous_gross_value"] - p.activation_fee
    net_direction = gross_direction if gap > 0 else F(0) if gap < 0 else max(F(0), gross_direction)
    return {"continuous_rates": rates, "directional_rates": best[1],
            "continuous_value_directional": gross_direction,
            "net_value_directional": net_direction,
            "activation_margin": gap, "chosen_rates_derivative_claimed": False,
            "cone_faces_examined": examined, "cone_feasible_candidates": feasible,
            "fixed_parameters": ("curvature", "resource", "upper", "budget", "activation_fee"),
            "directional_map_need_not_be_linear": True}


def strict_rates_vjp(p, cotangent):
    """Classical rate VJP on a strictly stable face; reject unresolved kinks."""
    answer = solve(p)
    n = len(p.marginal)
    _vector(cotangent, n)
    rates = answer["continuous_rates"]
    if p.budget == 0 or all(u == 0 for u in p.upper):
        return tuple(F(0) for _ in range(n))
    free = []
    reduced = answer["kkt"]["reduced_gradients"]
    for i, (r, u, g) in enumerate(zip(rates, p.upper, reduced)):
        if u == 0:
            continue
        if 0 < r < u:
            free.append(i)
        elif (r == 0 and g >= 0) or (r == u and g <= 0):
            raise ValueError("Weak bound: use the critical-cone directional derivative")
    active = answer["kkt"]["budget_slack"] == 0
    if active and (answer["resource_shadow_price"] <= 0 or not free):
        raise ValueError("A strictly stable budget face is not established")
    projected = [F(0) for _ in range(n)]
    correction = F(0)
    if active:
        denominator = sum((p.resource[i] ** 2 / p.curvature[i] for i in free), F(0))
        correction = sum((p.resource[i] * cotangent[i] / p.curvature[i] for i in free), F(0)) / denominator
    for i in free:
        projected[i] = (cotangent[i] - p.resource[i] * correction) / p.curvature[i]
    return tuple(projected)
