"""Fit an affine row on the entire unit box in exact dyadic arithmetic."""
from itertools import product
import math


def require(q):
    if not q:
        raise ValueError("invalid affine transition")


def fit(row,bits,*,f32=False):
    # row = slopes then intercept. The source values are binary64 encodings.
    require(bits in (24,31) and len(row) in (2,3))
    require(all(type(x) is float and math.isfinite(x) and 0<=x<=1 for x in row))
    q = 1<<bits
    pairs = [x.as_integer_ratio() for x in row]
    den = max(d for n,d in pairs)
    scaled = [n*(den//d)*q for n,d in pairs]
    cap = q*122//125
    require(sum(scaled[:-1])*125<=122*q*den)
    if f32:
        require(all(n*(1<<149)%d==0 for n,d in pairs))
        import struct
        require(all(struct.unpack("<f",struct.pack("<f",x))[0]==x for x in row))
    require(sum(scaled)<=(q*den)+(q*den//(1<<23) if f32 else 0))
    def score(values):
        *delta,b = [den*y-t for y,t in zip(values,scaled,strict=True)]
        return abs(2*b+sum(delta))+sum(map(abs,delta))
    original = tuple(v//den for v in scaled)
    seed = (*original[:-1],min(original[-1],q-sum(original[:-1])))
    baseline = score(seed)
    best = baseline,seed
    choices = []
    for t in scaled[:-1]:
        lower = max(0,(t-baseline+den-1)//den)
        upper = min(cap,(t+baseline)//den)
        choices.append(range(lower,upper+1))
    tried = 0
    for slopes in product(*choices):
        used = sum(slopes)
        if used>cap:
            continue
        center2 = 2*scaled[-1]+sum(scaled[:-1])-den*used
        lower = center2//(2*den)
        for b in {max(0,min(q-used,i)) for i in (lower,lower+1)}:
            candidate = (*slopes,b)
            tried += 1
            best = min(best,(score(candidate),candidate))
    require(tried>0)
    return best[1],dict(start=baseline/(2*den),loss=best[0]/(2*den),
                        improved=best[0]<baseline,tried=tried,clipped=seed!=original)
