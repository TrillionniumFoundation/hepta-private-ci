"""Quadrature control, split composition checks and explicit clock counterexamples."""
import sys,json
from pathlib import Path
import numpy as np
from scipy.integrate import quad
from scipy.optimize import brentq
sys.path.insert(0,str(Path(__file__).resolve().parent))
import clock as C
from clock import D,PLAN,need,stem


def evolve(x,b,a,m,t):
    t=np.asarray(t)
    p,q,info=C.advance(x,b,a,t)
    return p,q,C.coupled(m,b,a,info,t)


def quadrature():
    # Independently integrate with the original stem.advance inside the integrand.
    root=brentq(lambda x:float(C.coeff(np.float64(x))[0])-.75,-1,1)
    m=np.linspace(.1,.9,len(C.rates))
    b,a=.289,.87
    out=[]
    for x,t in [(-.6,0.),(.6,1.e-9),(.12,.25),(root,2.),(root-1.e-11,1.),
                (root+1.e-11,4.),(.49,14.),(-.37,2.)]:
        x=np.float64(x)
        p,q,r=evolve(x,b,a,m,t)
        z,u=stem.advance(x,b,a,t)
        observed=[]
        errors=[]
        for i,rate in enumerate(C.rates):
            # Integral in z=lambda*(t-s); truncating at 50 costs at most exp(-50).
            def integrand(v):
                return np.exp(-v)*stem.advance(x,b,a,max(0.,t-v/rate))[0]
            value,estimate=quad(integrand,0.,min(50.,rate*t),epsrel=1.e-13,epsabs=1.e-13)
            observed.append(m[i]*np.exp(-rate*t)+value)
            errors.append(estimate)
        err=float(np.max(abs(r-observed)))
        state=float(max(abs(z-p),abs(u-q)))
        need(err<2.e-11 and state<1.e-13,'continuous mode')
        out.append(dict(x=float(x),t=t,error=err,state_error=state,
                        quadrature_estimate=float(max(errors))))
    return out


def aggregate(seed):
    rng=np.random.default_rng(seed)
    n=512
    x=rng.uniform(-.6,.6,n)
    b,a=rng.random((2,n))
    m=rng.random((n,len(C.rates)))
    t=rng.uniform(0.,14.,n)
    cuts=np.column_stack([np.zeros(n),np.sort(rng.random((n,6)),1),np.ones(n)])
    first=evolve(x,b,a,m,t)
    fine=b,a,m
    discrete=m.copy()
    for delta in (np.diff(cuts,axis=1)*t[:,None]).T:
        fine=evolve(x,*fine,delta)
        g=-np.expm1(-np.outer(delta,C.rates))
        discrete=discrete*(1-g)+g*fine[0][:,None]
    g=-np.expm1(-np.outer(t,C.rates))
    coarse=m*(1-g)+g*first[0][:,None]
    error=[float(abs(p-q).max()) for p,q in zip(fine,first,strict=True)]
    need(max(error)<2.e-12,'semigroup')
    return dict(seed=seed,rows=n,parts=7,continuous_max=error,
                endpoint_change_max=float(np.max(abs((coarse-discrete)@C.weights))))


def counter():
    # Even when positions and total variation are identical, a literal
    # displacement/time covariate changes under re-timing.
    x=np.linspace(-.12,.12,8)
    path=np.stack([x,.1+x*x],axis=1)[None,:,:]
    z=D.pen(path)
    f=z.copy()
    _,ts,_=C.view(path,'warp')
    v=np.diff(path,axis=1,prepend=path[:,:1])/ts[None,:,None]
    f[:,:,2:4]=v
    f[:,:,6:8]=.7*(v/np.sqrt((v*v).sum(2,keepdims=True)+.01))
    delta=float(np.max(abs(D.field(z,'full')-D.field(f,'full'))))
    need(delta>1.e-4,'time derivative')
    # Same physical interval, different path lengths. Null chord can hide a loop.
    loops=np.array([[[0.,0.],[.5,0.],[0.,0.]]])
    chord=loops[:,::2]
    flat=np.broadcast_to([.25,-.25],(1,8,2))
    y=C.batch(flat,'original','flow',1.)
    y1=C.batch(flat,'mixed','flow',1.)
    need(np.array_equal(y,y1) and C.lengths(chord).sum()==0,'flat path')
    origin=[]
    for method in PLAN['methods']:
        try:
            C.batch(np.zeros_like(flat),'original',method,1.)
        except (ValueError,ArithmeticError,AssertionError):
            origin.append(method)
    need(len(origin)==len(PLAN['methods']),'degenerate')
    return dict(same_geometry_speed_feature_effect=delta,
        flat_shifted_anchor_nonzero=float(np.linalg.norm(y)),
        origin_undefined_normalization=origin,loop_length=float(C.lengths(loops).sum()),
        loop_endpoint_chord=float(C.lengths(chord).sum()))


def results(raw):
    doc=json.loads(raw)
    need(doc['meta']['protocol']==C.LOCK,'frozen')
    main=doc['observed']
    nchecks=0
    all_equal=0
    for w,panel in main.items():
        for method,item in panel.items():
            for h,r in item['heads'].items():
                for key,other in [('vs_nominal',panel['nominal']),
                                  ('vs_original',main['original'][method])]:
                    old=other['heads'][h]
                    rel=r[key]
                    diff=r['correct']-old['correct']
                    need(rel['gain']-rel['loss']==diff==sum(rel['by_class']),'balance')
                    need((rel['score_rows']==0)==(r['scores']==old['scores']),'scores')
                    nchecks+=1
                if method in ('arc','coarsened','coupled') and w in ('warp','pause','split','mixed'):
                    need(r['vs_original']['score_rows']==0 and item['q24_change']==0,'protected')
                    all_equal+=1
    return dict(paired_checks=nchecks,preserved_views=all_equal,source=C.sha(raw))


if __name__=='__main__':
    report=dict(controls=results(Path(sys.argv[1]).read_bytes()),quad=quadrature(),
                random=aggregate(PLAN['seed']),negative=counter())
    with Path(sys.argv[2]).open('x') as out:
        json.dump(report,out,sort_keys=True,indent=1)
        out.write('\n')
    print(json.dumps(report))
