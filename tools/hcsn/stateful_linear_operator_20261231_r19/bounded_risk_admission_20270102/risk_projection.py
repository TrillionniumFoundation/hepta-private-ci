"""Exact rational projection onto a box and one risk-drift halfspace.

Point inputs are exact coefficients, not validated field bounds. Continuous
control needs the separate global field, trace and feasibility conditions.
"""

from fractions import Fraction

from outward_decimal import rational


def project_box_halfspace(nominal, lower, upper, metric, gradient, bound):
    """Minimize 1/2 sum h_i(v_i-m_i)^2 subject to l<=v<=u, g.v<=b."""
    vectors = (nominal, lower, upper, metric, gradient)
    if any(type(v) is not list for v in vectors) or not 1 <= len(nominal) <= 128:
        raise ValueError("one to 128 entries in each vector required")
    if any(len(v) != len(nominal) for v in vectors):
        raise ValueError("equal vector lengths required")
    m, low, high, h, g = [[rational(x) for x in v] for v in vectors]
    b = rational(bound)
    if any(l > u for l, u in zip(low, high)) or any(x <= 0 for x in h):
        raise ValueError("ordered box and strictly positive metric required")
    def at(eta):
        return [min(u, max(l, a-eta*c/w)) for a, l, u, w, c in zip(m, low, high, h, g)]
    def dot(v):
        return sum((a*c for a, c in zip(v, g)), Fraction(0))
    minimum = sum((c*(l if c >= 0 else u) for c, l, u in zip(g, low, high)), Fraction(0))
    if minimum > b:
        return dict(status="infeasible", minimum_dot=str(minimum), bound=str(b), action=None)
    action, eta = at(Fraction(0)), Fraction(0)
    if dot(action) > b:
        breaks = {Fraction(0)}
        for a, l, u, w, c in zip(m, low, high, h, g):
            if c:
                for edge in (l, u):
                    value = (a-edge)*w/c
                    if value > 0:
                        breaks.add(value)
        ordered = sorted(breaks)
        for left, right in zip(ordered[:-1], ordered[1:]):
            left_value, right_value = dot(at(left)), dot(at(right))
            if right_value <= b:
                if right_value == left_value:
                    eta = left
                else:
                    eta = left+(left_value-b)*(right-left)/(left_value-right_value)
                action = at(eta)
                break
        else:
            eta, action = ordered[-1], at(ordered[-1])
    value = dot(action)
    if value > b or eta < 0 or eta*(value-b) != 0:
        raise ArithmeticError("exact halfspace KKT conditions failed")
    if any(not l <= a <= u for a, l, u in zip(action, low, high)) or action != at(eta):
        raise ArithmeticError("exact box KKT conditions failed")
    objective = sum((w*(a-base)**2/2 for w, a, base in zip(h, action, m)), Fraction(0))
    return dict(status="optimal", action=[str(a) for a in action], multiplier=str(eta),
                risk_dot=str(value), bound=str(b), objective=str(objective),
                minimum_dot=str(minimum), exact_kkt_verified=True)
