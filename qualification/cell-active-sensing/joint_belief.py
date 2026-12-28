"""Information value with correlated goal/mode belief and unknown association."""

import ctypes
from fractions import Fraction as F
from pathlib import Path
import platform

from native_voi import Q, REJECT, digest


def validate(weights, noise, cost):
    weights = tuple(map(F, weights))
    if len(weights) != 4 or any(v < 0 for v in weights) or sum(weights) != 1:
        raise ValueError("joint belief must be a normalized nonnegative 2x2 table")
    if not 0 <= noise <= F(1, 2) or not 0 <= cost <= 1:
        raise ValueError("sensor or cost outside admitted domain")
    return weights


def enumerate_joint(weights, noise, cost):
    """Enumerate both sensor outcomes and both terminal actions independently."""
    w = validate(weights, noise, cost)
    current = max(w[0]+w[3], w[1]+w[2])
    after = F(0)
    for signal in (0, 1):
        actions = [F(0), F(0)]
        for goal in (0, 1):
            for mode in (0, 1):
                likelihood = 1-noise if mode == signal else noise
                actions[int(goal == mode)] += w[2*goal+mode]*likelihood
        after += max(actions)
    return after-current-cost


def formula(weights, noise, cost):
    w = validate(weights, noise, cost)
    q, same = w[2]+w[3], w[0]+w[3]
    return max(F(0), (1-2*noise)*abs(1-2*q)-abs(2*same-1))/2-cost


def reference(values):
    if (len(values) != 6 or any(type(v) is not int or not -(2**63) <= v < 2**63 for v in values)
            or any(not 0 <= v <= Q for v in values[:4]) or sum(values[:4]) != Q
            or not 0 <= values[4] <= Q//2 or not 0 <= values[5] <= Q):
        return REJECT
    gain = formula([F(v, Q) for v in values[:4]], F(values[4], Q), F(0))
    return round(gain*Q)-values[5]


def association_bounds(goal, mode, noise, cost):
    """Exact min/max across joint tables with the supplied marginals."""
    q, p, e, c = map(F, (goal, mode, noise, cost))
    if not 0 <= q <= 1 or not 0 <= p <= 1 or not 0 <= e <= F(1, 2) or not 0 <= c <= 1:
        raise ValueError("marginals or sensor outside admitted domain")
    lo, hi = max(F(0), q+p-1), min(q, p)
    left, right = 1-2*q-2*p+4*lo, 1-2*q-2*p+4*hi
    min_abs = F(0) if left <= 0 <= right else min(abs(left), abs(right))
    max_abs = max(abs(left), abs(right))
    potential = (1-2*e)*abs(1-2*q)
    return max(F(0), potential-max_abs)/2-c, max(F(0), potential-min_abs)/2-c


def quantize_joint(weights):
    """Largest remainder, deterministic ties; sum Q, each error below 1/Q."""
    w = validate(weights, F(0), F(0))
    scaled = [v*Q for v in w]
    values = [v.numerator//v.denominator for v in scaled]
    order = sorted(range(4), key=lambda i: (-(scaled[i]-values[i]), i))
    for index in order[:Q-sum(values)]:
        values[index] += 1
    return values


class NativeJoint:
    def __init__(self, path, identity):
        path = Path(path).resolve()
        if platform.system() != "Linux" or platform.machine() != "x86_64":
            raise ValueError("qualified target is Linux x86-64")
        if digest(path.read_bytes()) != identity["artifact_sha256"]:
            raise ValueError("joint information-value artifact differs")
        self.identity, self.library = dict(identity), ctypes.CDLL(str(path))
        self.function = self.library.cell_joint_probe_value
        self.function.argtypes, self.function.restype = [ctypes.c_int64]*6, ctypes.c_int64
        self.calls = 0

    def invoke(self, values):
        if len(values) != 6 or any(type(v) is not int or not -(2**63) <= v < 2**63 for v in values):
            raise ValueError("native ABI requires six signed 64-bit integers")
        self.calls += 1
        return int(self.function(*values))
