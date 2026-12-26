"""A nonhomogeneous self-consistent barrier, trained in absolute coordinates."""
import json
from pathlib import Path
import numpy as np
from scipy.interpolate import CubicHermiteSpline
from scipy.special import softmax

from hx_reference import HX
import flow
import experiment as exp


LOW, BASE, HIGH = HX(P=.7), HX(), HX(P=1.3)
D = .32
DRIVE = .45
LAMBDA = (HIGH.B-LOW.B)/(2*BASE.B)
assert 0<LAMBDA<1 and abs(.5*(HIGH.B+LOW.B)-BASE.B)<1e-14
MODES = ("contract","shape","tangent","leak")


def closure(x):
    z = np.tanh((x-D)/.4)
    dz = (1-z*z)/.4
    y = np.log1p(LAMBDA*z)
    yp = LAMBDA*dz/(1+LAMBDA*z)
    return y,yp,(z+1)/2,dz/2


def analytic(x,kind):
    y,yp,u,du = closure(x)
    if kind=="contract":
        a,da = LOW._equity(x)
        b,db = HIGH._equity(x)
        E = (1-u)*a+u*b
        dE = (1-u)*da+u*db+du*(b-a)
        B = (1-u)*LOW.B+u*HIGH.B
        dB = du*(HIGH.B-LOW.B)
        C,dC = E/(E+B),(B*dE-E*dB)/(E+B)**2
    else:
        C,dC = flow.exact(x)[0::2]
    _,P,_,dP = flow.exact(x)
    values = np.stack((4*y,C,P),-1)
    slopes = np.stack((4*yp,dC,dP),-1)/(1+yp[...,None])
    return values,slopes


def compile_tables():
    # Knot at x=0 prevents mixing the absorbing and interior derivatives.
    x = np.unique(np.r_[np.arange(-3072,3073)/1024.,D])
    grid = x+closure(x)[0]
    tables = {}
    for name in ("contract","shape"):
        value,slope = analytic(x,name)
        tables[name] = CubicHermiteSpline(grid,value,slope,extrapolate=False)
    return tables


TABLE = compile_tables()
V0 = TABLE["contract"](D)
S0 = TABLE["contract"](D,1)


def resolve(ell,kind,exact=False):
    if np.max(abs(ell))>3: raise ArithmeticError("domain")
    if kind=="tangent":
        return V0+(ell-D)[...,None]*S0,np.broadcast_to(S0,ell.shape+(3,))
    tag = "shape" if kind=="shape" else "contract"
    if exact:
        lo,hi = ell-np.log1p(LAMBDA),ell-np.log1p(-LAMBDA)
        for _ in range(56):
            m = (lo+hi)*.5
            right = (m+closure(m)[0]>ell)
            lo,hi = np.where(right,lo,m),np.where(right,m,hi)
        z,dz = analytic((lo+hi)/2,tag)
    else:
        z,dz = TABLE[tag](ell),TABLE[tag](ell,1)
    if kind=="leak":
        z[...,1:] = V0[1:]
        dz[...,1:] = 0.
    return z,dz


def run(mode,p,X,labels=None,exact=False):
    n,T,d = X.shape
    ell = np.full((n,p["w"].shape[0]),D)
    a = np.zeros_like(ell)
    Z = X@p["win"]+p["b"]
    tape,seq = [],[]
    val,sl = resolve(ell,mode,exact)
    previous = np.full_like(a,D)
    down,defect = 0,0.
    for j in range(T):
        m,C,P = np.moveaxis(val,-1,0)
        v = np.tanh(Z[:,j]+m@p["w"])
        r = .65*(P-V0[2])
        ell = ell+.38*(-(ell-D)-.8*(C-V0[1])-r+a+DRIVE*v)
        a = .848*a+.152*r
        val,nsl = resolve(ell,mode,exact)
        seq.append(val[...,0])
        if labels is not None:
            tape.append((m,v,sl,nsl[...,0]))
        else:
            x = ell-val[...,0]/4
            down += int(((previous>0)&(x<=0)).sum())
            if mode!="tangent":
                defect = max(defect,float(abs(x+closure(x)[0]-ell).max()))
            previous = x
        sl = nsl
    wire = np.stack(seq,axis=1)
    feat = np.column_stack((wire.mean(1),wire[:,-1]))
    logits = feat@p["out"]+p["bias"]
    if not np.isfinite(logits).all(): raise ArithmeticError(mode)
    if labels is None:
        return logits,down/wire.size,defect
    g = softmax(logits,axis=1)
    g[np.arange(n),labels] -= 1
    g /= n
    grad = dict(out=feat.T@g,bias=g.sum(0),w=np.zeros_like(p["w"]))
    mean,last = np.split(g@p["out"].T,2,axis=1)
    de,da = 0.,0.
    du = np.empty_like(wire)
    for j in reversed(range(T)):
        m,v,sl,dmsg = tape[j]
        dm,dc,dp = np.moveaxis(sl,-1,0)
        de = de+dmsg*(mean/T+(last if j==T-1 else 0.))
        u = (.38*DRIVE)*de*(1-v*v)
        du[:,j] = u
        grad["w"] += m.T@u
        de,da = ((.62-.304*dc-.247*dp)*de+.152*.65*dp*da+(u@p["w"].T)*dm,
                 .38*de+.848*da)
    grad.update(win=X.reshape(n*T,d).T@du.reshape(n*T,-1),b=du.sum((0,1)))
    return grad


