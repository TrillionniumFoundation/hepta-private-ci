"""Exact finite second jets. Source-only authoring; no AD/model imports."""
from dataclasses import dataclass
from fractions import Fraction

F = Fraction


def rat(value):
    if isinstance(value, bool) or isinstance(value, float):
        raise TypeError("exact rational input required")
    if not isinstance(value, (int, str, Fraction)):
        raise TypeError("unsupported rational input")
    return F(value)


@dataclass(frozen=True)
class Jet:
    v: Fraction
    g: tuple
    h: tuple

    def __post_init__(self):
        n = len(self.g)
        if not 1 <= n <= 8 or len(self.h) != n:
            raise ValueError("invalid jet dimension")
        if any(len(row) != n for row in self.h):
            raise ValueError("invalid Hessian shape")
        object.__setattr__(self, "v", rat(self.v))
        object.__setattr__(self, "g", tuple(rat(a) for a in self.g))
        object.__setattr__(self, "h",
                           tuple(tuple(rat(a) for a in row) for row in self.h))
        if any(self.h[i][j] != self.h[j][i]
               for i in range(n) for j in range(n)):
            raise ValueError("asymmetric Hessian")

    @property
    def n(self):
        return len(self.g)

    @classmethod
    def const(cls, value, n):
        z = (F(0),) * n
        return cls(rat(value), z, (z,) * n)

    @classmethod
    def variable(cls, value, index, n):
        if not 0 <= index < n:
            raise ValueError("variable index")
        z = (F(0),) * n
        g = tuple(F(int(i == index)) for i in range(n))
        return cls(rat(value), g, (z,) * n)

    def _other(self, other):
        if not isinstance(other, Jet):
            return Jet.const(other, self.n)
        if other.n != self.n:
            raise ValueError("jet dimension mismatch")
        return other

    def __add__(self, other):
        b = self._other(other)
        return Jet(self.v + b.v, tuple(a + c for a, c in zip(self.g, b.g)),
                   tuple(tuple(self.h[i][j] + b.h[i][j] for j in range(self.n))
                         for i in range(self.n)))

    __radd__ = __add__

    def __neg__(self):
        return Jet(-self.v, tuple(-a for a in self.g),
                   tuple(tuple(-a for a in row) for row in self.h))

    def __sub__(self, other):
        return self + (-self._other(other))

    def __rsub__(self, other):
        return self._other(other) - self

    def __mul__(self, other):
        b = self._other(other)
        return Jet(self.v * b.v,
                   tuple(self.g[i] * b.v + self.v * b.g[i]
                         for i in range(self.n)),
                   tuple(tuple(self.h[i][j] * b.v + self.v * b.h[i][j]
                               + self.g[i] * b.g[j] + self.g[j] * b.g[i]
                               for j in range(self.n))
                         for i in range(self.n)))

    __rmul__ = __mul__

    def reciprocal(self):
        if self.v == 0:
            raise ZeroDivisionError("zero jet base value")
        return Jet(1 / self.v, tuple(-a / self.v**2 for a in self.g),
                   tuple(tuple(2 * self.g[i] * self.g[j] / self.v**3
                               - self.h[i][j] / self.v**2
                               for j in range(self.n))
                         for i in range(self.n)))

    def __truediv__(self, other):
        return self * self._other(other).reciprocal()

    def __rtruediv__(self, other):
        return self._other(other) * self.reciprocal()

    def __pow__(self, exponent):
        if exponent != 2:
            raise ValueError("only the fixed square primitive is supported")
        return self * self

    def detached(self):
        return Jet.const(self.v, self.n)

    def log_differentials(self):
        if self.v <= 0:
            raise ValueError("log score requires strictly positive value")
        s = tuple(a / self.v for a in self.g)
        t = tuple(tuple(self.h[i][j] / self.v - s[i] * s[j]
                        for j in range(self.n)) for i in range(self.n))
        return s, t

    def record(self):
        return {"v": str(self.v), "g": [str(a) for a in self.g],
                "h": [[str(a) for a in row] for row in self.h]}


def product(items, n):
    answer = Jet.const(1, n)
    for item in items:
        answer = answer * item
    return answer


def normalized_positive(items):
    if not items or any(not isinstance(a, Jet) for a in items):
        raise ValueError("positive jet vector required")
    if any(a.n != items[0].n or a.v <= 0 for a in items):
        raise ValueError("positive, equally sized jets required")
    total = sum(items, Jet.const(0, items[0].n))
    return tuple(a / total for a in items)


def square_pair(left, right):
    return normalized_positive((1 + left**2, 1 + right**2))
