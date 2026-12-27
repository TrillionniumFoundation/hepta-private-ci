"""Frozen exact Jet and Bellman reference copied from 79396c9c."""
from fractions import Fraction as F
ZERO, ONE = F(0), F(1)
BETA = F(3, 5)

class Jet:
    """Two-variable value, first derivative and symmetric second derivative."""
    def __init__(self, value, gradient=None, hessian=None):
        self.value = F(value)
        self.gradient = gradient if gradient is not None else [ZERO, ZERO]
        self.hessian = hessian if hessian is not None else [[ZERO, ZERO], [ZERO, ZERO]]

    @staticmethod
    def cast(other):
        return other if isinstance(other, Jet) else Jet(other)

    def __add__(self, other):
        other = self.cast(other)
        return Jet(self.value + other.value,
                   [self.gradient[i] + other.gradient[i] for i in range(2)],
                   [[self.hessian[i][j] + other.hessian[i][j] for j in range(2)] for i in range(2)])

    __radd__ = __add__

    def __neg__(self):
        return self * -ONE

    def __sub__(self, other):
        return self + -self.cast(other)

    def __rsub__(self, other):
        return self.cast(other) + -self

    def __mul__(self, other):
        other = self.cast(other)
        return Jet(self.value * other.value,
                   [self.gradient[i] * other.value + self.value * other.gradient[i] for i in range(2)],
                   [[self.hessian[i][j] * other.value + self.gradient[i] * other.gradient[j]
                     + self.gradient[j] * other.gradient[i] + self.value * other.hessian[i][j]
                     for j in range(2)] for i in range(2)])

    __rmul__ = __mul__


def value_path(theta, model, horizon, gamma):
    values = [None] * horizon + [list(model["terminal"])]
    z_values = [None] * horizon
    for t in reversed(range(horizon)):
        current, continuations = [], []
        for s in range(2):
            probabilities = [(ONE - theta[s]) * F(1, 2), (ONE + theta[s]) * F(1, 2)]
            reward = sum(probabilities[a] * model["reward"][s][a] for a in range(2))
            z = sum(probabilities[a] * model["transition"][s][a][n] * values[t + 1][n]
                    for a in range(2) for n in range(2))
            current.append(reward + BETA * z + gamma * z * z)
            continuations.append(z)
        values[t], z_values[t] = current, continuations
    objective = sum(model["initial"][s] * values[0][s] for s in range(2))
    return objective, values, z_values