def verify():
    rng = np.random.default_rng(2001)
    x = rng.normal(size=(5,7,4))
    y = np.array([3,2,8,2,6])
    grid = np.linspace(-2.,2.,4099)
    report = {}
    for tag in MODES:
        p = flow.init("hx",4,4,10,rng)
        grads = run(tag,p,x,y)
        err = []
        for k,a in p.items():
            for i in np.ndindex(a.shape):
                old = a[i]
                scores = []
                for d in (+1e-6,-1e-6):
                    a[i] = old+d
                    scores.append(exp.ce(run(tag,p,x)[0],y))
                a[i] = old
                err.append(abs((scores[0]-scores[1])/2e-6-grads[k][i]))
        ref = resolve(grid,tag,True)
        tab = resolve(grid,tag)
        gap = [float(abs(a-b).max()) for a,b in zip(ref,tab)]
        if max(err)>1e-7 or max(gap)>2e-7: raise ValueError([tag,max(err),gap])
        report[tag] = dict(weights=len(err),max_gradient_error=max(err),table_errors=gap)
    return report


def fit(task,data,mode,seed):
    (x,y,_),(v,l,_),(t,a,g) = data
    p = flow.init("hx",x.shape[-1],16,10,np.random.default_rng(seed))
    rng = np.random.default_rng(seed+1000)
    m,s = [{k:np.zeros_like(v) for k,v in p.items()} for _ in range(2)]
    step,best,chosen = 0,np.inf,30
    keep = None
    for epoch in range(1,31):
        order = rng.permutation(len(x))
        for i in range(0,len(x),48):
            b = order[i:i+48]
            grad = run(mode,p,x[b],y[b])
            step += 1
            exp.adam(p,grad,m,s,step)
        if task=="digits":
            ce = exp.ce(run(mode,p,v)[0],l)
            if ce<best:
                best,chosen = ce,epoch
                keep = {k:q.copy() for k,q in p.items()}
    if keep is not None: p = keep
    out,down,defect = run(mode,p,t)
    test = exp.metrics(out,a,g)
    ref = run(mode,p,t,exact=True)[0]
    return dict(task=task,mode=mode,seed=seed,epoch=chosen,test=test,down=down,
                closure_defect=defect if mode!="tangent" else None,
                max_logit_error=float(abs(ref-out).max()),
                changed=int((ref.argmax(1)!=out.argmax(1)).sum()))


if __name__=="__main__":
    import argparse
    parser = argparse.ArgumentParser()
    parser.add_argument("--strong",action="store_true")
    strong = parser.parse_args().strong
    if strong:
        DRIVE = .90
    out = dict(drive=DRIVE,lambda_value=LAMBDA,contact=float(closure(0.)[0]),checks=verify(),runs=[])
    print(out,flush=True)
    for task in ("audio","digits"):
        data = exp.load_data(task)
        for seed in (13,41,97,211,373):
            for mode in MODES:
                r = fit(task,data,mode,seed)
                out["runs"].append(r)
                print(task,seed,mode,r["test"]["acc"],r["down"],r["max_logit_error"],flush=True)
    Path("contact_strong.json" if strong else "contact_train.json").write_text(json.dumps(out,indent=2,allow_nan=False)+"\n")
