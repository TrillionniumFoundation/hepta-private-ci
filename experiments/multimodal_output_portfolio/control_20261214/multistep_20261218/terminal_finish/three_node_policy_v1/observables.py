"""Three batch statistics from current x, context and initial noise only."""
import hashlib
import math

import numpy as np

from policy_math import risk


def observed(value):
    value = np.asarray(value)
    if value.dtype != np.float32 or value.shape != (8, 1, 768):
        raise ValueError("Exact whole-batch float32 geometry required")
    if not np.isfinite(value).all():
        raise ValueError("An observation must be finite")
    return value


def array_sha(value):
    return hashlib.sha256(np.ascontiguousarray(observed(value)).tobytes()).hexdigest()


def statistics(state, context, initial_noise):
    x, c, z = (observed(v).reshape(-1) for v in (state, context, initial_noise))
    energy_x = math.fsum(float(v) * float(v) for v in x) / 6144
    energy_move = math.fsum((float(a) - float(b)) ** 2
                            for a, b in zip(x, z, strict=True)) / 6144
    energy_c = math.fsum(float(v) * float(v) for v in c) / 6144
    return tuple(v / (1.0 + v) for v in (energy_x, energy_move, energy_c))


def features(stats, eta):
    if len(stats) != 3 or not all(math.isfinite(v) and 0 <= v <= 1 for v in stats):
        raise ValueError("Three frozen bounded statistics required")
    t = risk(eta) - 1.0
    basis = (1.0, t, 2.0 * t * t - 1.0)
    return np.asarray([s * h for s in (1.0, *stats) for h in basis], dtype=np.float64)
