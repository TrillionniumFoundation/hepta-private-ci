"""Integer lower bounds for exact-real terminal LayerNorm with the stored float32 inputs."""
from fractions import Fraction as F
from math import isqrt
import numpy as np

D,Q,S = 128,1<<18,1<<12
SQ = isqrt(D*S*S)
CEIL = 12


def check(ok):
    if not ok:
        raise ValueError("direction proof assumptions")


def exact_center(column):
    # Common denominator for the stored values after subtracting their mean.
    check(column.shape==(D,) and column.dtype==np.float32 and np.isfinite(column).all())
    pairs = [float(v).as_integer_ratio() for v in column]
    den = max(b for a,b in pairs)
    x = [a*(den//b) for a,b in pairs]
    total = sum(x)
    words = [D*t-total for t in x]
    return words,D*den


def radius2(column,eps):
    x,den = exact_center(column)
    return F(sum(t*t for t in x),den*den)+D*F(eps)


def direction(column):
    x,den = exact_center(column)
    square = sum(t*t for t in x)
    check(square>0)
    # Each coordinate is truncated toward zero, strictly less than 1/Q error.
    enc = [isqrt(t*t*Q*Q//square)*(1 if t>=0 else -1) for t in x]
    return np.asarray(enc,dtype=np.int64),F(square,den*den)


def integer(data):
    # Products of binary32 values are exact binary64, including subnormals of float32.
    check(data.dtype==np.float64 and np.isfinite(data).all())
    x = np.rint(data*Q)
    check(np.max(np.abs(x))<=1<<26)
    return x.astype(np.int64)


class Verifier:
    def __init__(self,head,gain,bias):
        check(head.ndim==2 and head.shape[1]==D and len(head)>1)
        check(gain.shape==bias.shape==(D,))
        check(all(x.dtype==np.float32 for x in (head,gain,bias)))
        raw = head.astype(np.float64)
        self.v = integer(raw*gain)
        self.b = integer(raw*bias).sum(axis=1)
        # Individual squares <= 2^52, accumulated <= 2^59.
        bound = isqrt(int(np.einsum("ij,ij->i",self.v,self.v).max()))+1
        self.maxgap = F(2*bound+CEIL,Q)
        # Dot error for v_diff.d with v_diff rounded to nearest and d toward zero.
        self.rounding = CEIL*(F(CEIL,Q)+F(2*bound*CEIL,Q*Q))+F(D,Q)

    def prove(self,vector,target,rad=4):
        check(type(target) is int and 0<=target<len(self.v) and type(rad) is int and rad>=0)
        d,n2 = direction(vector)
        value = self.v@d
        diff = value[target]-value
        bias = self.b[target]-self.b
        # Avoid overflow in signed integer distance computation.
        check(int(np.abs(diff).max())*(SQ+1)+int(np.abs(bias).max())*Q*S<1<<63)
        lower = diff*SQ+np.minimum(0,diff)+bias*(Q*S)
        lower[target] = np.iinfo(np.int64).max
        anchor = F(int(lower.min()),Q*Q*S)-self.rounding
        low = isqrt(n2.numerator*Q*Q//n2.denominator)
        check(low>0)
        for k in range(13):
            length = F((1<<k)*low,Q)
            margin = anchor-2*CEIL*rad*self.maxgap/length
            if (length>rad and margin>=F(1,2)) or k==12:
                column = np.ldexp(vector,k-3)
                check(column.dtype==np.float32 and np.isfinite(column).all())
                check(all(F(float(a))*8==F(float(b))*(1<<k) for a,b in zip(column,vector,strict=True)))
                return column,dict(qualified=length>rad and margin>=F(1,2),scale=1<<k,
                                   min_length=str(length),anchor=str(anchor),bound=str(margin),
                                   radius=rad,gap_norm=str(self.maxgap),rounding=str(self.rounding))
