"""Causal two-expert Bayes prediction with positive Q48 masses, stdlib only.

Exact unnormalized likelihoods are integers. The posterior is never rounded
for feedback. A bounded rational representative is used only for comparisons
in the 256-way allocator. See README.md for its exactness proof.
"""
from fractions import Fraction
import heapq
import math
import operator

Q = 1 << 48
D = 256
K = Q - D + 1
MAX_DEN = Q * Q
SCALE = 1 << 200


def _integer(x):
    if isinstance(x, bool) or type(x).__name__ in ("bool", "bool_"):
        raise ValueError("boolean")
    try:
        return operator.index(x)
    except TypeError:
        raise ValueError("expected integer") from None


def _vector(values):
    v = tuple(_integer(x) for x in values)
    if len(v) != D or min(v) <= 0 or sum(v) != Q:
        raise ValueError("expected 256 positive Q48 masses summing to 2**48")
    return v


def _allocate(masses, units):
    """Maximize the worst retained ratio with an integer positive simplex.

    The inputs are positive integer numerators with arbitrary common
    denominator. Tie breaking is ascending symbol index.
    """
    size = len(masses)
    if not 1 <= size <= units or min(masses) <= 0:
        raise ValueError("positive simplex")
    total = sum(masses)
    k = units - size + 1
    counts = [(m*k + total - 1)//total for m in masses]
    left = units - sum(counts)
    if not 0 <= left < size:
        raise ArithmeticError("allocation bound")
    if left:
        # Distinct rationals c_i/m_i differ by >= 1/max(m_i)^2.
        # This integer key preserves strict order and all ties exactly.
        shift = 2 * max(masses).bit_length()
        queue = [((count << shift)//m, i)
                 for i, (count, m) in enumerate(zip(counts, masses))
                 if count * total < units * m]
        heapq.heapify(queue)
        for _ in range(left):
            i = queue[0][1]
            counts[i] += 1
            if counts[i] * total < units * masses[i]:
                heapq.heapreplace(queue, ((counts[i] << shift)//masses[i], i))
            else:
                heapq.heappop(queue)
    return tuple(counts)


def from_f64(probabilities):
    """Normalize a positive finite binary64 vector exactly, then apportion."""
    ratios = []
    for x in probabilities:
        if isinstance(x, (bool, str, bytes)) or type(x).__name__ in ("bool", "bool_"):
            raise ValueError("expected real probability")
        x = float(x)
        if not (math.isfinite(x) and x > 0):
            raise ValueError("expected strictly positive finite binary64")
        ratios.append(x.as_integer_ratio())
    if len(ratios) != D:
        raise ValueError("expected 256 probabilities")
    # Binary64 denominators are powers of two, including subnormals.
    max_den = max(d for _, d in ratios)
    return _allocate([n * (max_den//d) for n, d in ratios], Q)


def _representative(a, b):
    """Preserve the sign of all linear comparisons rooted at denominator <= Q²."""
    s = a + b
    if s.bit_length() <= 200:
        return a, b
    lower, rem = divmod(a << 200, s)
    if not rem:
        return lower, SCALE - lower
    midpoint = Fraction(2*lower + 1, 2*SCALE)
    near = midpoint.limit_denominator(MAX_DEN)
    c, d = near.numerator, near.denominator
    if lower*d <= c*SCALE <= (lower+1)*d:
        # The interval has at most one such boundary. Use the endpoint
        # on the same side, or return the boundary itself for exact ties.
        diff = a*d - s*c
        if not diff:
            return c, d-c
        lower += int(diff > 0)
    return lower, SCALE - lower


def _forecast(a, b, x, y):
    if x == y:
        return x
    u, v = _representative(a, b)
    return _allocate([u*i + v*j for i, j in zip(x, y)], Q)


def certify_step(a, b, first, second, emitted):
    """Independent exact retention and optimality checks against the full posterior."""
    a, b = _integer(a), _integer(b)
    if min(a, b) <= 0:
        raise ValueError("prior")
    x, y, z = map(_vector, (first, second, emitted))
    m = [a*i+b*j for i, j in zip(x, y)]
    s = a+b
    worst = 0
    for i in range(D):
        if z[i]*s*Q < K*m[i]:
            raise ArithmeticError("retention failure")
        if z[i]*m[worst] < z[worst]*m[i]:
            worst = i
    # Strictly improving the current worst ratio would require these units.
    needed = sum((z[worst]*v)//m[worst] + 1 for v in m)
    if needed <= Q:
        raise ArithmeticError("allocation is not minimax")
    return worst, needed


def regret_bound(n, *, converted_f64=False):
    """Rigorous rational upper bound in nats, inclusive of Q48 quantization."""
    n = _integer(n)
    if n < 0:
        raise ValueError("negative prefix length")
    if not n:
        return Fraction(0)
    # ln(2) = 2 atanh(1/3). Bound the remaining tail by a geometric series.
    terms = 32
    log2_upper = sum(Fraction(2, (2*j+1)*3**(2*j+1)) for j in range(terms))
    log2_upper += Fraction(9, 4*(2*terms+1)*3**(2*terms+1))
    return log2_upper + Fraction(n*(D-1)*(2 if converted_f64 else 1), K)


class BayesMix:
    """One independent stream. Call predict, then observe exactly one byte."""

    def __init__(self):
        self._a = self._b = self._out = 1
        self._n = 0
        self._pending = None

    @property
    def length(self):
        return self._n

    @property
    def likelihoods(self):
        """Integer numerators (expert 0, expert 1, output), denominator Q**length."""
        return self._a, self._b, self._out

    @property
    def posterior(self):
        """Unrounded posterior numerators. Divide each by their sum."""
        return self._a, self._b

    def posterior_q48(self):
        """Display only. Never used to compute the next prediction."""
        return _allocate(self.posterior, Q)

    def predict(self, first, second):
        if self._pending is not None:
            raise RuntimeError("observe pending forecast first")
        x, y = _vector(first), _vector(second)
        z = _forecast(self._a, self._b, x, y)
        self._pending = x, y, z
        return z

    def observe(self, byte):
        if self._pending is None:
            raise RuntimeError("predict first")
        i = _integer(byte)
        if not 0 <= i < D:
            raise ValueError("byte")
        x, y, z = self._pending
        m = self._a*x[i] + self._b*y[i]
        if z[i]*Q*(self._a+self._b) < K*m:
            raise ArithmeticError("conditional retention")
        a, b, out = self._a*x[i], self._b*y[i], self._out*z[i]
        self._a, self._b, self._out = a, b, out
        self._n += 1
        self._pending = None

    def check_prefix(self):
        """Check the stronger joint inequality with integers, without taking logs."""
        if self._pending is not None:
            raise RuntimeError("observation pending")
        if (self._out << (48*self._n+1)) < (self._a+self._b)*pow(K, self._n):
            raise ArithmeticError("prefix bound")
        return True
