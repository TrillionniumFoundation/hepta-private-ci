"""Common menu gate with separate misclassification and two rejection budgets."""
import numpy as np

from hint_guard import score
from hint_readout import accept,fit
from massive_panel import require
from pooled_trial import center
from wide_edit import gradient

METHODS=("adaptive","bp")


def indicators(y,actions):
    # -1 means a genuinely unknown request, -2 is a different service.
    require(y.ndim==1 and y.size>0 and np.issubdtype(y.dtype,np.signedinteger)
            and np.min(y)>=-2 and set(actions)==set(METHODS),"scope")
    known=y>=0
    rows={}
    for name in METHODS:
        a=actions[name]
        require(a.shape==y.shape and np.issubdtype(a.dtype,np.signedinteger)
                and (a>=0).all(),"actions")
        rows[name+"_hit"]=known&(y==a)
        rows[name+"_miss"]=known&(y!=a)
    rows["other"]=y==-2
    rows["unknown"]=y==-1
    return rows


def counts(rows,gate):
    require(gate.dtype==bool and all(x.shape==gate.shape for x in rows.values()),"decisions")
    return {key:int((marked&gate).sum()) for key,marked in rows.items()}


def change(old,new):
    require(set(old)==set(new),"columns")
    return {k:new[k]-v for k,v in old.items()}


def criterion(delta):
    return (min(delta["adaptive_hit"],delta["bp_hit"])>0 and
            max(delta["other"],delta["unknown"],delta["adaptive_miss"],delta["bp_miss"])<=0)


def calibrate(y,actions,base,blend):
    """Sort once, evaluate only full groups of ties. Stay at baseline on no gain."""
    rows=indicators(y,actions)
    require(blend.shape==y.shape and np.isfinite(blend).all() and
            all(b.any() for b in (y>=0,y==-2,y==-1)),"calibration panels")
    ref=counts(rows,base)
    order=np.argsort(-blend,kind="stable")
    values=blend[order]
    last=np.r_[values[1:]!=values[:-1],True]
    gains={k:np.cumsum(m[order])[last]-ref[k] for k,m in rows.items()}
    best=None
    chosen=None
    for j,t in enumerate(values[last]):
        delta={k:int(v[j]) for k,v in gains.items()}
        if criterion(delta):
            h,b=delta["adaptive_hit"],delta["bp_hit"]
            key=(min(h,b),h+b,-delta["unknown"],-delta["other"],
                 -delta["adaptive_miss"]-delta["bp_miss"],float(t))
            if best is None or key>best:
                best=key
                chosen=float(t)
    mask=base if chosen is None else blend>=chosen
    observed=counts(rows,mask)
    return dict(cut=chosen,base=ref,selected=observed,delta=change(ref,observed))


def remap(labels,menu):
    require(labels.ndim==menu.ndim==1 and (menu>=0).all() and len(set(menu))==len(menu)
            and (labels>=-1).all(),"intent vocabulary")
    result=np.where(labels<0,-1,-2).astype(np.int64)
    for j,c in enumerate(menu):
        result[labels==c]=j
    return result


def predict(raw,y,names,queries,base):
    train,z=center(raw,y,names,queries)
    actions=dict(adaptive=fit(*train).act(z),bp=gradient(*train,[0,16,16]).act(z))
    values=score(*train,z).max(axis=1)
    original=accept(raw,queries,base)
    return actions,original,values
