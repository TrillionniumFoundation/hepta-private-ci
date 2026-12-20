"""Independent exact rational 2x2 elimination; never computes submitted native inputs."""

from fractions import Fraction

STATE_SCALE = 16777216


def solve(state, ticks, parameters):
    """Unrounded backward Euler, solving the two equations by row elimination."""
    damping, rotation, ux, uy = parameters
    dt = Fraction(ticks, 256)
    lam, omega = Fraction(damping, 256), Fraction(rotation, 256)
    matrix = [[1 + lam*dt, omega*dt], [-omega*dt, 1 + lam*dt]]
    rhs = [state[0] + dt*Fraction(ux, 4096), state[1] + dt*Fraction(uy, 4096)]
    factor = matrix[1][0] / matrix[0][0]
    pivot = matrix[1][1] - factor*matrix[0][1]
    second = (rhs[1] - factor*rhs[0]) / pivot
    first = (rhs[0] - matrix[0][1]*second) / matrix[0][0]
    return [first, second]


def nearest(value):
    shifted = value*STATE_SCALE + Fraction(1, 2)
    return shifted.numerator // shifted.denominator


def one_step(states, ticks, parameters):
    exact = [solve([Fraction(value, STATE_SCALE) for value in state], ticks, row)
             for state, row in zip(states, parameters, strict=True)]
    return [[nearest(value) for value in state] for state in exact], exact


def check_step(native, states, ticks, parameters, label):
    actual = native.step(states, ticks, parameters, label=label)
    expected, exact = one_step(states, ticks, parameters)
    if actual != expected:
        raise ValueError("native differs from independent rational elimination: " + label)
    for pair, real in zip(actual, exact, strict=True):
        if sum(value*value for value in pair) > (8*STATE_SCALE)**2:
            raise ValueError("state ball invariance: " + label)
        if any(abs(Fraction(value, STATE_SCALE) - ref) > Fraction(1, 2*STATE_SCALE)
               for value, ref in zip(pair, real, strict=True)):
            raise ValueError("coordinate rounding allowance: " + label)
    if ticks == 0 and actual != [list(pair) for pair in states]:
        raise ValueError("zero-time identity: " + label)
    return actual
