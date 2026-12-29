"""Generic event identities and an exact profile of the actual 30-state code."""
import math
import numpy as np
import sympy as sp


def check_generator(core):
    z = sp.symbols("z0 z1")
    q = sp.symbols("q0 q1")
    w = sp.symbols("w0 w1")
    g_pairs = ((0, 0), (0, 1), (1, 1))
    t_pairs = ((0, 0), (0, 1), (1, 0), (1, 1))
    reward = sum(w[i] * (1 - z[i]) for i in range(2))
    identities = []
    for cell in range(2):
        after = {z[cell]: q[cell] * z[cell]}
        for i, j in g_pairs:
            expression = z[i] * z[j]
            alpha = q[cell] if i == cell else 1
            beta = q[cell] if j == cell else 1
            identities.append(sp.expand(expression.subs(after, simultaneous=True)
                                        - alpha * beta * expression))
        for i, j in t_pairs:
            expression = z[i] * (1 - z[j])
            alpha = q[cell] if i == cell else 1
            beta = q[cell] if j == cell else 1
            identities.append(sp.expand(expression.subs(after, simultaneous=True)
                                        - alpha * expression - alpha * (1 - beta) * z[i] * z[j]))
        delta = w[cell] * (1 - q[cell]) * z[cell]
        updated = reward.subs(after, simultaneous=True)
        identities.extend((sp.expand(updated - reward - delta),
                           sp.expand(updated**2 - reward**2 - 2 * reward * delta - delta**2)))
    assert len(identities) == 18 and all(x == 0 for x in identities)

    # Binary-rational coefficients make this a polynomial check of the actual
    # NumPy matrix, without introducing an approximate symbolic equality.
    eta = np.array([math.log(2.), math.log(4.)])
    assert np.array_equal(np.exp(-eta), np.array([.5, .25]))
    assert np.array_equal(-np.expm1(-eta), np.array([.5, .75]))
    weights = np.array([.25, .75])
    hazards = np.array([[.125, .25], [.5, .75], [.875, .125], [.375, .625]])
    numerical = core.generator(hazards, eta, weights)
    matrix = sp.Matrix([[sp.Rational(float(value)) for value in row] for row in numerical])
    qq, ww = (sp.Rational(1, 2), sp.Rational(1, 4)), (sp.Rational(1, 4), sp.Rational(3, 4))
    payoff = sum(ww[i] * (1 - z[i]) for i in range(2))

    def observable(index, phase):
        if index < 12:
            pair, selected = divmod(index, 4)
            i, j = g_pairs[pair]
            return z[i] * z[j] if phase == selected else sp.Integer(0)
        if index < 28:
            pair, selected = divmod(index - 12, 4)
            i, j = t_pairs[pair]
            return z[i] * (1 - z[j]) if phase == selected else sp.Integer(0)
        return payoff if index == 28 else payoff**2

    exact_rows_checked = 0
    for phase in range(4):
        values = sp.Matrix([observable(index, phase) for index in range(30)])
        encoded_derivatives = matrix * values
        for index in range(30):
            direct = sp.Integer(0)
            for cell in range(2):
                ready = bool(phase & (1 << cell))
                rate = sp.Rational(float(hazards[phase, cell])) if ready else sp.Rational(1, 2)
                target_value = observable(index, phase ^ (1 << cell))
                if ready:
                    target_value = target_value.subs({z[cell]: qq[cell] * z[cell]}, simultaneous=True)
                direct += rate * (target_value - values[index])
            assert sp.expand(encoded_derivatives[index] - direct) == 0, (phase, index)
            exact_rows_checked += 1
    invariant = sp.zeros(1, 30)
    for cell in range(2):
        g = g_pairs.index((cell, cell))
        t = 3 + t_pairs.index((cell, cell))
        for phase in range(4):
            invariant[4 * g + phase] = ww[cell]
            invariant[4 * t + phase] = ww[cell]
    invariant[28] = 1
    assert invariant * matrix == sp.zeros(1, 30)
    off_diagonal = numerical.copy()
    np.fill_diagonal(off_diagonal, 0.)
    assert np.min(off_diagonal) >= 0.
    return dict(generic_event_identities=len(identities), actual_profile_polynomial_identities=exact_rows_checked,
                actual_profile_conservation_columns=30, actual_off_diagonal_nonnegative=True,
                all_passed=True, scope="Generic symbolic event transformations; actual generator on one exact binary-rational coefficient profile")
