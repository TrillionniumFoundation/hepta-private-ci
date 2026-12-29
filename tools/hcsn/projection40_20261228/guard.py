"""Check numerical ACT ranking for an externally supplied eligibility mask.

All certificates and fallbacks concern only real arithmetic on stored float32
operands. They confer no calibration status or execution authority.
"""
from math import isqrt

import numpy as np

from .encoder import Q, ROLES, SIZES, coefficients, evaluate, heads, quantize, require

L = 1 << 149  # Every finite float32 value is an exact multiple of 1/L.
K = L * L // Q
ACT = ROLES.index("ACT")


def exact_vector(a):
    require(type(a) is np.ndarray and a.ndim == 1 and a.dtype == np.float32 and
            a.size and np.isfinite(a).all(), "finite F32 vector required")
    values = []
    for item in a.tolist():
        numerator, denominator = item.as_integer_ratio()
        values.append(numerator * (L // denominator))
    return values


def upper_norm(row):
    total = sum(x*x for x in row)
    return 0 if total == 0 else isqrt(total-1)+1


def rank(scores, eligible):
    """Index zero is a fixed zero. In an exact tie use the lowest allowed index."""
    return max([0]+[j+1 for j, ok in enumerate(eligible) if ok],
               key=lambda i: scores[i-1] if i else 0)


class CheckedACT:
    def __init__(self, w, b, prices):
        require(type(w) is np.ndarray and w.ndim == 2 and w.shape[0] == 4 and
                w.shape[1] in SIZES.values() and type(b) is np.ndarray and b.shape == (4,),
                "full ACT dimensions")
        self.width = w.shape[1]
        self.rows = [exact_vector(row) for row in w]
        self.bias = exact_vector(b)
        self.bank = heads(prices)
        p = quantize(coefficients(self.width))
        m, bias = [a[4*ACT:4*ACT+4] for a in self.bank]
        self.constants = []
        self.norms = []
        for i, row in enumerate(m):
            # Exact integer MP. The 40 products of bounded words fit signed 64 bits.
            require(int(np.abs(row).sum())*int(np.abs(p).max()) < 1 << 63, "MP bound")
            mp = (row @ p).tolist()
            residual = [a-t*(L//Q**2) for a,t in zip(self.rows[i], mp)]
            self.norms.append(upper_norm(residual))
            # Units of 1/L**2. Round input and projected features to nearest,
            # then truncate the head score toward zero after adding its bias.
            fixed = (sum(map(abs, mp)) * (L**2//(2*Q**3))
                     + sum(map(abs, row.tolist())) * (L**2//(2*Q**2))
                     + K + L*abs(self.bias[i]-int(bias[i])*(L//Q)))
            self.constants.append(fixed)

    def exact(self, values):
        return [sum(a*b for a,b in zip(values, row)) + L * bias
                for row, bias in zip(self.rows, self.bias)]

    def _compare(self, h, projected, eligible, audit_all=False):
        """projected must be the checked encoder result for precisely these h rows."""
        require(type(h) is np.ndarray and h.ndim == 2 and h.dtype == np.float32 and
                h.shape[1] == self.width and len(h) and float(np.max(np.abs(h))) <= 8,
                "invalid full states")
        require(type(eligible) is np.ndarray and eligible.dtype == bool and
                eligible.shape == (len(h), 4), "eligibility must be external")
        require(type(projected) is np.ndarray and projected.shape == (len(h), 40), "projection")
        approx = evaluate(projected, *self.bank)[:, ACT]
        records = []
        for vector, q, legal in zip(h, approx, eligible):
            values = exact_vector(vector)
            radius = upper_norm(values)
            errors = [a + radius*b for a,b in zip(self.constants, self.norms)]
            scores = [K*t for t in q.tolist()]
            first = rank(scores, legal)
            lower = [0]+[s-e for s,e in zip(scores, errors)]
            upper = [0]+[s+e for s,e in zip(scores, errors)]
            clear = all(lower[first] > upper[j] for j, ok in enumerate([True, *legal])
                        if ok and j != first)
            result = first
            if not clear or audit_all:
                true = self.exact(values)
                require(all(abs(s-t) <= e for s,t,e in zip(scores, true, errors)),
                        "exact score outside certificate")
                other = rank(true, legal)
                require(not clear or first == other, "unsound certificate")
                if not clear:
                    result = other
            records.append((first, clear, result))
        return records


def checked_rankings(encoder, dll, h, w, b, prices, eligible, audit_all=False):
    """Encode complete inputs internally so stale projected features cannot be reused."""
    verifier = CheckedACT(w, b, prices)
    require(verifier.width == encoder.width, "wrong parent width")
    z, _ = encoder.encode(dll, h)
    return verifier._compare(h, z, eligible, audit_all)
