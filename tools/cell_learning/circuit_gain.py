"""Exact sufficient gain checks for a declared, fixed Cell circuit mode.

The caller supplies nonnegative *proved elsewhere* component Lipschitz bounds.
This module checks their algebraic composition, not the behavior of a Cell,
the correctness of a gain declaration, or threshold/reset continuity.
"""

from dataclasses import dataclass
from fractions import Fraction


MAX_CELLS = 64
MAX_INTEGER_BITS = 256


def _rational(value, name):
    if type(value) is int:
        value = Fraction(value)
    elif type(value) is not Fraction:
        raise TypeError(f"{name}: expected an exact int or Fraction")
    if max(value.numerator.bit_length(), value.denominator.bit_length()) > MAX_INTEGER_BITS:
        raise ValueError(f"{name}: rational input exceeds bit bound")
    return value


@dataclass(frozen=True)
class CircuitGainBound:
    """Algebraic result; declarations and runtime scheduling remain external."""

    weights: tuple
    row_gains: tuple
    alpha: Fraction

    def disturbance_floor(self, weighted_error):
        """Upper bound for a uniform per-update weighted additive error."""
        error = _rational(weighted_error, "weighted_error")
        if error < 0:
            raise ValueError("weighted_error must be nonnegative")
        return error / (1 - self.alpha)

    def epoch_steps(self, max_read_delay, update_window):
        """One conservative contraction epoch for a fair delayed schedule.

        Each coordinate must be updated in every update_window consecutive
        transitions. Every read must be at most max_read_delay transitions old.
        The caller, rather than this algebraic result, enforces those conditions.
        """
        if type(max_read_delay) is not int or max_read_delay < 0:
            raise ValueError("max_read_delay must be a nonnegative integer")
        if type(update_window) is not int or update_window < 1:
            raise ValueError("update_window must be a positive integer")
        if max_read_delay > 1_000_000 or update_window > 1_000_000:
            raise ValueError("schedule bounds exceed supported range")
        return max_read_delay + update_window


def check_declared_circuit_gain(matrix, weights):
    """Return an exact strict weighted row bound or refuse the declaration.

    ``matrix[i][j]`` bounds coordinate i's sensitivity to coordinate j.
    Coordinate blocks can themselves use arbitrary fixed norms. Containers are
    deliberately concrete and bounded: a generator is never consumed here.
    Rejecting a declaration does not prove that its actual dynamics diverge.
    """
    if type(matrix) not in (tuple, list) or not 1 <= len(matrix) <= MAX_CELLS:
        raise ValueError("matrix must contain between 1 and 64 rows")
    size = len(matrix)
    if type(weights) not in (tuple, list) or len(weights) != size:
        raise ValueError("weight count must match matrix dimension")
    exact_weights = tuple(_rational(w, "weight") for w in weights)
    if any(w <= 0 for w in exact_weights):
        raise ValueError("weights must be positive")
    row_gains = []
    for i, row in enumerate(matrix):
        if type(row) not in (tuple, list) or len(row) != size:
            raise ValueError("gain matrix must be square")
        exact_row = tuple(_rational(g, "gain") for g in row)
        if any(g < 0 for g in exact_row):
            raise ValueError("gains must be nonnegative")
        row_gains.append(sum((g * w for g, w in zip(exact_row, exact_weights)), Fraction()) / exact_weights[i])
    alpha = max(row_gains)
    if alpha >= 1:
        raise ValueError("declared weighted row gain must be strictly below one")
    return CircuitGainBound(exact_weights, tuple(row_gains), alpha)
