"""Use the same summation order for all rows, including threshold ties."""
import numpy as np
from .archive import need
from .events import identity
from .stack import advance,signals,design
from .score import count

PENALTY = (8,1,64)


def threshold(y,choice,gap,sizes):
    need(np.isfinite(gap).all() and len(gap)==sum(sizes),"panel")
    start = sizes.cumsum()-sizes
    good = np.logical_and.reduceat((y==0)|(choice==y),start)
    a = np.maximum.reduceat(np.where(y==0,gap,-np.inf),start)
    b = np.minimum.reduceat(np.where(y!=0,gap,np.inf),start)
    good &= a<b
    if not good.any():
        return 0.,0
    low = a[good]
    high = b[good]
    low = np.where(np.isfinite(low),low,np.nextafter(gap.min(),-np.inf))
    xs = np.unique(low)
    # Upper endpoints do not vote at their own value.
    score = np.searchsorted(np.sort(low),xs,side="right")-np.searchsorted(np.sort(high),xs,side="right")
    i = score.argmax()
    return float(xs[i]),int(score[i])


def compare(d,r):
    z = np.einsum("ij,jk->ik",d,r,optimize=False)
    choice = (1+z[:,1:].argmax(axis=1)).astype(np.int32)
    return choice,z[np.arange(len(z)),choice]-z[:,0]


def source(z,h,data,p,w):
    x,width,y,prev,t,shards = z
    use = shards==p if p>=0 else np.ones(len(y),bool)
    rows = data["shard"]==p if p>=0 else np.ones(len(data["sizes"]),bool)
    sizes = data["sizes"][rows]
    need(np.array_equal(np.repeat(rows,data["sizes"]),use),"whole dialogs")
    sig = signals(w,x[use],width)
    return dict(sizes=sizes,y=y[use],signal=sig,prev=prev[use],pos=t[use],hist=h[use])


def given(d,w,r):
    z = d.get('transform',design)(w,d["signal"],d["pos"],d["prev"],*d["hist"].T,"main")
    return compare(z,r)


def roll(d,w,r,limit,expected=None):
    y,sizes = d["y"],d["sizes"]
    choice,gap = given(d,w,r)
    teacher = np.where(gap>limit,choice,0).astype(np.int32)
    n,k = len(sizes),r.shape[1]
    loc = sizes.cumsum()-sizes
    state = np.full(n,k,np.int32)
    last = state.copy()
    wait = np.full(n,3,np.int32)
    live = np.ones(n,bool)
    out = np.full(len(y),-1,np.int32)
    for j in range(max(sizes)):
        ix = np.flatnonzero(j<sizes)
        v = loc[ix]+j
        inp = tuple(row[v] for row in d["signal"])
        block = d.get('transform',design)(w,inp,d["pos"][v],state[ix],last[ix],wait[ix],"main")
        pred,margin = compare(block,r)
        now = np.where(margin>limit,pred,0)
        need(np.all(~live[ix]|(now==teacher[v])),"prefix")
        state[ix] = out[v] = now
        last[ix],wait[ix] = advance(last[ix],wait[ix],now)
        live[ix] &= y[v]==now
    mask = np.ones(n,bool)
    a,b = (count(d,u,mask,k) for u in (out,teacher))
    need(a["complete"]==b["complete"]==sum(live),"complete")
    need(expected is None or a["complete"]==expected,"limit")
    return dict(free=a,given=b,threshold=float(limit),evidence=identity(choice,gap))
