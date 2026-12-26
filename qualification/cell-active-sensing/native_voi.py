"""Native information-value arithmetic, under an explicit product-belief model."""

import ctypes
from fractions import Fraction
import hashlib
from pathlib import Path
import platform


Q = 2**24
REJECT = -(2**63)
COMPILER_COMMIT = "1f42d962952a9ab76ac9d09be453d074e587b7fb"


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def reference(goal, mode, noise, cost):
    """Exact real utility on represented probabilities, rounded only at output."""
    values = (goal, mode, noise, cost)
    if (any(type(v) is not int or not -(2**63) <= v < 2**63 for v in values)
            or not 0 <= goal <= Q or not 0 <= mode <= Q
            or not 0 <= noise <= Q//2 or not 0 <= cost <= Q):
        return REJECT
    gain = Fraction(abs(2*goal-Q) * max(0, Q-noise-max(mode, Q-mode)), Q)
    return round(gain)-cost


def enumerate_value(goal, mode, noise, cost):
    """Independent two-sensor-outcome decision calculation, all exact Fraction."""
    q, p, e, c = map(Fraction, (goal, mode, noise, cost))
    if not (0 <= q <= 1 and 0 <= p <= 1 and 0 <= e <= Fraction(1, 2) and 0 <= c <= 1):
        raise ValueError("belief or sensor outside declared domain")
    def best(posterior):
        positive = q*posterior + (1-q)*(1-posterior)
        return max(positive, 1-positive)
    expected = Fraction(0)
    for signal in (0, 1):
        likelihood1 = 1-e if signal else e
        likelihood0 = e if signal else 1-e
        mass = p*likelihood1 + (1-p)*likelihood0
        if mass:
            expected += mass * best(p*likelihood1/mass)
    return expected-best(p)-c


class NativeValue:
    def __init__(self, path, identity):
        path = Path(path).resolve()
        if platform.system() != "Linux" or platform.machine() != "x86_64":
            raise ValueError("qualified target is Linux x86-64")
        if digest(path.read_bytes()) != identity["artifact_sha256"]:
            raise ValueError("information-value artifact differs")
        self.identity = dict(identity)
        self.library = ctypes.CDLL(str(path))
        self.function = self.library.cell_probe_value
        self.function.argtypes = [ctypes.c_int64]*4
        self.function.restype = ctypes.c_int64
        self.calls = 0

    def invoke(self, values):
        if len(values) != 4 or any(type(v) is not int or not -(2**63) <= v < 2**63 for v in values):
            raise ValueError("native ABI requires four signed 64-bit integers")
        self.calls += 1
        return int(self.function(*values))
