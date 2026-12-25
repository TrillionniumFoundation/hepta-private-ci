"""Independent density integrals, high precision moments, histories, EM and FD."""
import argparse
import hashlib
import itertools
import json
from pathlib import Path
import platform
import sys
from time import perf_counter
import mpmath as mp
import numpy as np
import scipy
from scipy.special import ndtr
from first_passage import kernel, Observation, FirstPassageWrite, Z_MIN, Z_MAX, U_MAX

mp.mp.dps=80
P=lambda a:mp.erfc(-a/mp.sqrt(2))/2
PHI=lambda a:mp.exp(-a*a/2)/mp.sqrt(2*mp.pi)


def reference(x,nu,sigma,window):
    x,nu,sigma,window=map(mp.mpf,(x,nu,sigma,window))
    z=x/(sigma*mp.sqrt(window));u=nu*mp.sqrt(window)/sigma
    a=P(-z-u);b=mp.exp(-2*nu*x/sigma**2)*P(u-z)
    f=a+b
    survival=P(z+u)-b
    integral=(x*(b-a)/nu if nu else
        2*x*mp.sqrt(window)/sigma*PHI(z)-2*x*x/sigma**2*P(-z))
    displacement=nu*window*survival+2*x*b
    return dict(hit=f,survival=survival,hit_time=integral,
                hit_mean_time=integral/f,survivor_displacement=displacement,
                survivor_mean_displacement=displacement/survival)


def relative(a,b):
    return float(abs(mp.mpf(float(a))-b)/abs(b))


def density_integrals(x,nu):
    x,nu=mp.mpf(x),mp.mpf(nu)
    def first(t):
        if not t:return mp.mpf(0)
        return x/mp.sqrt(2*mp.pi*t**3)*mp.exp(-(x+nu*t)**2/(2*t))
    cuts=sorted(set([mp.mpf(0),min(x*x/16,mp.mpf(".02")),
        min(x*x,mp.mpf(".2")),mp.mpf(".5"),mp.mpf(1)]))
    hit=mp.quad(first,cuts)
    hit_time=mp.quad(lambda t:t*first(t),cuts)
    def killed(y):
        return PHI(y-x-nu)*(-mp.expm1(-2*x*y))
    survival=mp.quad(killed,[0,1,4,12,mp.inf])
    displacement=mp.quad(lambda y:(y-x)*killed(y),[0,1,4,12,mp.inf])
    return dict(hit=hit,hit_time=hit_time,survival=survival,
                survivor_displacement=displacement)


def fixture(seed=2026122531,n=24,steps=4,dim=3):
    rng=np.random.default_rng(seed)
    features=rng.normal(scale=.45,size=(n,steps,dim))
    distance=rng.uniform(.2,1.2,size=(n,steps))
    sigma=rng.uniform(.5,1.1,size=(n,steps))
    window=rng.uniform(.4,1.4,size=(n,steps))
    symbols=(2*rng.integers(0,2,size=(n,steps+1))-1).astype(float)
    truth=np.array([.4,-.25,.15])[:dim]
    probability=kernel(distance,features@truth,sigma,window)["hit"]
    last=symbols[:,0].copy()
    for j in range(steps):
        last=np.where(rng.random(n)<probability[:,j],symbols[:,j+1],last)
    return Observation(features,distance,sigma,window,symbols,last)


def enumerate_histories(model,w):
    v=model.terms(w)
    p,q=v["kernel"]["hit"],v["kernel"]["survival"]
    maximum=0.;histories=0
    for row in range(min(3,model.n)):
        evidence=0.;es=np.zeros(model.steps);ed=es.copy();hit=es.copy()
        for bits in itertools.product((0,1),repeat=model.steps):
            probability=1.;last=model.symbols[row,0]
            for j,bit in enumerate(bits):
                probability*=p[row,j] if bit else q[row,j]
                if bit:last=model.symbols[row,j+1]
            if last!=model.y[row]:continue
            histories+=1
            evidence+=probability
            for j,bit in enumerate(bits):
                es[j]+=probability*(v["kernel"]["hit_mean_time"][row,j]
                                   if bit else model.window[row,j])
                ed[j]+=probability*(-model.distance[row,j] if bit else
                                    v["kernel"]["survivor_mean_displacement"][row,j])
                hit[j]+=probability*bit
        maximum=max(maximum,abs(evidence-v["evidence"][row]),
            np.max(abs(es/evidence-v["expected_time"][row])),
            np.max(abs(ed/evidence-v["expected_displacement"][row])),
            np.max(abs(hit/evidence-v["hit_posterior"][row])))
    return float(maximum),histories


