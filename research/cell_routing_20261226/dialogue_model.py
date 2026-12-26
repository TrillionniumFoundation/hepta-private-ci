"""Small readouts, analytic hidden features and BP on the same bounded inputs."""
import numpy as np
from scipy.optimize import minimize
from scipy.special import expit

from compact import RIDGE
from construct import WIDTH,extend
from optimizers import adam_steps,loss_grad
from prefix import require


def fit(x,y):
    x = x.astype(float,copy=False)
    return np.linalg.solve(x.T@x+RIDGE*np.eye(x.shape[1]),x.T@y)


def structure(x):
    return x[:,[*range(16),64]]


def arms(method,x,y,w):
    if method=="construct":
        yield from extend(x,y,WIDTH)
    elif method=="bp":
        p = [w.copy(),np.random.default_rng(528).normal(0,1/8,(65,64)),np.zeros((64,1))]
        yield from adam_steps(p,lambda a:loss_grad(x,y,a)[1])
    else:
        raise ValueError("method")


def wide_fit(x,y):
    mat = x.astype(np.float64)
    def objective(w):
        s = mat@w
        value = np.logaddexp(0,s).sum()-s@y+RIDGE/2*(w@w)
        grad = mat.T@(expit(s)-y)+RIDGE*w
        return value,grad
    result = minimize(objective,np.zeros(x.shape[1]),method="L-BFGS-B",jac=True,
                      options={"maxiter":60})
    require(result.success or result.nit==60, "lexical optimization")
    return [result.x],dict(steps=int(result.nit),evaluations=int(result.nfev),converged=bool(result.success),
                           objective=float(result.fun),max_gradient=float(np.abs(result.jac).max()))


def route(train):
    x = train.x.astype(float)
    y = train.y.astype(float)
    source = train.source
    k = int(source.max())+1
    keep = train.held==0
    choose = ~keep
    require(np.array_equal(np.unique(source[keep]),np.arange(k)) and k==26,"training groups")
    pooled = fit(x[keep],y[keep])
    router = fit(x[keep],np.eye(k)[source[keep]])
    experts = []
    for i in range(k):
        rows = keep & (source==i)
        experts.append(fit(x[rows],y[rows]))
    experts = np.stack(experts,axis=1)
    logit = x[choose]@router
    pred = logit.argmax(axis=1)
    anchor = x[choose]@pooled
    specialist = x[choose]@experts
    truth = y[choose]
    mix = np.zeros((k+1,k))
    links = []
    for i in range(k):
        active = pred==i
        selected = []
        err = anchor[active]-truth[active]
        initial = loss = err@err
        for step in (1,2):
            total = anchor[active]+specialist[active][:,selected].sum(axis=1)
            diff = (total[:,None]+specialist[active])/(step+1)-truth[active,None]
            objective = (diff**2).sum(axis=0)
            objective[selected] = np.inf
            j = int(np.argmin(objective))
            if objective[j]>=loss:
                break
            selected.append(j)
            loss = objective[j]
        mix[[k,*selected],i] = 1/(1+len(selected))
        links.append(dict(bucket=i,held=int(active.sum()),selected=selected,
                          prior_error=float(initial),after_error=float(loss)))
    require(np.allclose(mix.sum(axis=0),1) and np.all(mix>=0),"mix")
    combined = np.column_stack((experts,pooled))@mix
    info = dict(rows=int(keep.sum()),held=int(choose.sum()),sources=k,
                used_buckets=len(set(pred)),edges=sum(len(r["selected"]) for r in links),
                invited=len({j for r in links for j in r["selected"]}),links=links)
    return {"route_pooled":[pooled],"average":[experts.mean(axis=1)],
            "gate":[router,experts],"links":[router,combined],
            "oracle":[pooled,experts]},info


def predict(method,p,panel):
    x = panel.x
    if method=="wide":
        return expit(panel.wide@p[0])
    if method=="structure":
        x = structure(x)
    if method in ("bp","construct"):
        w,u,v = p
        return (x@w+np.maximum(0,x@u)@v).ravel()
    if method in ("gate","links"):
        j = (x@p[0]).argmax(axis=1)
        return np.sum(x*p[1].T[j],axis=1)
    if method=="oracle":
        return np.where(panel.source<0,x@p[0],np.sum(x*p[1].T[panel.source],axis=1))
    return (x@p[0]).ravel()


def select(y,scores):
    require(scores.shape==y.shape and np.isfinite(scores).all(),"scores")
    pos = np.sort(scores[y==1])
    neg = np.sort(scores[y==0])
    require(len(pos) and len(neg),"coverage")
    thresholds = np.arange(5,96)
    tp = len(pos)-np.searchsorted(pos,thresholds/100)
    tn = np.searchsorted(neg,thresholds/100)
    numer = tp*len(neg)+tn*len(pos)
    j = max(range(len(numer)),key=lambda i:(numer[i],-abs(int(thresholds[i])-50),-i))
    return dict(numerator=int(numer[j]),denominator=int(2*len(pos)*len(neg)),
                threshold=int(thresholds[j]),true_call=int(tp[j]),true_skip=int(tn[j]))
