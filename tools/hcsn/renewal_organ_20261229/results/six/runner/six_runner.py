"""Viterbi scores of the winning six-word utterance and its best distinct rivals.

score(emissions, lens, leave, gaps, y) returns three float64 vectors.
No speech material or fitting dependencies. NumPy only.
"""
import numpy as np

SIZES=(4,4,4,25,10,4)
ACTION=(0,1,3,4)


def _require(v,msg):
    if not v:
        raise ValueError(msg)


def _run(emissions,lens,leave,gaps,y,sizes,strict,with_error):
    e,l,p,g,a=map(np.asarray,(emissions,lens,leave,gaps,y))
    _require(e.ndim==4 and e.dtype.kind=='f' and e.dtype.itemsize<=8,'floating emissions [N,T,W,H]')
    n,t,w,h=e.shape
    _require(w==sum(sizes) and h>=1 and len(sizes)==6,'width')
    _require(l.shape==(n,) and l.dtype.kind in 'iu' and (l>=0).all() and (l<=t).all(),'lengths')
    _require(a.shape==(n,6) and a.dtype.kind in 'iu','winner shape')
    _require(p.shape==(w,) and g.shape==(2,7),'transitions')
    for v in (p,g):
        _require(v.dtype.kind=='f' and v.dtype.itemsize<=8 and np.all(v>0) and np.all(v<1),'transition values')
    valid=((a>=0)&(a<np.asarray(sizes))).all(axis=1)
    _require(np.all(valid | (a==-1).all(axis=1)),'winner range or partial answer')
    m=4 if strict else 3
    first=np.cumsum((0,)+sizes[:-1])
    slot=np.repeat(np.arange(6),sizes)
    diff=(np.arange(w)-first[slot])!=a[:,slot]
    act=diff & np.isin(slot,ACTION)
    # Match six_viterbi.search: transition logs evaluated in the input dtype.
    yes,stop=np.log(g)
    no,keep=np.log1p(-g)
    jump=np.log(p)
    stay=np.log1p(-p)
    if with_error:
        M=np.full(n,max(1.,*(float(np.max(np.abs(ar))) for ar in (yes,stop,no,keep,jump,stay))))
    # Channels 0=any, 1=any slot differs, 2=action differs, 3=only winner.
    F=np.full((m,n,w,h),-np.inf)
    L=np.empty_like(F)
    gap=np.full((m,n,7),-np.inf)
    cut=np.full_like(gap,-np.inf)
    cut[0,:,0]=0.
    if strict:
        cut[3,:,0]=0.
    result=np.full((m,n),-np.inf)
    limit=int(l.max(initial=0))
    with np.errstate(over='raise',invalid='raise',under='ignore'):
        for j in range(limit):
            obs=e[:,j]
            # Ignore non-finite padding beyond the declared end of the utterance.
            if np.any(l<=j):
                obs=np.where((l>j)[:,None,None],obs,0.)
            _require(not np.isnan(obs).any() and not np.isposinf(obs).any(),'active NaN or +inf')
            if with_error:
                mag=np.abs(obs)
                mag[~np.isfinite(mag)]=0.
                M=np.maximum(M,mag.max(axis=(1,2)))
            entering=np.maximum(cut+no,gap+stop)
            gap=np.maximum(cut+yes,gap+keep)
            left0=L[:,:,:,0]
            np.take(entering,slot,axis=2,out=left0)
            np.copyto(left0[1],left0[0],where=diff)
            np.copyto(left0[2],left0[0],where=act)
            if strict:
                np.copyto(left0[3],-np.inf,where=diff)
            np.add(F[:,:,:,:-1],jump[None,None,:,None],out=L[:,:,:,1:])
            np.add(F,stay[None,None,:,None],out=F)
            np.maximum(F,L,out=F)
            np.add(F,obs[None],out=F)
            last=F[:,:,:,-1]+jump
            cut[:,:,0]=-np.inf
            cut[:,:,1:]=np.maximum.reduceat(last,first,axis=2)
            done=l==j+1
            if np.any(done):
                result[:,done]=np.maximum(cut[:,done,-1]+no[-1],gap[:,done,-1]+stop[-1])
    best,alt6,alt4=result[:3]
    _require(np.all(best>=alt6) and np.all(alt6>=alt4),'nonmonotone rivals')
    _require(np.array_equal(valid,np.isfinite(best)),'winner feasibility')
    if strict:
        _require(np.array_equal(result[3],best),'supplied six-word string not optimal')
    if with_error:
        # Budget for additions of represented log/score terms, not error of the frontend.
        k=2*l.astype(np.float64)+7.
        _require(np.all(k<=2**30),'numerical certificate range')
        bound=(k*k*np.ldexp(1.,-51))*M
        gaps_out=[]
        for rival in (alt6,alt4):
            x=np.full(n,-np.inf)
            rows=valid & np.isfinite(rival)
            with np.errstate(over='ignore',under='ignore'):
                lo=np.nextafter(best[rows]-rival[rows],-np.inf)-2*bound[rows]
                x[rows]=np.nextafter(lo,-np.inf)
            gaps_out.append(x)
        return best,alt6,alt4,*gaps_out
    return best,alt6,alt4


def score(emissions,lens,leave,gaps,y,*,strict=True):
    """Return (best, different_six, different_action) with -inf for empty path sets.

    y is any optimum ordered six-slot string, or all -1 iff no path. The action is
    slots 0,1,3,4. strict=False skips optimality checking and trusts the caller.
    """
    return _run(emissions,lens,leave,gaps,y,SIZES,strict,False)


def certified(emissions,lens,leave,gaps,y):
    """Return score() plus conservative lower bounds for the two margins.

    A missing winner OR missing rival returns -inf as a conservative gate value.
    Bounds concern represented addends, not classification accuracy. Use separate
    validity and silence detection before any ranking or potential action.
    """
    return _run(emissions,lens,leave,gaps,y,SIZES,True,True)
