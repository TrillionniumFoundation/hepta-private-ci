"""Exact integer certificates for a fixed public action table. Run from cell_utility."""
import json
import sys
from pathlib import Path
from time import perf_counter_ns as clock
from math import isqrt
from hashlib import sha256
import numpy as np
from .mass_cross import archive,build
from .mass_inputs import need,code
from .mass_score import decision

HERE = Path(__file__).parent
MAX = 2**63-1
DEN = 4096
D = 64
TRI = np.triu_indices(D)
MUL = 1+(TRI[0]!=TRI[1]).astype("i8")
BASE = (0,465,958,1037,850,910,1227,1267)
LABEL = ("old","one","two","three","four")


def mag(x):
    return max(abs(int(x.min())),abs(int(x.max())))


def multiply(x,y):
    need(x.dtype==y.dtype==np.dtype("i8") and x.shape[-1]==y.shape[-2],"product")
    limit = mag(x)*mag(y)*x.shape[-1]
    need(limit<=MAX,"integer product overflow")
    if limit<=2**53:
        return (x.astype(float)@y.astype(float)).astype("i8")
    return x@y


def matrix(a):
    need(a.dtype==np.dtype("i8") and a.ndim==3 and a.shape[1:]==(D,D)
         and 0<len(a)<=1800 and mag(a)<2**32 and np.array_equal(a,a.transpose(0,2,1)),"symmetric")


def old(a):
    matrix(a)
    row = abs(a).sum(2).max(1)
    use = row<=isqrt(MAX)
    out = row.copy()
    if use.any():
        y = a[use]
        # row * row bounds the row norm of each square, including its partial sums.
        z = multiply(y,y) if D*mag(y)**2<=MAX else y@y
        for j,n in zip(np.flatnonzero(use),abs(z).sum(2).max(1).tolist(),strict=True):
            out[j] = min(int(row[j]),isqrt(n)+int(isqrt(n)**2<n))
    return out


def propose(a):
    # Floating point is only used to pick witnesses.
    n = np.ceil(abs(np.linalg.eigvalsh(a)).max(axis=1)).astype("i8")+1
    eye = n[:,None,None]*np.eye(D)
    l = [np.rint(np.linalg.cholesky(eye+s*a)*DEN).astype("i8") for s in (1,-1)]
    return n,l


