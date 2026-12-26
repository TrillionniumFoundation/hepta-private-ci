"""Prove full column rank over the exact rational values of a saved floating-point panel."""

from fractions import Fraction
import numpy as np


def dyadic(a):
    if a.ndim != 2 or not a.size or a.dtype != np.float64 or not np.isfinite(a).all():
        raise ValueError("finite nonempty binary64 matrix required")
    rows = [x.item().as_integer_ratio() for x in a.flat]
    q = max(b for _,b in rows)
    n = np.array([p*(q//b) for p,b in rows],dtype=object).reshape(a.shape)
    return n,q


def inf(n):
    return max(abs(n).sum(axis=1))


def proof(a,difference=False,approx=None):
    n,q = dyadic(a)
    if difference:
        # Never round differences when constructing the proof.
        n = n[1:]-n[:-1]
        a = a[1:]-a[:-1]
    m,d = n.shape
    if m<d:
        raise ValueError("too few rows")
    b = np.linalg.pinv(a) if approx is None else approx
    if b.shape != (d,m):
        raise ValueError("candidate dimensions")
    l,t = dyadic(b)
    error = inf(l@n-(q*t)*np.eye(d,dtype=object))
    if not isinstance(error,int) or error >= q*t:
        raise ValueError("no certified left inverse")
    defect = Fraction(error,q*t)
    constant = Fraction(inf(l),t)/(1-defect)
    return dict(rows=m,columns=d,denominator_bits=q.bit_length()-1,
                defect=str(defect),defect_float=float(defect),
                inverse_bound=str(constant),inverse_float=float(constant))
