"""Optional PyTorch adapter for an externally specified fixed-grid Markov flow.

Only CPU binary64, fixed Python-float T, and fixed integer N are admitted.
Propagation retains the input graph. Exact Fraction checks validate the stored
inputs; they do not bound matrix_exp or backward rounding. No adaptive grid,
state-dependent rates, moving boundary, or derivative with respect to T/N.
"""
from fractions import Fraction as F
import math

import torch

MAX_DIM, MAX_STEPS, MAX_BITS = 16, 128, 128
MAX_SCALED_NORM = F(32)
PHI_CUTOFF = 2.**-8
PHI_DEGREE = 8


def _tensor(value, shape, name):
    if (not isinstance(value, torch.Tensor) or value.layout != torch.strided
            or value.device.type != "cpu" or value.dtype != torch.float64
            or tuple(value.shape) != shape
            or not bool(torch.isfinite(value.detach()).all())):
        raise ValueError(name + " requires a finite strided CPU float64 tensor")


def _fraction(value):
    exact = F(float(value))
    if (abs(exact.numerator).bit_length() > MAX_BITS
            or exact.denominator.bit_length() > MAX_BITS):
        raise ValueError("stored inputs must meet the 128-bit Fraction profile")
    return exact


def _rates(value, size=None, *, signed=False):
    if (not isinstance(value, torch.Tensor) or value.ndim != 2
            or value.shape[0] != value.shape[1]
            or not 2 <= value.shape[0] <= MAX_DIM):
        raise ValueError("square directed-rate tensor of dimension 2 through 16")
    n = value.shape[0]
    if size is not None and n != size:
        raise ValueError("endpoint dimensions must agree")
    _tensor(value, (n, n), "rates or rate direction")
    rows = tuple(tuple(_fraction(x) for x in row)
                 for row in value.detach().tolist())
    if any(row[i] != 0 for i, row in enumerate(rows)):
        raise ValueError("rate parameter diagonals must be exactly zero")
    if not signed and any(x < 0 for row in rows for x in row):
        raise ValueError("directed rates must be nonnegative; no clamp or repair")
    return rows


def _vector(value, size, *, tangent=False):
    _tensor(value, (size,), "initial probability or initial direction")
    exact = tuple(_fraction(x) for x in value.detach().tolist())
    if sum(exact, F()) != (F() if tangent else F(1)):
        raise ValueError("initial probability must sum exactly to 1; direction to 0")
    if not tangent and min(exact) < 0:
        raise ValueError("initial probabilities must be nonnegative")
    return exact


def _clock(duration, steps):
    if type(duration) is not float or not math.isfinite(duration) or duration <= 0:
        raise ValueError("duration must be a positive constant Python float")
    if type(steps) is not int or not 1 <= steps <= MAX_STEPS:
        raise ValueError("fixed integer steps in [1,128] required")
    return _fraction(duration)


def _scaled_norm(rows, duration, steps):
    norm = max(sum((abs(x) for x in row), F()) + abs(sum(row, F()))
               for row in rows)
    if duration * norm / steps > MAX_SCALED_NORM:
        raise ValueError("per-step scaled endpoint norm exceeds 32")


def _validate(prior, left_rates, right_rates, duration, steps):
    t = _clock(duration, steps)
    left = _rates(left_rates)
    right = _rates(right_rates, len(left))
    p = _vector(prior, len(left))
    for q in (left, right):
        _scaled_norm(q, t, steps)
    return p, left, right, t


def _generator(rates):
    return rates - torch.diag(rates.sum(dim=1))


def generator_from_rates(rates):
    """Differentiably construct Q_ij=r_ij, Q_ii=-sum(j!=i) r_ij.

    The supplied rate diagonal is zero and is not an independent parameter.
    In exact arithmetic Q1=0; floating row sums can have rounding residuals.
    At a zero rate, an arbitrary signed ambient derivative need not describe
    a feasible two-sided family. Use direction_metadata for a proposed path.
    """
    _rates(rates)
    return _generator(rates)


