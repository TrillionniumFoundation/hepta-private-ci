"""Exact bounded HIA admission for a two-dimensional quadratic risk budget.

This research adapter admits the returned quantized coordinates. It does not
admit the unquantized proposal, full-model curvature, model quality, or a
distributed participant. Python prepares exact rational data; HIA executes the
integer predicate. The native library is a separate compiler-produced image.
"""
import ctypes
from fractions import Fraction
import hashlib
import math
import os
from pathlib import Path
import sys

BOUND = 1 << 20
BUDGET_BOUND = 1 << 62
I64_MIN, I64_MAX = -(1 << 63), (1 << 63) - 1
ACCEPT, REJECT, INVALID = 1, 0, 2


def exact_predicate(u0, u1, c00, c01, c11, budget):
    """Independent arbitrary-precision integer oracle, with identical domain."""
    values = (u0, u1, c00, c01, c11, budget)
    if any(type(v) is not int for v in values):
        return INVALID
    if not (abs(u0) <= BOUND and abs(u1) <= BOUND
            and 0 <= c00 <= BOUND and abs(c01) <= BOUND
            and 0 <= c11 <= BOUND and 0 <= budget <= BUDGET_BOUND):
        return INVALID
    if c00 * c11 < c01 * c01:
        return INVALID
    risk = c00 * u0 * u0 + 2 * c01 * u0 * u1 + c11 * u1 * u1
    return ACCEPT if risk <= budget else REJECT


class NativeGuard:
    """Load one fresh compiler-owned artifact, with fixed scalar SysV ABI."""

    def __init__(self, artifact, expected_sha256):
        path = Path(artifact).resolve(strict=True)
        raw = path.read_bytes()
        if hashlib.sha256(raw).hexdigest() != expected_sha256:
            raise ValueError("native image differs from build receipt")
        if sys.platform != "linux" or os.uname().machine != "x86_64":
            raise RuntimeError("native guard requires Linux x86_64")
        # This loader is used in a fresh isolated qualification process. Keep
        # its sealed descriptor for the entire process lifetime.
        import fcntl
        fd = os.memfd_create("pft-risk-" + expected_sha256[:16],
                             os.MFD_CLOEXEC | os.MFD_ALLOW_SEALING)
        view = memoryview(raw)
        while view:
            count = os.write(fd, view)
            if count <= 0:
                raise OSError("native image write made no progress")
            view = view[count:]
        seals = 0x0001 | 0x0002 | 0x0004 | 0x0008
        fcntl.fcntl(fd, getattr(fcntl, "F_ADD_SEALS", 1033), seals)
        if fcntl.fcntl(fd, getattr(fcntl, "F_GET_SEALS", 1034)) & seals != seals:
            raise RuntimeError("native image sealing failed")
        # Full verified digest in the spelling avoids glibc cache identity
        # collisions with a previously closed descriptor in the same process.
        walk = "".join("/./" if byte & (1 << bit) else "./"
                       for byte in bytes.fromhex(expected_sha256)
                       for bit in range(7, -1, -1))
        self._fd = fd
        self.library = ctypes.CDLL("/proc/self/fd/" + walk + str(fd))
        self.function = self.library.pft_risk_guard
        self.function.argtypes = [ctypes.c_int64] * 6
        self.function.restype = ctypes.c_uint64
        self.sha256 = expected_sha256

    def __call__(self, *arguments):
        if len(arguments) != 6 or any(type(x) is not int or not I64_MIN <= x <= I64_MAX
                                      for x in arguments):
            return INVALID
        return int(self.function(*arguments))


def _fraction(value):
    if type(value) not in (float, int) or (type(value) is float and not math.isfinite(value)):
        raise ValueError("finite real Python int/float required")
    return Fraction(value)


def conservative_packet(coordinates, metric, budget, *, coordinate_bits=16,
                        coefficient_bits=16):
    """Round a 2D proposal and form a matrix upper bound using exact rationals.

    For A0=round(t*C), m=ceil(max_i sum_j abs(A0-t*C)[i,j]),
    A=A0+m I satisfies A/t >= C. The returned u=k/s is dyadic and
    exactly representable in binary64. Only that returned u is admitted.
    """
    if (type(coordinate_bits) is not int or type(coefficient_bits) is not int
            or not 0 <= coordinate_bits <= 20 or not 0 <= coefficient_bits <= 20):
        raise ValueError("precision bits must be integers in [0,20]")
    if len(coordinates) != 2 or len(metric) != 2 or any(len(row) != 2 for row in metric):
        raise ValueError("exactly two coordinates and a 2x2 metric required")
    u = tuple(_fraction(x) for x in coordinates)
    c = tuple(tuple(_fraction(x) for x in row) for row in metric)
    beta = _fraction(budget)
    if c[0][1] != c[1][0] or c[0][0] < 0 or c[1][1] < 0 or c[0][0]*c[1][1] < c[0][1]**2:
        raise ValueError("input metric must be exactly symmetric positive semidefinite")
    if beta < 0:
        raise ValueError("nonnegative budget required")
    s, t = 1 << coordinate_bits, 1 << coefficient_bits
    k = tuple(round(value*s) for value in u)
    a0 = tuple(tuple(round(value*t) for value in row) for row in c)
    error = max(sum(abs(Fraction(a0[i][j])-t*c[i][j]) for j in range(2)) for i in range(2))
    inflation = math.ceil(error)
    a = ((a0[0][0]+inflation,a0[0][1]),(a0[1][0],a0[1][1]+inflation))
    integer_budget = (beta*t*s*s).numerator // (beta*t*s*s).denominator
    arguments = (k[0],k[1],a[0][0],a[0][1],a[1][1],integer_budget)
    q = tuple(Fraction(value,s) for value in k)
    actual_risk = sum(q[i]*c[i][j]*q[j] for i in range(2) for j in range(2))
    upper_risk = sum(Fraction(k[i]*a[i][j]*k[j],t*s*s) for i in range(2) for j in range(2))
    # Exact construction assertions detect adapter mistakes independently of
    # the native predicate. They are not assumptions about model curvature.
    assert actual_risk <= upper_risk
    return {"arguments": arguments, "coordinates": tuple(float(x) for x in q),
            "coefficient_scale": t, "coordinate_scale": s,
            "diagonal_inflation": inflation,
            "actual_risk_fraction": str(actual_risk),
            "upper_risk_fraction": str(upper_risk), "budget_fraction": str(beta)}
