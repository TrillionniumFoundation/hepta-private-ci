"""Exact two-cell CTMC with endogenous random-ready feedback and count tilts.

State index s=R0+2*R1, so states are (0,0),(1,0),(0,1),(1,1).
Rate h[i,j] is used only when cell i is ready and the other cell is in j.
Recovery is fixed at 1/2. Firing flips ready to inactive and counts a spike.
The matrix exponential is an exact finite-state representation; its floating
point evaluation is qualified only on the domain in PROTOCOL.json.
"""

from dataclasses import dataclass

import numpy as np
from scipy.linalg import expm, expm_frechet


PARAMETERS = ("h00", "h01", "h10", "h11", "eta0", "eta1", "T",
              "p0", "p1", "p2", "p3")
RECOVERY = 0.5


@dataclass(frozen=True)
class Result:
    """Value [log M, tilted joint law] and analytic first-order Jacobian."""

    value: np.ndarray
    jacobian: np.ndarray


def _checked(rates, eta, duration, initial):
    h = np.asarray(rates, dtype=float)
    e = np.asarray(eta, dtype=float)
    p = np.asarray(initial, dtype=float)
    t = float(duration)
    if h.shape != (2, 2) or e.shape != (2,) or p.shape != (4,):
        raise ValueError("Expected rates (2,2), eta (2,), initial (4,).")
    if not np.all(np.isfinite(h)) or np.any((h < 0) | (h > 1)):
        raise ValueError("Rates must be finite and in [0,1].")
    if not np.all(np.isfinite(e)) or np.any((e < 0) | (e > 2)):
        raise ValueError("Tilts must be finite and in [0,2].")
    if not np.isfinite(t) or not 0 <= t <= 20:
        raise ValueError("Duration must be finite and in [0,20].")
    if not np.all(np.isfinite(p)) or np.any(p < 0):
        raise ValueError("Initial joint law must be nonnegative and finite.")
    total = p.sum()
    if abs(total - 1) > 2e-13:
        raise ValueError("Initial joint law must sum to one.")
    return h, e, t, p / total, total


def _generator(h, eta):
    """Return column-convention tilted generator and six directions."""
    q = np.zeros((4, 4))
    directions = np.zeros((6, 4, 4))
    for source in range(4):
        for cell in range(2):
            target = source ^ (1 << cell)
            if source & (1 << cell):
                neighbour = (source >> (1 - cell)) & 1
                rate = h[cell, neighbour]
                weight = np.exp(eta[cell])
                parameter = 2 * cell + neighbour
                q[target, source] += rate * weight
                q[source, source] -= rate
                directions[parameter, target, source] += weight
                directions[parameter, source, source] -= 1
                directions[4 + cell, target, source] += rate * weight
            else:
                q[target, source] += RECOVERY
                q[source, source] -= RECOVERY
    return q, directions


def generator(rates, eta=(0.0, 0.0)):
    """Build the physical generator at eta=0, otherwise the count tilt."""
    h, e, _, _, _ = _checked(rates, eta, 0, [1, 0, 0, 0])
    return _generator(h, e)[0]


def _semigroup(q, directions, duration):
    b = q * duration
    norm = np.linalg.norm(b, 1)
    squarings = max(0, int(np.ceil(np.log2(max(1.0, norm)))))
    divisor = float(2 ** squarings)
    small = b / divisor
    matrix = expm(small)
    derivatives = np.array([
        expm_frechet(small, direction * (duration / divisor),
                     compute_expm=False)
        for direction in directions
    ])
    for _ in range(squarings):
        derivatives = derivatives @ matrix + matrix @ derivatives
        matrix = matrix @ matrix
    return matrix, derivatives


def step(rates, duration, eta=(0.0, 0.0), initial=(0.0, 0.0, 0.0, 1.0)):
    """Advance the exact joint law and its marked-count transform.

    Jacobian columns follow PARAMETERS. Initial-coordinate derivatives use
    the extension u -> u/sum(u); on the simplex they give all tangent
    derivatives, and do not pretend four simplex coordinates are independent.
    Rate endpoints use derivatives of the analytic matrix family; only
    inward directions are admissible stochastic perturbations at endpoints.
    """
    h, e, t, p, p_total = _checked(rates, eta, duration, initial)
    q, directions = _generator(h, e)
    matrix, d_matrix = _semigroup(q, directions, t)
    weighted = matrix @ p
    mass = weighted.sum()
    if not np.isfinite(mass) or mass <= 0:
        raise FloatingPointError("Non-finite or non-positive count transform.")
    tilted = weighted / mass
    p_extension = (np.eye(4) - p[:, None]) / p_total
    d_weighted = np.column_stack([
        (d_matrix @ p).T, q @ weighted, matrix @ p_extension
    ])
    d_mass = d_weighted.sum(axis=0)
    jacobian = np.vstack([
        d_mass / mass,
        (d_weighted - tilted[:, None] * d_mass) / mass,
    ])
    value = np.r_[np.log(mass), tilted]
    if np.all(e == 0):
        # M(0)=1 exactly; do not turn conservation roundoff into a signal.
        value[0] = 0.0
        jacobian[0, [0, 1, 2, 3, 6, 7, 8, 9, 10]] = 0.0
    return Result(value, jacobian)


def physical_statistics(rates, duration, initial=(0.0, 0.0, 0.0, 1.0)):
    """Return exact-law ready marginals, covariance, and expected counts."""
    result = step(rates, duration, initial=initial)
    law = result.value[1:]
    marginals = np.array([law[1] + law[3], law[2] + law[3]])
    return {
        "joint_law": law,
        "ready": marginals,
        "ready_covariance": law[3] - marginals.prod(),
        "count_mean": result.jacobian[0, 4:6],
    }


def sequence(segments, eta=(0.0, 0.0), initial=(0.0, 0.0, 0.0, 1.0)):
    """Compose 1..32 segments, preserving the full tilted joint law.

    Each segment is (rates, duration). Jacobian columns are five per segment
    [h00,h01,h10,h11,T], then the shared [eta0,eta1], then four normalized
    initial coordinates. Summed duration must be at most 20.
    """
    parts = list(segments)
    if not 1 <= len(parts) <= 32:
        raise ValueError("Sequence must have 1 through 32 segments.")
    if any(len(part) != 2 for part in parts):
        raise ValueError("Each segment is (rates, duration).")
    total_time = sum(float(part[1]) for part in parts)
    if not np.isfinite(total_time) or total_time > 20:
        raise ValueError("Sequence summed duration must be at most 20.")
    count = len(parts)
    width = 5 * count + 6
    law = np.asarray(initial, dtype=float)
    carry = np.zeros((4, width))
    carry[:, 5 * count + 2:] = np.eye(4)
    log_mgf = 0.0
    log_jacobian = np.zeros(width)
    for index, (rates, duration) in enumerate(parts):
        local = step(rates, duration, eta, law)
        chain = np.zeros((11, width))
        chain[:4, 5 * index:5 * index + 4] = np.eye(4)
        chain[6, 5 * index + 4] = 1.0
        chain[4:6, 5 * count:5 * count + 2] = np.eye(2)
        chain[7:] = carry
        derivative = local.jacobian @ chain
        log_mgf += local.value[0]
        log_jacobian += derivative[0]
        law = local.value[1:]
        carry = derivative[1:]
    return Result(np.r_[log_mgf, law], np.vstack([log_jacobian, carry]))
