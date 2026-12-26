"""Marginal utility of a delivered correct word under a fixed procurement rule."""

import numpy as np
from scipy.optimize import minimize
from scipy.special import logsumexp,softmax

import outcome_table


def receipts(data):
    req=data["request"]
    n=len(data["root"])
    q=data["quality"][:,1:4]
    if (
        not np.all((q>=0)&(q<=1)) or not np.isin(data["quality"][:,0],[0,1]).all()
        or not np.array_equal(np.bincount(req,weights=data["prob"]),np.ones(n))
        or not np.array_equal(req//2,np.arange(len(req))//3)
        or not np.array_equal(data["root"]//2,np.arange(n)%2)
    ):
        raise ValueError("occupation")
    net0=q.sum(1)/8-(req%2)/128
    change=.125+q.min(1)/2
    wrong=-np.expm1(-4*net0)/4
    gain=-np.exp(-4*net0)*np.expm1(-4*change)/4
    if (gain<=0).any() or not np.isfinite(gain).all():
        raise ArithmeticError("letter value")
    return wrong,gain,net0,change


def cells(data,choice):
    wrong,gain,net0,change=receipts(data)
    req=data["request"]
    prob=data["prob"]
    p=(choice==data["label"]).astype(float)
    keys=(4*data["root"]+data["signal"])[req]
    counts=np.bincount(4*data["root"]+data["signal"],minlength=16)
    if (
        choice.shape!=req.shape or not np.isin(choice,range(4)).all()
        or min(counts)==0 or not np.array_equal(np.bincount(keys,weights=prob),counts)
    ):
        raise ValueError("word choice or cell law")
    amount=np.bincount(keys,weights=prob*(wrong+p*gain))
    v=(amount/counts).reshape(4,4)
    w=counts.reshape(4,4)
    rho=w/w.sum(1,keepdims=True)
    h=(rho*v*(1-v)).sum(1)
    derivative=(1-2*h[:,None])*(1-2*v)
    J=float(w.sum(1)@(h*(1-h))/counts.sum())
    if (
        abs(float(outcome_table.risk(counts,amount))-J)>2e-14
        or np.min(derivative)<=0 or not np.isfinite(derivative).all()
    ):
        raise ArithmeticError("recursion")
    byrow=derivative.ravel()[keys]
    metrics=dict(
        J=J,accuracy=float(prob@p/counts.sum()),net=float(prob@(net0+p*change)/counts.sum()),
        by_prompt=[float(np.sum((prob*p)[req%2==k])*2/counts.sum()) for k in range(2)],
    )
    return metrics,dict(cell=v,inner=h,law=w/counts.sum(),slope=derivative),{
        "S":prob,"T":prob*gain,"W":prob*gain*byrow,
    }


def decomposition(before,after):
    r=before["law"]
    if not np.array_equal(r,after["law"]):
        raise ValueError("different task population")
    v=after["cell"]-before["cell"]
    a=after["inner"]-before["inner"]
    tangent=float((r*before["slope"]*v).sum())
    inner_cost=float((r*(1-2*before["inner"][:,None])*v**2).sum())
    outer_cost=float(r.sum(1)@(a*a))
    return dict(linear=tangent,inner=inner_cost,outer=outer_cost,change=tangent-inner_cost-outer_cost)


def standardize(raw,mass):
    p=mass/mass.sum()
    center=p@raw
    sd=np.sqrt(p@((raw-center)**2)).clip(min=.01)
    x=np.column_stack(((raw-center)/sd,np.ones(len(raw))))
    return x,center,sd


def objective(flat,x,logits,target,w,penalty):
    a=flat.reshape(-1,4)
    y=logits+x@a
    d=softmax(y,axis=1)
    d[np.arange(len(y)),target]-=1
    val=w@(logsumexp(y,axis=1)-y[np.arange(len(y)),target])+.5*penalty*(flat@flat)
    grad=(x.T@(w[:,None]*d)).ravel()+penalty*flat
    return float(val),grad


def optimize(x,logits,target,mass,penalty):
    if not (np.isfinite(mass).all() and (mass>0).all() and penalty>0):
        raise ValueError("weights")
    w=mass/mass.sum()
    y=np.zeros(x.shape[1]*4)
    args=(x,logits,target,w,penalty)
    initial=objective(y,*args)[0]
    ans=minimize(
        objective,y,args=args,jac=True,method="L-BFGS-B",
        options={"maxiter":500,"maxls":40,"ftol":1.e-14,"gtol":1.e-9},
    )
    a=ans.x.reshape(-1,4)
    val,grad=objective(ans.x,*args)
    if not np.isfinite(a).all() or not np.isfinite(val) or not np.isfinite(grad).all():
        raise ArithmeticError("nonfinite fit")
    residual=float(np.linalg.norm(grad))
    upper=residual**2/(2*penalty)
    return a,dict(
        initial=initial,final=val,residual=residual,upper=upper,
        eligible=bool(upper<=1.e-6 and val<=initial+1.e-12),
        status=int(ans.status),success=bool(ans.success),steps=int(ans.nit),evaluations=int(ans.nfev),
        ess=float(1/(w@w)),minimum=float(w.min()),maximum=float(w.max()),
    )


def fit(data,parent,kind,penalty):
    baseline=data["logits"].argmax(1)
    if not np.array_equal(baseline==data["label"],data["quality"][:,0]):
        raise ValueError("different parent")
    _,_,mass=cells(data,baseline)
    matrix=parent["text.weight"].copy()
    bias=parent["text.bias"].copy()
    reports=[]
    for cue in (0,1):
        ids=data["request"]%2==cue
        x,center,sd=standardize(data["features"][ids],mass["S"][ids])
        initial=data["logits"][ids]
        a,report=optimize(x,initial,data["label"][ids],mass[kind][ids],penalty)
        slope=a[:-1]/sd[:,None]
        offset=a[-1]-center@slope
        rows=slice(4*cue,4*cue+4)
        matrix[rows]+=slope.T
        bias[rows]+=offset
        computed=data["features"][ids]@matrix[rows].T+bias[rows]
        delta=float(abs(computed-(initial+x@a)).max())
        if not delta<=1.e-10 or not np.isfinite(computed).all():
            raise ArithmeticError("writeback")
        reports.append(dict(**report,write_error=delta))
    model={**parent,"text.weight":matrix,"text.bias":bias}
    return model,reports


def answer(data,model):
    n=len(data["features"])
    y=data["features"]@model["text.weight"].T+model["text.bias"]
    l=y.reshape(n,2,4)[np.arange(n),data["request"]%2]
    if not np.isfinite(l).all():
        raise ArithmeticError("invalid score")
    return l.argmax(1)


def measure(data,parent,model):
    old=answer(data,parent)
    new=answer(data,model)
    ref,t,_=cells(data,old)
    stat,u,_=cells(data,new)
    components=decomposition(t,u)
    if abs(components["change"]-(stat["J"]-ref["J"]))>2.e-13:
        raise ArithmeticError("missing curvature")
    return dict(**stat,components=components,
                different=int((old!=new).sum()),changes=float(data["prob"]@(old!=new)/len(data["root"])))
