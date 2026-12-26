"""Find a dual numerically and verify every coefficient against the exact score equations."""
from fractions import Fraction
import numpy as np
from scipy.optimize import linprog

if __package__:
    from ..rank import dyadic
else:
    from rank import dyadic


def require(ok):
    if not ok:
        raise ValueError("missing certificate")


def linear(x,h,weights):
    require(len(weights)==3)
    n,q = dyadic(x)
    b,t = dyadic(h)
    values = [dyadic(w) for w in weights]
    r = max([t]+[q*m for l,m in values])
    return [b*(r//t)]+[(n@l)*(r//(q*m)) for l,m in values]


def solve(a,y):
    require(len(y)==len(a)==3)
    m = [[Fraction(int(v)) for v in r]+[Fraction(int(b))] for r,b in zip(a,y,strict=True)]
    for j in range(3):
        if not any(row[j] for row in m[j:]):
            raise ValueError("singular dual")
        k = next(i for i in range(j,3) if m[i][j])
        m[j],m[k] = m[k],m[j]
        m[j] = [v/m[j][j] for v in m[j]]
        for i in range(3):
            if i!=j:
                m[i] = [v-m[i][j]*w for v,w in zip(m[i],m[j],strict=True)]
    return [row[-1] for row in m]


def certify(A,b,c,ids):
    require(len(ids)==3 and len(set(ids))==3 and min(ids)>=0 and max(ids)<len(A))
    p = A[ids].T
    z = solve(p,c)
    require(min(z)>=0 and list(p@np.asarray(z,dtype=object))==list(c))
    top = sum(u*v for u,v in zip(z,b[ids],strict=True))
    require(top>0)
    return top,z


def find(A,b,c):
    # Use homogeneous normalization to keep the constraints near unit magnitude.
    norm = np.max(np.abs(A),axis=1)
    keep = np.flatnonzero(norm>0)
    y = norm[keep].astype(float)
    result = linprog(-c.astype(float),A[keep].astype(float)/y[:,None],b[keep].astype(float)/y,
                     bounds=(None,None),method="highs-ds",options={"presolve":False})
    require(result.success)
    ids = keep[np.argsort(result.ineqlin.marginals)[:3]].tolist()
    top,weights = certify(A,b,c,ids)
    return top,weights,ids


def bounds(x,h,weights,u):
    # Every row compared with all 511 rivals. First try a subset for dual search.
    v,_ = dyadic(u)
    scores = [z@v.T for z in linear(x,h,weights)]
    raw = scores[0]
    win = raw.argmax(axis=1)
    def diff(s):
        return s-s[np.arange(len(x)),win,None]
    gap = -diff(raw)
    require((gap>=0).all() and np.sum(gap==0)==len(win))
    slopes = np.stack([diff(r) for r in scores[1:]],axis=2)
    mask = (gap>0)
    proofs,box = [],[]
    shortlist = np.argsort(gap.astype(float),axis=1)[:,1:33]
    subset = np.zeros_like(mask)
    subset[np.arange(len(x))[:,None],shortlist] = True
    for direction in np.eye(3,dtype=int):
        ends = []
        for sign in (-1,1):
            for chosen in (subset,mask):
                try:
                    top,z,ids = find(slopes[chosen],gap[chosen],direction*sign)
                except ValueError:
                    if chosen is mask:
                        raise
                    continue
                break
            rows,cols = (axis[ids] for axis in np.where(chosen))
            proofs.append(dict(bound=str(top),points=rows.tolist(),wins=win[rows].tolist(),
                          rivals=cols.tolist(),weights=list(map(str,z))))
            ends.append(sign*top)
        box.append(ends)
    return box,proofs


def screen(x,h,weights,u,menu,boxes):
    require(len(menu)>0 and len(set(menu))==len(menu) and min(menu)>=0 and max(menu)<len(u))
    rivals = np.delete(np.arange(len(u)),menu)
    require(len(rivals)>0)
    ids = rivals[(h@u[rivals].T).argmax(axis=1)]
    v,_ = dyadic(u)
    def gap(s):
        return s@v[menu].T-(s*v[ids]).sum(axis=1,keepdims=True)
    base,*deltas = [gap(s) for s in linear(x,h,weights)]
    # Round the bounds outwards at a fixed unit. Integer comparison still conservative.
    unit = 1<<40
    undecided = np.zeros_like(base,dtype=bool)
    require(len(boxes)>0)
    for box in boxes:
        value = base*unit
        for d,(lo,hi) in zip(deltas,box,strict=True):
            require(lo<0<hi)
            low,high = int((lo*unit)//1),-int((-hi*unit)//1)
            value += np.maximum(d*low,d*high)
        undecided |= value>=0
    return undecided
