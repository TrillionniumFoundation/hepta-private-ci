"""Refine two cross columns. Other centers, model proposals and scalar intervals are immutable."""
from fractions import Fraction as F
from struct import Struct

from ..direct_plane.plane import dot,interval
from ..direct_schur.exact import P,norm
from ..model import check


RESIDUAL = Struct("<17b")
COLUMNS = (0,P+2)
OVERHEAD = 14*RESIDUAL.size


def residual(values,center,radius):
    check(len(values)==len(center)==len(radius)==P,"column")
    digits = []
    for x,a,r in zip(values,center,radius,strict=True):
        check(isinstance(a,F) and isinstance(r,F) and r>0 and abs(x-a)<=r,"coarse cover")
        digits.append(round(127*(x-a)/r))
    check(max(map(abs,digits))<=127,"residual")
    return RESIDUAL.pack(*digits)


def refine(data,center,radius):
    check(len(data)==RESIDUAL.size and len(center)==len(radius)==P,"residual size")
    c,d = [],[]
    for digit,a,r in zip(RESIDUAL.unpack(data),center,radius,strict=True):
        check(digit>=-127 and r>0,"residual digit")
        fine = a+digit*r/127
        low,high = max(a-r,fine-r/254),min(a+r,fine+r/254)
        check(a-r<=low<=high<=a+r,"nested")
        c.append((low+high)/2)
        d.append((high-low)/2)
    return c,d


def improved(state,v,z,old,proposal,bounds,center,radius):
    if bounds is None:
        return None
    gram = norm(v),dot(v,z),norm(z)
    refined = interval(state,gram,old,proposal,center,radius)
    check(bounds[0]<=refined[0]<=refined[1]<=bounds[1],"certificate inclusion")
    return refined