def _phi(z):
    """Numerically evaluate (1-exp(-z))/z, including its first derivative at 0.

    Only nonnegative z reaches this helper from valid rate inputs. Degree-eight
    Taylor is used at z <= 2**-8. A safe inactive denominator avoids 0/0 in
    backward. The hard switch has a tiny real approximation seam; no exact
    globally C1 or floating error enclosure is claimed.
    """
    small = z <= PHI_CUTOFF
    polynomial = z.new_tensor(1 / math.factorial(PHI_DEGREE + 1))
    for k in range(PHI_DEGREE - 1, -1, -1):
        polynomial = polynomial * z + ((-1)**k) / math.factorial(k + 1)
    safe = torch.where(small, torch.ones_like(z), z)
    regular = -torch.expm1(-safe) / safe
    return torch.where(small, polynomial, regular)


def _two_state_transition(a, b):
    """Approximate two-state exp(hQ) from A=h*q01 and B=h*q10 >= 0.

    Entries are positive-term expressions, avoiding a diagonal 1-probability
    subtraction. At A=B=0 the graph retains the correct ambient first order.
    """
    z = a + b
    phi, survival = _phi(z), torch.exp(-z)
    forward, reverse = a * phi, b * phi
    return torch.stack((torch.stack((survival + reverse, forward)),
                        torch.stack((reverse, survival + forward))))


def propagate(prior, left_rates, right_rates, *, duration, steps):
    """Numerically return p0 times the ordered midpoint exponential product.

    Dimension two uses a stable scalar closed form, other dimensions matrix_exp.

    Validators read detached values, but propagation uses the original graph.
    This is a numerical derivative of the fixed-N mathematical expression,
    not of floating-point bit transitions. T/N are constant. Exact input mass
    is required: generic softmax or previous floating outputs may be rejected.
    No automatic normalization or arbitrary cross-call composition is implied.
    """
    _validate(prior, left_rates, right_rates, duration, steps)
    left, right = _generator(left_rates), _generator(right_rates)
    h, state = duration / steps, prior
    for k in range(steps):
        weight = (2 * k + 1) / (2 * steps)
        midpoint = (1 - weight) * left + weight * right
        if len(prior) == 2:
            transition = _two_state_transition(h * midpoint[0, 1], h * midpoint[1, 0])
        else:
            transition = torch.matrix_exp(h * midpoint)
        state = state @ transition
    if not bool(torch.isfinite(state.detach()).all()):
        raise ArithmeticError("nonfinite fixed-grid matrix exponential result")
    return state


def direction_metadata(prior, left_rates, right_rates, prior_direction,
                       left_direction, right_direction, *, duration, steps):
    """Exact feasibility of the stored affine parameter line at theta=0.

    This does not execute backward, certify floating errors, or differentiate
    validity checks. Returned Fractions concern p+theta*S and r+theta*dr only.
    Radius and side flags cover physical nonnegativity, not bit/norm resource
    guards or exact representability of a subsequently rounded parameter line.
    Nonzero rate diagonals and a nonzero sum of S are rejected, not projected.
    """
    p, left, right, t = _validate(prior, left_rates, right_rates, duration, steps)
    dp = _vector(prior_direction, len(left), tangent=True)
    dl, dr = (_rates(value, len(left), signed=True)
              for value in (left_direction, right_direction))
    for direction in (dl, dr):
        _scaled_norm(direction, t, steps)
    pairs = list(zip(p, dp))
    for q, dq in ((left, dl), (right, dr)):
        pairs.extend((q[i][j], dq[i][j]) for i in range(len(q))
                     for j in range(len(q)) if i != j)
    ratios = [value / abs(change) for value, change in pairs if change]
    radius = min(ratios) if ratios else None
    return {
        "symmetric_parameter_radius": radius,
        "positive_side_locally_feasible": all(value > 0 or change >= 0
                                             for value, change in pairs),
        "negative_side_locally_feasible": all(value > 0 or change <= 0
                                             for value, change in pairs),
        "direction_status": ("boundary/ambient; inspect one-sided feasibility"
                             if radius == 0 else
                             "locally two-sided feasible; null radius means unbounded"),
        "scope": "exact affine-line physical nonnegativity; resource guards and floating errors excluded",
    }
