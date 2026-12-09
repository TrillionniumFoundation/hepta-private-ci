"""Exact-arithmetic output-law allocation in a declared finite convex subproblem.

The decision is a probability law over complete joint outputs. It is not a
convex blend of raw media, a neural-weight optimizer, or a dynamic-policy proof.
"""

from fractions import Fraction as F


def require(condition, message):
    if not condition:
        raise ValueError(message)


def dot(a, b):
    return sum((x * y for x, y in zip(a, b, strict=True)), F(0))


def project_simplex(values):
    """Euclidean projection onto nonnegative mass summing to one, in rationals."""
    values = tuple(map(F, values))
    require(values, "A nonempty joint-output support is required")
    ordered = sorted(values, reverse=True)
    total = F(0)
    threshold = None
    for count, value in enumerate(ordered, 1):
        total += value
        proposed = (total - 1) / count
        if value > proposed:
            threshold = proposed
    require(threshold is not None, "Simplex projection has no positive component")
    projected = tuple(max(F(0), value - threshold) for value in values)
    require(sum(projected) == 1, "Projection mass is not exactly one")
    return projected


def risk(p, q):
    return sum(((a - b)**2 for a, b in zip(p, q, strict=True)), F(0))


def allocate(costs, target, risk_cap, *, bisections=48):
    """Minimize c.p subject to p in simplex and ||p-q||_2^2 <= rho.

    Return a feasible exact-rational primal law and an exact global lower bound
    from the Lagrangian dual. A finite iteration limit reports its actual gap.
    """
    costs, q, rho = tuple(map(F, costs)), tuple(map(F, target)), F(risk_cap)
    require(costs and len(costs) == len(q) and min(costs) > 0,
            "One fixed positive inverse continuation cost per joint output is required")
    require(min(q) >= 0 and sum(q) == 1 and rho >= 0, "Invalid fully supported target law or cap")
    require(type(bisections) is int and 1 <= bisections <= 128, "Invalid finite optimization precision")
    if rho == 0:
        p, objective, lower = q, dot(q, costs), dot(q, costs)
        reason, multiplier, iterations = "zero_radius_unique_law", None, 0
    else:
        minimum = min(costs)
        indices = [i for i, value in enumerate(costs) if value == minimum]
        restricted = project_simplex([q[i] for i in indices])
        best_face = [F(0)] * len(q)
        for index, value in zip(indices, restricted, strict=True):
            best_face[index] = value
        if risk(best_face, q) <= rho:
            p, objective, lower = tuple(best_face), minimum, minimum
            reason, multiplier, iterations = "minimum_cost_face_is_feasible", F(0), 0
        else:
            def penalized(multiplier):
                point = project_simplex([mass - cost / (2 * multiplier)
                                         for mass, cost in zip(q, costs, strict=True)])
                value, distance = dot(point, costs), risk(point, q)
                return point, value, distance, value + multiplier * (distance - rho)

            # Projection is nonexpansive and q is feasible for the simplex.
            # This rational upper multiplier guarantees ||p_lambda-q||^2<=rho.
            high = max(F(1), dot(costs, costs) / rho)
            low = F(0)
            p, objective, distance, lower = penalized(high)
            require(distance <= rho, "Analytic feasible multiplier bracket failed")
            lower = max(lower, minimum)
            for _ in range(bisections):
                middle = (low + high) / 2
                point, value, distance, bound = penalized(middle)
                lower = max(lower, bound)
                if distance <= rho:
                    high, p, objective = middle, point, value
                else:
                    low = middle
            reason, multiplier, iterations = "active_risk_primal_dual_bracket", high, bisections
    gap = objective - lower
    require(gap >= 0 and min(p) >= 0 and sum(p) == 1 and risk(p, q) <= rho,
            "Invalid exact feasibility or global objective gap")
    return {"schema": "hepta.finite-joint-law.convex-allocation.v1",
            "probabilities": list(map(str, p)), "target": list(map(str, q)),
            "inverse_costs": list(map(str, costs)), "risk_cap": str(rho),
            "achieved_squared_joint_MMD": str(risk(p, q)),
            "inverse_objective": str(objective), "global_inverse_lower_bound": str(lower),
            "global_inverse_gap_upper": str(gap),
            "harmonic_utility": str(1 / objective),
            "global_harmonic_utility_gap_upper": str(gap / min(costs)**2),
            "multiplier": None if multiplier is None else str(multiplier),
            "termination": reason, "bisections": iterations,
            "kernel": "Kronecker equality on the declared complete joint-output support",
            "neural_weights_optimized": False, "full_dynamic_portfolio_globally_solved": False}