def five_point(model,w):
    h=5e-5;gradient=[]
    for j in range(model.dim):
        e=np.zeros(model.dim);e[j]=h
        gradient.append((-model.objective(w+2*e)+8*model.objective(w+e)
                         -8*model.objective(w-e)+model.objective(w-2*e))/(12*h))
    return np.array(gradient)


def overflow_regressions():
    # Two finite-input cases; the ridge case checks both public objective APIs.
    records=[]
    symbols=np.array([[-1.,1.],[-1.,1.]])
    gradient_model=FirstPassageWrite(Observation(np.full((2,1,1),1e308),
        np.ones((2,1)),np.ones((2,1)),np.ones((2,1)),symbols,np.ones(2)),lam=.2)
    assert np.isfinite(gradient_model.objective(np.zeros(1)))
    ridge_model=FirstPassageWrite(Observation(np.zeros((1,1,1)),
        np.ones((1,1)),np.ones((1,1)),np.ones((1,1)),symbols[:1],np.ones(1)),lam=.2)
    cases=[("gradient_overflow",gradient_model,np.zeros(1),
            (("objective_gradient","objective gradient is non-finite"),)),
           ("ridge_objective_overflow",ridge_model,np.array([1e308]),
            (("objective","objective is non-finite"),
             ("objective_gradient","objective is non-finite")))]
    for case,model,w,apis in cases:
        for api,message in apis:
            try:getattr(model,api)(w)
            except ArithmeticError as exc:
                assert str(exc)==message,(case,api,str(exc))
                records.append(dict(case=case,api=api,error_type=type(exc).__name__,message=str(exc)))
            else:raise AssertionError((case,api,"non-finite output accepted"))
    assert len(cases)==2 and len(records)==3
    return dict(cases=len(cases),api_rejections=len(records),checks=records)


