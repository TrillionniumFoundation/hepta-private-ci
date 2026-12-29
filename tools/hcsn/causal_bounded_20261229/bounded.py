"""Fixed-state causal Q48 mixture. No data access. HIA engine is optional."""
from fractions import Fraction
from itertools import islice
import operator
import struct

Q = 1 << 48
D = 256
K = Q - D + 1
L = Q - 1
BLOCK = struct.Struct("<256Q")
WORD = struct.Struct("<Q")


def _int(v):
    if type(v).__name__ in ("bool", "bool_"):
        raise ValueError("boolean")
    try:
        return operator.index(v)
    except TypeError:
        raise ValueError("integer required") from None


def vector(values):
    v = tuple(_int(x) for x in islice(values, D+1))
    if len(v) != D or min(v) <= 0 or sum(v) != Q:
        raise ValueError("expected 256 positive masses summing to 2**48")
    return v


def _portable_emit(w, x, y):
    masses = [w*i + (Q-w)*j for i,j in zip(x,y)]
    lower = [(K*m+Q*Q-1)//(Q*Q) for m in masses]
    left = Q - sum(lower)
    if not 0 <= left < D:
        raise ArithmeticError("apportionment")
    for i,m in enumerate(masses):
        inc = min(left, (m+Q-1)//Q - lower[i])
        lower[i] += inc
        left -= inc
    if left:
        raise ArithmeticError("short allocation")
    return tuple(lower)


def _portable_update(w, x, y):
    a,b = w*x,(Q-w)*y
    lower,residue = divmod(L*a,a+b)
    return lower + int(residue != 0 or a >= b)


class BoundedMix:
    """A single stream. Predictions and observations must strictly alternate."""
    __slots__ = ("_w","_pending","_engine")

    def __init__(self, engine=None):
        self._w = Q//2
        self._pending = None
        self._engine = engine

    def posterior_q48(self):
        return self._w, Q-self._w

    def snapshot(self):
        if self._pending is not None:
            raise RuntimeError("unfinished forecast")
        return self._w.to_bytes(6,"little")

    @classmethod
    def restore(cls, raw, engine=None):
        if not isinstance(raw,bytes) or len(raw)!=6 or not any(raw):
            raise ValueError("state must be six bytes, nonzero")
        instance=cls(engine)
        instance._w=int.from_bytes(raw,"little")
        return instance

    def predict(self, first, second):
        if self._pending is not None:
            raise RuntimeError("observation required")
        x,y = vector(first),vector(second)
        frame = WORD.pack(self._w)+BLOCK.pack(*x)+BLOCK.pack(*y)
        if self._engine is None:
            answer = _portable_emit(self._w,x,y)
        else:
            answer = BLOCK.unpack(self._engine.emit(frame))
        if min(answer)<=0 or sum(answer)!=Q:
            raise ArithmeticError("invalid output")
        self._pending=frame
        return answer

    def observe(self, byte):
        if self._pending is None:
            raise RuntimeError("forecast required")
        index = _int(byte)
        if not 0 <= index < D:
            raise ValueError("byte")
        x = WORD.unpack_from(self._pending,8+8*index)[0]
        y = WORD.unpack_from(self._pending,2056+8*index)[0]
        if self._engine is None:
            after = _portable_update(self._w,x,y)
        else:
            after = WORD.unpack(self._engine.update(struct.pack("<3Q",self._w,x,y)))[0]
        if not 0 < after < Q:
            raise ArithmeticError("posterior")
        self._w, self._pending = after, None


def regret_bound(n, *, converted_f64=False):
    """Equal start. Rational upper bound vs either fixed expert, in nats."""
    n = _int(n)
    if n < 0:
        raise ValueError("negative length")
    if n==0:
        return Fraction(0)
    ln2 = sum(Fraction(2, (2*j+1)*3**(2*j+1)) for j in range(32))
    ln2 += Fraction(9, 4*65*3**65)
    return ln2 + Fraction(n*(D-1)*(2 if converted_f64 else 1),K) + Fraction(n-1,L)
