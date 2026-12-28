"""Exact proof, numerical gradient checks, direct writing and independent release replay."""
from itertools import product
import json
from pathlib import Path
import sys

import numpy as np

from implicit.cell import channels, EPS, R0, reverse, step, prescribe, vjp
from implicit.certify import certificate
from implicit.release import report
from implicit.write import roll, inverse, write

D = Path(__file__).parent


def absolute(a):
    return float(np.max(np.abs(a)))


def one_step(rng):
    # Corners, interiors, midpoints exactly on reachable knots and both sides of contact.
    box = ((-4.55,4.55),(-1.e-12,3.44),(-1.1,1.1),(.15,.75),(0.,2.))
    pts = np.array(list(product(*box)))
    x = np.vstack((pts,rng.uniform(*np.array(box).T,size=(8192,5))))
    s,h,u,d,p = x.T
    y,z = step(s,h,u,d,p)
    assert absolute(y)<=4.55 and z.min()>=-1.e-12 and z.max()<=3.44
    s0,h0 = reverse(y,z,u,d,p)
    v,w = prescribe(s,h,y,d,p)
    c,r,_,_ = channels(.5*(s+y))
    loss = p*r-.5*(h+z)
    errors = {
        "implicit_residual": max(absolute(y-s-d*(u-c-loss)),absolute(z-h-EPS*loss)),
        "state_inverse": max(absolute(s-s0),absolute(h-h0)),
        "drive_inverse": max(absolute(u-v),absolute(z-w))}
    t = np.arange(-100,101)/256-.05
    sv = t
    hv = channels(t)[1]
    uv = prescribe(sv,hv,t,.45,1.)[0]
    assert absolute(uv)<1.1
    errors["knots"] = absolute(step(sv,hv,uv,.45,1.)[0]-t)
    assert max(errors.values())<2.e-13
    return errors


def directional(rng):
    n,t = 16,48
    args = [rng.normal(0,.7,(t,n)),rng.normal(0,.5,(t,n)),
            rng.normal(0,.6,n),rng.normal(-.2,.6,n)]
    upstream = rng.normal(size=(t,n))/np.sqrt(n*t)

    def run(a, b, c, d, backward=False):
        gate = 1+np.tanh(b)
        l = 1/(1+np.exp(-c))
        m = 1/(1+np.exp(-d))
        out = roll(a,gate,.15+.60*l,2*m,upstream if backward else None)
        if not backward:
            return np.sum(upstream*out)
        _,(da,dg,dd,dp) = out
        return da,dg*gate*(2-gate),dd*.6*l*(1-l),dp*2*m*(1-m)

    grad = run(*args,backward=True)
    errors = {}
    for i,name in enumerate(["pre","gate_logit","step_logit","gain_logit","mixed"]):
        v = [rng.normal(size=a.shape) if i==j or i==4 else 0*a for j,a in enumerate(args)]
        adj = sum(np.sum(a*b) for a,b in zip(grad,v))
        inc = 1.e-6
        vals = [run(*[x+inc*k*d for x,d in zip(args,v)]) for k in (-2,-1,1,2)]
        fd = np.dot(vals,[1,-8,8,-1])/(12*inc)
        errors[name] = float(abs(adj-fd)/(1+abs(adj)))
    assert max(errors.values()) < 2.e-6

    # Independent 2x2 dense solve for the state and parameter gradients.
    check = []
    for _ in range(128):
        s,h,u,d,p = rng.uniform([-1.,0.,-.5,.15,0.],[1.,1.,.5,.75,2.])
        z,w = step(s,h,u,d,p)
        a,b = rng.normal(size=2)
        c,r,dc,dr = channels(.5*(s+z))
        A = np.eye(2)-.5*np.array([[-d*(dc+p*dr),d],[EPS*p*dr,-EPS]])
        qs,qh = np.linalg.solve(A.T,[a,b])
        truth = (2*qs-a,2*qh-b,d*qs,qs*(z-s)/d,r*(EPS*qh-d*qs))
        check.append(absolute(np.subtract(vjp(s,h,u,d,p,z,w,a,b),truth)))
    errors["dense"] = max(check)
    assert errors["dense"] < 1.e-12
    return errors


def direct(rng):
    p = np.array([0.,.6,.9,1.,1.05,1.2])
    d = np.linspace(.2,.6,6)
    weights = rng.normal(0,.1,(11,6))

    def data(batch):
        features = rng.normal(size=(32,batch,5))
        lag = np.zeros_like(features)
        lag[1:] = features[:-1]
        x = np.concatenate([features,lag,np.ones_like(lag[...,:1])],axis=-1)
        gate = 1+np.tanh(rng.normal(0,.35,(32,batch,6)))
        pre = x@weights
        return x,gate,roll(pre,gate,d,p)

    x,g,y = data(12)
    xt,gt,yt = data(7)
    w,rank,res = write(x,y,g,d,p)
    exact = dict(pre_residual=res, weight_error=absolute(w-weights),
                 train_quote_error=absolute(roll(x@w,g,d,p)-y),
                 test_quote_error=absolute(roll(xt@w,gt,d,p)-yt))
    assert rank == len(w) and max(exact.values()) < 2.e-9
    # Negative controls: locally unattainable; and attainable but outside the feature span.
    try:
        inverse(np.full_like(y,np.expm1(1.)),g,d,p)
    except ValueError:
        pass
    else:
        raise AssertionError("Unreachable first transition was accepted")
    unconstrained = rng.normal(0,.08,y.shape)
    other = roll(unconstrained,g,d,p)
    decoded = inverse(other,g,d,p)
    mismatch = absolute(decoded-unconstrained)
    assert mismatch < 1.e-10
    w2,_,res2 = write(x,other,g,d,p)
    realized = roll(x@w2,g,d,p)
    err = absolute(realized-other)
    assert res2 > .05 and err > .01
    return dict(rank=int(rank),rows=384,exact=exact,unreachable_rejected=True,
                outside_span=dict(free_error=mismatch,pre_residual=res2,quote_error=err))


def generate():
    rng = np.random.default_rng(481501)
    return dict(certificate=certificate(),one_step=one_step(rng),
                gradients=directional(rng),direct=direct(rng))


def compare(a,b):
    if isinstance(a,dict):
        assert a.keys()==b.keys()
        for key in a:
            compare(a[key],b[key])
    elif isinstance(a,float):
        np.testing.assert_allclose(a,b,rtol=1.e-8,atol=1.e-8)
    else:
        assert a==b


if __name__=="__main__":
    result = generate()
    print(json.dumps({k:v for k,v in result.items() if k!="certificate"},indent=2),flush=True)
    csv = report()
    if "--write" in sys.argv:
        (D/"results.json").write_text(json.dumps(result,indent=2)+"\n")
        (D/"release.csv").write_text(csv)
    else:
        prev = json.loads((D/"results.json").read_text())
        assert result["certificate"] == prev["certificate"]
        compare(result,prev)
        assert (D/"release.csv").read_text()==csv
    print("Checked 4096 exact cells, state and drive inversion, VJP, direct writes and release.")