def run():
    started=perf_counter()
    maxima={name:0. for name in ("hit_relative","survival_relative","hit_mean_relative",
                               "survivor_mean_scaled","hit_score_scaled","survival_score_scaled")}
    count=0
    zs=[1e-8,1e-4,.01,.0499,.05,.0501,.2,.5,2.,6.,12.]
    us=[-8.,-2.,-.0501,-.05,-1e-10,0.,1e-10,.05,.0501,2.,8.]
    for z,u in itertools.product(zs,us):
        v=kernel(z,u,1.,1.)
        r=reference(z,u,1.,1.)
        maxima["hit_relative"]=max(maxima["hit_relative"],relative(v["hit"],r["hit"]))
        maxima["survival_relative"]=max(maxima["survival_relative"],relative(v["survival"],r["survival"]))
        maxima["hit_mean_relative"]=max(maxima["hit_mean_relative"],relative(v["hit_mean_time"],r["hit_mean_time"]))
        maxima["survivor_mean_scaled"]=max(maxima["survivor_mean_scaled"],
            float(abs(mp.mpf(float(v["survivor_mean_displacement"]))-r["survivor_mean_displacement"])
                  /max(1,abs(r["survivor_mean_displacement"]))))
        hs=-z-u*float(v["hit_mean_time"])
        ss=float(v["survivor_mean_displacement"])-u
        hr=(-mp.mpf(z)-mp.mpf(u)*r["hit_mean_time"])
        sr=r["survivor_mean_displacement"]-mp.mpf(u)
        maxima["hit_score_scaled"]=max(maxima["hit_score_scaled"],float(abs(hs-hr)/max(1,abs(hr))))
        maxima["survival_score_scaled"]=max(maxima["survival_score_scaled"],float(abs(ss-sr)/max(1,abs(sr))))
        count+=1
    assert max(maxima.values())<3e-11,maxima

    integral_errors=[]
    for x,nu in [("1e-4","-8"),("1e-4","0"),("1e-4","8"),(".05","-2"),
                 (".05","2"),(".5","-1e-20"),(".5","0"),(".5","1e-20"),
                 ("2","-2"),("2","2"),("8","-8"),("8","8")]:
        r=reference(x,nu,1,1);quad=density_integrals(x,nu)
        row=dict(x=x,drift=nu)
        for name in ("hit","survival","hit_time"):
            row[name+"_relative"]=float(abs(quad[name]-r[name])/abs(r[name]))
        row["survivor_displacement_scaled"]=float(abs(quad["survivor_displacement"]-
            r["survivor_displacement"])/max(r["survival"],abs(r["survivor_displacement"])))
        integral_errors.append(row)
    max_integral=max(abs(v) for r in integral_errors for k,v in r.items() if k not in ("x","drift"))
    assert max_integral<1e-22,max_integral

    # Vary dimensional scales independently of the z,u grid.
    dimensional=0.
    for sigma,window in ((.03,.2),(.7,1.3),(12.,30.)):
        for z,u in ((.2,-2.),(.5,0.),(2.,2.)):
            x=z*sigma*np.sqrt(window);nu=u*sigma/np.sqrt(window)
            v=kernel(x,nu,sigma,window);r=reference(x,nu,sigma,window)
            for name in ("hit","survival","hit_mean_time"):
                dimensional=max(dimensional,relative(v[name],r[name]))
    assert dimensional<3e-11

    model=FirstPassageWrite(fixture(),lam=.2)
    enumeration_error,histories=enumerate_histories(model,np.array([.2,-.1,.15]))
    assert enumeration_error<2e-12
    w=np.zeros(model.dim);trace=[];fd_errors=[]
    for iteration in range(20):
        value,gradient=model.objective_gradient(w)
        trace.append(value)
        if iteration in (0,5,19):
            fd=five_point(model,w)
            fd_errors.append(float(np.max(np.abs(gradient-fd)/(1+np.abs(gradient)))))
        candidate=model.em_step(w)
        next_value=model.objective(candidate)
        assert next_value<=value+1e-11,(iteration,value,next_value)
        w=candidate
    trace.append(model.objective(w))
    assert max(fd_errors)<2e-8,fd_errors

    rejected=0
    for args in [(0,0,1,1),(-1,0,1,1),(1,0,0,1),(1,0,1,0),
                 (1,float("nan"),1,1),(1,float("inf"),1,1),
                 (1e-9,0,1,1),(13,0,1,1),(1,9,1,1)]:
        try:kernel(*args)
        except (ValueError,ArithmeticError):rejected+=1
        else:raise AssertionError("out-of-domain input accepted")
    overflow_guards=overflow_regressions()
    true_hit=float(kernel(1.,0.,1.,1.)["hit"])
    terminal=float(ndtr(-1))
    moving=float(kernel(1.,-.5,1.,1.)["hit"])
    assert abs(true_hit-2*terminal)<2e-15 and moving-true_hit>.1
    sources={name:hashlib.sha256(Path(__file__).with_name(name).read_bytes()).hexdigest()
             for name in ("first_passage.py","check.py")}
    return dict(schema="hepta.hcsn.fixed-first-passage-credit.checks.v1",status="passed",
      model_identity="fixed-boundary independent Brownian episodes with persistent last symbol",
      synthetic_only=True,full_network_training=False,performance_claim=False,
      source_sha256=sources,environment=dict(python=sys.version,numpy=np.__version__,
       scipy=scipy.__version__,mpmath=mp.__version__,platform=platform.platform()),
      scalar_cases=count,scalar_max_errors=maxima,dimensional_max_relative=dimensional,
      density_quadrature_cases=integral_errors,max_density_integral_error=max_integral,
      enumeration_valid_histories=histories,enumeration_max_error=enumeration_error,
      em=dict(n=model.n,steps=model.steps,dim=model.dim,iterations=20,
       objective_trace=trace,max_objective_increase=float(max(np.diff(trace))),
       fd_relative_errors=fd_errors,final_weights=w.tolist()),
      rejected=rejected,overflow_guards=overflow_guards,zero_drift_hit=true_hit,terminal_gaussian_tail=terminal,
      linear_boundary_speed_half_hit=moving,seconds=perf_counter()-started)


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("--out",type=Path,required=True)
    args=parser.parse_args()
    if args.out.exists():raise FileExistsError("retain previous checks")
    result=run()
    args.out.write_text(json.dumps(result,indent=2,sort_keys=True)+"\n")
    print(json.dumps(result,sort_keys=True))


if __name__=="__main__":
    main()