def certify(a,n,l):
    matrix(a)
    need(n.shape==(len(a),) and n.dtype==np.dtype("i8") and n.min()>=0
         and len(l)==2,"proposal")
    scale = DEN*DEN
    extra = np.zeros_like(n)
    for s,b in zip((1,-1),l,strict=True):
        need(b.shape==a.shape and b.dtype==a.dtype,"witness")
        bound = (mag(n)+mag(a))*scale+D*mag(b)**2
        need((D+2)*bound+scale<=MAX,"certificate overflow")
        r = (s*a+np.eye(D,dtype="i8")*n[:,None,None])*scale-multiply(b,b.transpose(0,2,1))
        diag = np.diagonal(r,axis1=1,axis2=2)
        deficit = (abs(r).sum(2)-abs(diag)-diag).max(1)
        extra = np.maximum(extra,(deficit+scale-1)//scale)
    return n+extra


def tighter(a):
    t = clock()
    base = old(a)
    t1 = clock()
    try:
        n,l = propose(a)
        t2 = clock()
        bound = certify(a,n,l)
        failed = False
    except (np.linalg.LinAlgError,ValueError,FloatingPointError):
        t2 = clock()
        bound = n = base
        failed = True
    t3 = clock()
    tight = np.minimum(base,bound)
    return base,tight,dict(fallback=failed,old_ns=t1-t,proposal_ns=t2-t1,verify_ns=t3-t2,
        count=len(a),reduced=int((tight<base).sum()),base_sum=int(base.sum()),
        tightened_sum=int(tight.sum()),max_extra=int((bound-n).max()),
        max_radius=int(tight.max()),stamp=sha256(tight.astype("<u8").tobytes()).hexdigest())


def encode(v):
    u = np.rint((2**28)*v)
    need(np.isfinite(u).all() and np.max(abs(u))<2**31,"weight range")
    return u.astype("i8")


def state(x,p,sets,q,j):
    rows,y = sets[j]
    model = build("H",x[rows],y,p,q[0])
    if j==0:
        w = np.zeros((60,D,D),dtype="i8")
    else:
        _,parent,u,c = model
        need(np.array_equal(parent,2*p),"parent")
        dense = ((u[:,:,None]*u[:,None,:]).reshape(len(u),-1).T@c).T.reshape(60,D,D)
        w = encode((dense+dense.transpose(0,2,1))*.5)
    return encode(2*p),w


def quant(w,bits):
    top = 2**(bits-1)-1
    s = np.maximum(1,(abs(w).max((1,2))+top-1)//top)[:,None,None]
    b = np.sign(w)*((abs(w)+s//2)//s)
    need(mag(b)<=top,"quantization")
    return s*b


def batch(q):
    z = 31*np.vstack(q)
    need(abs(z-np.rint(z)).max()<1e-9 and np.max(abs(z))<=124 and (z[:,-1]==31).all(),"z")
    return np.rint(z).astype("i8")


def scores(z,p,w):
    g = (z*z).sum(1,keepdims=True)
    l = int(abs(z).sum(1).max())
    need(l*mag(p)*mag(g)+31*l*l*mag(w)<=MAX,"scores")
    v = multiply(z,p)*g
    wt = w[:,TRI[0],TRI[1]].T
    for i in range(0,len(z),512):
        b = z[i:i+512]
        v[i:i+512] += 31*multiply(b[:,TRI[0]]*b[:,TRI[1]]*MUL,wt)
    return v


def mask(approx,g,r):
    need(mag(approx)+mag(g)*mag(r)<=MAX,"interval")
    return approx+g*r>=(approx-g*r).max(1,keepdims=True)


def pairs(a,g,keep,r,full):
    need(mag(a)+mag(g)*mag(r)<=MAX,"pair")
    pick = a.argmax(1)
    out = keep.copy()
    if not full:
        return out & (a+g*r[pick]>=a[np.arange(len(a)),pick,None])
    for i in range(60):
        out &= (a+g*r[i]>=a[:,i,None])
    return out


def rows(m):
    return m.reshape(-1,4,15).any(2)&(m.sum(1)>1)[:,None]


def counts(m,sl):
    m = m[sl]
    v = rows(m)
    return dict(local=int((~v.any(1)).sum()),queries=int(v.sum()),peak=int(v.sum(0).max()),
                loads=v.sum(0).tolist(),columns=int(m.sum()))


def panel(z,p,w,exact,bits,cuts,by_pair):
    g = 31*(z*z).sum(1,keepdims=True)
    low = quant(w,bits)
    a = scores(z,p,low)
    e = w-low
    r,t,cost = tighter(e)
    need(mag(exact)+mag(a)<=MAX and mag(g)*mag(t)<=MAX,"difference")
    need(np.all(abs(exact-a)<=g*t),"direct enclosure")
    m = dict(original=mask(a,g,r),single=mask(a,g,t))
    extra = {}
    if by_pair:
        i,j = np.triu_indices(60,1)
        _,rp,extra = tighter(e[i]-e[j])
        need(mag(rp)<2**32 and len(rp)==1770,"pair bytes")
        table = np.zeros((60,60),dtype="i8")
        table[i,j] = table[j,i] = rp
        m["first"] = pairs(a,g,m["single"],table,False)
        m["all"] = pairs(a,g,m["single"],table,True)
    out = {}
    prev = m["original"]
    for k,f in m.items():
        need(np.all(~f|prev) and np.all(~rows(f)|rows(prev)),"subset")
        need(np.all(f|(exact<exact.max(1,keepdims=True))),"winner")
        prev = f
        size = 16122+15600*bits+(7080 if k in ("first","all") else 0)
        y = {name:counts(f,sl) for name,sl in cuts.items()}
        y["index"] = size
        y["bytes"] = size+155*y["eval"]["queries"]
        out[k] = y
    return dict(summary=out,single=cost,pair=extra,
                unverified_difference=int((a.argmax(1)!=exact.argmax(1))[cuts["eval"]].sum())),m


def run(root):
    x,p,sets,q = archive(root)
    z = batch(q)
    cuts = dict(zip(LABEL,np.split(np.arange(len(z)),np.cumsum(list(map(len,q)))[:-1]),strict=True))
    cuts["eval"] = np.arange(len(q[0]),len(z))
    ref = json.loads((HERE/"mass_cross.json").read_bytes())["stamps"]
    reports = {}
    for j in range(8):
        parent,w = state(x,p,sets,q,j)
        y = scores(z,parent,w)
        picks = y.argmax(1)
        need([decision(picks[cuts[k]]) for k in LABEL]==ref["mask"+str(j)],"floating reference")
        need(((y==y.max(1,keepdims=True)).sum(1)==1).all(),"tied table")
        for bits in (8,12):
            report,m = panel(z,parent,w,y,bits,cuts,j==7)
            if bits==8 or j==7:
                need(int(rows(m["original"])[cuts["eval"]].sum())==(BASE[j] if bits==8 else 90),"replication")
            reports[str(j)+"-"+str(bits)] = report
    return reports


if __name__=="__main__":
    print(code(run(sys.argv[1])))
