"""Padded direct solves. The returned candidate is read from the actual owned child output."""
from fractions import Fraction as F
from hashlib import sha256
from struct import pack,unpack
import numpy as np
from budget159.reproduce import require
from ..ldl.check import native


RIDGE = 1/4096


def system(rows):
    g = sum(x for x,y in rows)/len(rows)
    h = sum(y for x,y in rows)/len(rows)
    require(g.shape==(49,49) and h.shape==(49,3) and np.array_equal(g,g.T),"normal system")
    return g,h


def packet(g,h):
    m = np.zeros((53,53),dtype="<f8")
    m[:49,:49] = g
    r = np.zeros((3,53),dtype="<f8")
    r[:,:49] = h.T
    return m.tobytes()*3+r.tobytes()+pack("<d",RIDGE)


def scalar(raw):
    """Host binary64, separate multiply/subtract, compute the common G factor once."""
    g = unpack("<2809d",raw[:22472])
    require(raw[:22472]*3==raw[:67416],"common block")
    b = unpack("<159d",raw[67416:-8])
    lam, = unpack("<d",raw[-8:])
    d,l = [],[[] for _ in range(53)]
    for j in range(53):
        for i in range(j,53):
            s = g[i*53+j]+lam if i==j else g[i*53+j]
            for k in range(j):
                s -= (l[i][k]*d[k])*l[j][k]
            if i==j:
                require(s>0,"nonpositive pivot")
                d.append(s)
            else:
                l[i].append(s/d[j])
    values = []
    for c in range(3):
        y = []
        for i in range(53):
            s = b[c*53+i]
            for j in range(i):
                s -= l[i][j]*y[j]
            y.append(s)
        z = [s/t for s,t in zip(y,d,strict=True)]
        x = z.copy()
        for i in range(52,-1,-1):
            for j in range(i+1,53):
                x[i] -= l[j][i]*x[j]
        values.extend(x)
    words = sum(l,[])+d+z+values
    return pack("<1643d",*words),pack("<159d",*values)


def fixture(raw):
    tmp,out = scalar(raw)
    start = [raw,b"\xa5"*13144,b"\x5a"*1272]
    end = [raw,tmp,out]
    specs = [dict(argument=i,kind="mutbuf" if i else "readbuf",
                  byte_length=len(q),sha256=sha256(q).hexdigest()) for i,q in enumerate(end)]
    return dict(function="ldl159_rne",arguments=[dict(bytes_hex=q.hex()) for q in start],
                expected=dict(status="returned",values=[0],buffers=specs)),end


def solve(kernel,case,end):
    captured,t = native(kernel,case)
    require(captured==end,"buffers")
    x = np.frombuffer(captured[2],dtype="<f8").reshape(3,53)
    require(np.isfinite(x).all() and not np.any(x[:,49:]),"solution")
    return x[:,:49].copy(),t


def positive(q):
    """Exact symmetric elimination after scaling every entry to an integer."""
    n = len(q)
    factor = max(x.denominator for row in q for x in row)
    a = [[int(x*factor) for x in row] for row in q]
    require(all(a[i][j]==a[j][i] and a[i][j]==q[i][j]*factor
                for i in range(n) for j in range(n)),"symmetric dyadics")
    for k in range(n):
        pivot = a[k][k]
        require(pivot>0,"leading minor")
        if k==n-1:
            break
        prev = a[k-1][k-1] if k else 1
        for i in range(k+1,n):
            for j in range(k+1,i+1):
                val,rem = divmod(a[i][j]*pivot-a[i][k]*a[k][j],prev)
                require(rem==0,"inexact leading minor")
                a[i][j] = a[j][i] = val


def certify(g,h,v):
    q = g+np.eye(49)*RIDGE
    require(np.isfinite(v).all() and np.array_equal(q.T,q),"coordinates")
    mu = F(RIDGE)/2
    positive([[F(x)-(mu if i==j else 0) for j,x in enumerate(row)] for i,row in enumerate(q)])
    as_f = lambda x: np.asarray([[F(t) for t in row] for row in x],dtype=object)
    residual = as_f(v)@as_f(q)-as_f(h.T)
    squared = sum(r*r for r in residual.flat)
    require(squared < F(1,10**20),"normal residual")
    def up(x):
        return float(np.nextafter(float(x),np.inf))
    return dict(mu=str(mu),squared_residual_upper=up(squared),
                unconstrained_gap_upper=up(squared/mu),squared_distance_upper=up(squared/(mu*mu)))
