"""One bid per competing service, a single winner or none for each request."""
import numpy as np

from hint_guard import score
from massive_panel import require
from reserve_gate import change,counts,criterion,indicators,predict
from reserve_trial import support
from wide_edit import unit


def compete(bids):
    # Each column is one service. A tie at the top sends no message.
    require(bids.ndim==2 and bids.shape[1]>=2 and np.isfinite(bids).all(),"bids")
    order=np.partition(bids,-2,axis=1)
    peak=order[:,-1,None]
    next_best=order[:,-2,None]
    eligible=(bids==peak)&(peak>next_best)
    require((eligible.sum(1)<=1).all(),"overlap")
    return eligible,dict(absolute=bids,discount=bids-.5*next_best,margin=bids-next_best)


def scalar_scores(x,y,p,queries,origin):
    u=unit(x-origin)
    z=unit(queries-origin)
    match=score(u,y,unit(p-origin),z)
    return match.max(1)


def propose(q,menus,queries):
    # The readouts remain local, including when ranking services by global centering.
    out=[]
    for m,setting in zip(q["menu"],menus,strict=True):
        x,y,p,_=support(q,m)
        a,base,blend=predict(x,y,p,queries,setting["proxy"]["base"])
        shared=scalar_scores(x,y,p,queries,q["x"].mean(axis=0))
        nn=(unit(queries)@unit(x).T).max(axis=1)
        out.append((a,base,blend,shared,nn))
    return out


def schedules(prediction):
    variants={}
    for j,k in enumerate(("local","pooled","raw"),2):
        bids=np.column_stack([r[j] for r in prediction])
        candidate,scores=compete(bids)
        for mode,z in scores.items():
            variants[k+"_"+mode]=(candidate,z)
    return variants


def choose(rows,base,eligible,bid):
    # A baseline fallback can produce multiple answers. Use the best feasible
    # eligible subset instead, reporting any failure to dominate the original.
    require(eligible.shape==bid.shape==base.shape and bid.ndim==1 and
            eligible.dtype==base.dtype==bool and np.isfinite(bid).all(),"scores")
    ref=counts(rows,base)
    ok=np.flatnonzero(eligible)
    order=ok[np.argsort(-bid[ok],kind="stable")]
    values=bid[order]
    end=np.flatnonzero(np.r_[values[1:]!=values[:-1],True]) if len(order) else []
    table={k:np.cumsum(x[order]) for k,x in rows.items()}
    best=None
    choice=None
    for j in [-1,*end]:
        delta=change(ref,{k:(0 if j<0 else int(v[j])) for k,v in table.items()})
        errors=tuple(delta[k] for k in ("unknown","other","adaptive_miss","bp_miss"))
        if max(errors)>0:
            continue
        a,b=delta["adaptive_hit"],delta["bp_hit"]
        key=(min(a,b),a+b,-errors[0],-errors[1],-sum(errors[2:]),-int(j))
        if best is None or key>best:
            best=key
            choice=None if j<0 else float(values[j])
    return choice


def decision(eligible,score,cut):
    return np.zeros_like(eligible) if cut is None else eligible&(score>=cut)


def record(labels,actions,before,gate):
    rows=indicators(labels,actions)
    totals=counts(rows,gate)
    delta=change(counts(rows,before),totals)
    return dict(total=totals,delta=delta,passed=criterion(delta))
