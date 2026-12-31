"""Exact checks of supplied rational arguments for fixed binary64 A @ v >= b.

No multiplier search, numerical-zero tolerance, feasibility converse, or claim
about arbitrary networks is implemented.
"""
from fractions import Fraction
import hashlib
import json
from numbers import Integral
import numpy as np

def _binary64(value, ndim, name):
    a = np.asarray(value)
    if a.ndim != ndim or a.dtype.kind != "f" or a.dtype.itemsize != 8:
        raise ValueError(name + " must be a binary64 array of the required dimension")
    a = np.array(a, dtype="<f8", order="C", copy=True)
    if not np.isfinite(a).all():
        raise ValueError(name + " must be finite")
    return a

def _integer(x):
    return isinstance(x, Integral) and not isinstance(x, (bool, np.bool_))

def _rational(x):
    if isinstance(x, Fraction):
        return x
    if _integer(x):
        return Fraction(int(x))
    if isinstance(x, (tuple, list)) and len(x) == 2:
        n, d = x
        if _integer(n) and _integer(d) and int(d) != 0:
            return Fraction(int(n), int(d))
    raise ValueError("multiplier must be Fraction, integer, or integer numerator/denominator pair")

def _record(x):
    return {"numerator": str(x.numerator), "denominator": str(x.denominator)}

def _json_hash(x):
    data = json.dumps(x, sort_keys=True, separators=(",", ":"), ensure_ascii=True).encode("ascii")
    return hashlib.sha256(data).hexdigest()

def _array_hash(role, a):
    header = json.dumps({"schema": "pft.binary64-array.v1", "role": role,
        "shape": list(a.shape), "dtype": "<f8", "order": "C"},
        sort_keys=True, separators=(",", ":")).encode("ascii")
    return hashlib.sha256(header+b"\0"+a.tobytes(order="C")).hexdigest()

def verify_linear_infeasibility(A, b, multipliers):
    """Verify lambda>=0, A.T lambda=0 exactly, and lambda.T b>0.

    A and b must contain finite binary64 floats, with nonempty shape (m,n)
    and (m,). Multipliers must be explicit rationals, not floating guesses.
    The returned JSON-compatible values preserve exact numerator/denominator
    strings. Input arrays are copied; no input is mutated.
    """
    a = _binary64(A, 2, "A")
    rhs = _binary64(b, 1, "b")
    m, n = a.shape
    if m == 0 or n == 0 or rhs.shape != (m,):
        raise ValueError("A and b must have matching nonempty dimensions")
    try:
        lam = tuple(_rational(x) for x in multipliers)
    except TypeError as exc:
        raise ValueError("multipliers must be a finite sequence") from exc
    if len(lam) != m:
        raise ValueError("one multiplier is required for each row")
    annihilator = tuple(sum((lam[i]*Fraction.from_float(float(a[i,j]))
                             for i in range(m)), Fraction(0)) for j in range(n))
    weighted_rhs = sum((lam[i]*Fraction.from_float(float(rhs[i]))
                        for i in range(m)), Fraction(0))
    nonnegative = all(x >= 0 for x in lam)
    zero = all(x == 0 for x in annihilator)
    positive = weighted_rhs > 0
    reasons = []
    if not nonnegative:
        reasons.append("negative_multiplier")
    if not zero:
        reasons.append("nonzero_exact_annihilator")
    if not positive:
        reasons.append("nonpositive_exact_weighted_rhs")
    aid, bid = _array_hash("A", a), _array_hash("b", rhs)
    rational_rows = [_record(x) for x in lam]
    lid = _json_hash({"schema": "pft.rational-multipliers.v1", "values": rational_rows})
    pid = _json_hash({"schema": "pft.fixed-linear-problem.v1", "sense": "A @ v >= b",
                      "matrix_sha256": aid, "rhs_sha256": bid})
    argument_id = _json_hash({"schema": "pft.linear-infeasibility-argument.v1",
                             "problem_sha256": pid, "multipliers_sha256": lid})
    return {
        "schema": "pft.linear-infeasibility-check.v1",
        "scope": "Fixed binary64 A @ v >= b interpreted exactly over real v",
        "verified": nonnegative and zero and positive,
        "nonnegative_multipliers": nonnegative,
        "annihilator_is_zero": zero,
        "weighted_rhs_is_positive": positive,
        "rejection_reasons": reasons,
        "shape": [m, n],
        "annihilator": [_record(x) for x in annihilator],
        "weighted_rhs": _record(weighted_rhs),
        "multiplier_sum": _record(sum(lam, Fraction(0))),
        "multipliers": rational_rows,
        "matrix_sha256": aid, "rhs_sha256": bid,
        "multipliers_sha256": lid, "problem_sha256": pid,
        "argument_sha256": argument_id,
        "search_performed": False, "numerical_zero_tolerance": None,
        "failed_check_implies_feasible": False,
        "arbitrary_network_claim": False,
    }
