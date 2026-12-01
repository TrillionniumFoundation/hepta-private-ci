"""Two coherent continuous killed processes with equal single-time marginals."""
from pathlib import Path
import gzip,hashlib,json,sys
import numpy as np
from scipy.optimize import minimize_scalar
from scipy.special import erf,erfinv,log_ndtr,ndtri_exp
ROOT=Path(__file__).resolve().parent.parent;HERE=ROOT/'coherent-path'
sys.path.insert(0,str(ROOT/'fractional-telemetry'))
from stopped_voltage import read,coordinates,survival
from rolling_scores import log_hit,log_kernel
from firing_clocks import map_states

def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def save(p,obj):p.write_text(json.dumps(obj,indent=2,allow_nan=False)+'\n')
def clock(ab,mb,t):
    sd=np.sqrt(t);lf=np.logaddexp(log_ndtr((-ab-mb*t)/sd),-2*mb*ab+log_ndtr((-ab+mb*t)/sd))
    sl=survival(ab,mb,t)
    near=lf>-.03
    z=-ndtri_exp(lf-np.log(2))
    if np.any(near):z[near]=np.sqrt(2)*erfinv(np.exp(sl[near]))
    tau=z**(-2)
    assert np.all(np.isfinite(tau)) and np.all(tau>0)
    # Independent analytic F and S in the better-conditioned tail.
    lfi=np.log(2)+log_ndtr(-1/np.sqrt(tau))
    lsi=np.log(erf(1/np.sqrt(2*tau)))
    err=np.max(abs(np.where(lf<-.7,lfi-lf,lsi-sl)))
    assert err<2e-7,err
    return tau

def raw(name):
    p=ROOT/'new-allen-panel/landmarks.json.gz' if name=='new24' else HERE/(name+'-paths.json.gz')
    q=json.load(gzip.open(p))
    good={d:v for d,v in q.items() if v.get('qc',{'eligible':True})['eligible'] and v['rows']}
    assert set(q)==set(good),'input contains structural failures; supply only eligible rows'
    w=read(p,sha(p));mid=np.array([x for d in sorted(q) for x in q[d]['mid']],float)
    assert mid.shape==(len(w.t),3)
    return w,mid,p

def components(w,mid,geo,params,zero):
    # log transition kernels for t0->5, 5->10, 10->15, 15->20.
    tr,jac=geo;b,e=params;x=tr(w.x);a=b[0]*x;ae=e[0]*x;mu=w.design@b[1:];me=w.design@e[1:]
    state=np.ones_like(a) if zero else a.copy();drift=np.zeros_like(mu) if zero else mu.copy()
    origin=state.copy();tau0=np.zeros_like(a);n=len(a)
    J=np.zeros((n,4));T=np.zeros_like(J);prob=np.full_like(J,np.nan);lags=[5.,10.,15.,20.]
    audit={'first_marginal':0.}
    for k,tend in enumerate(lags):
        prev=5.*k;ix=np.flatnonzero(w.t>prev);obs=~(w.hit[ix]&(w.t[ix]<=tend));ie=ix[~obs];isv=ix[obs]
        assert np.all(w.t[ix]>prev)
        # For a hit forecast integrate to the end of the interval without observing its outcome.
        full_tau=clock(a[ix],mu[ix],tend) if zero else np.full(len(ix),tend)
        full_dt=full_tau-tau0[ix]; assert np.min(full_dt)>0
        p=-np.expm1(survival(state[ix],drift[ix],full_dt))
        prob[ix,k]=np.clip(p,0,1)
        if len(ie):
            th=w.t[ie]
            now=clock(a[ie],mu[ie],th) if zero else th
            dt=now-tau0[ie];assert np.min(dt)>0
            log_speed=log_hit(a[ie],mu[ie],th)-log_hit(origin[ie],drift[ie],now) if zero else 0.
            ll=log_hit(state[ie],drift[ie],dt)+log_speed
            T[ie,k]=J[ie,k]=ll
        if len(isv):
            ty=full_tau[obs];dt=full_dt[obs]
            physical=mid[isv,k] if k<3 else w.y[isv]
            assert np.all(physical>0) and np.all(np.isfinite(physical))
            yn=e[0]*tr(physical)
            dest=map_states(origin[isv],drift[isv],ty,ae[isv],me[isv],tend,yn)
            lobs=(log_kernel(ae[isv],me[isv],tend,yn)-survival(ae[isv],me[isv],tend)+np.log(e[0]*jac(physical)))
            lint=log_kernel(origin[isv],drift[isv],ty,dest)-survival(origin[isv],drift[isv],ty)
            J[isv,k]=log_kernel(state[isv],drift[isv],dt,dest)+lobs-lint
            T[isv,k]=survival(state[isv],drift[isv],dt)
            if k==0:
                exact=survival(a[isv],mu[isv],tend)+lobs
                audit['first_marginal']=float(max(abs(J[isv,k]-exact)))
                assert audit['first_marginal']<3e-7,audit
            state[isv],tau0[isv]=dest,ty
    assert np.isfinite(J).all() and np.isfinite(T).all()
    return J,T,prob,audit

def fit(J,ids):
    paths=J.sum(-1);names,idx,n=np.unique(ids,return_inverse=True,return_counts=True);wg=1/(len(n)*n[idx])
    def obj(pi):
        if pi<=0:return -float(wg@paths[0])
        if pi>=1:return -float(wg@paths[1])
        return -float(wg@np.logaddexp(np.log1p(-pi)+paths[0],np.log(pi)+paths[1]))
    opt=minimize_scalar(obj,bounds=(0,1),method='bounded',options=dict(xatol=1e-12))
    s=min([0.,float(opt.x),1.],key=obj)
    return dict(pi=s,nll=obj(s),endpoint_nll=[obj(0),obj(1)],donors=names.tolist())
def filtered(J,T,P,w,pi):
    with np.errstate(divide='ignore'):l0=np.broadcast_to(np.log(np.array([1-pi,pi]))[:,None],(2,len(w.t))).copy()
    logpost=l0.copy();post=[np.exp(logpost[1]).copy()]
    path=np.zeros_like(J[0]);tm=np.zeros_like(T[0]);pr=np.zeros_like(P[0])
    for k in range(4):
        live=w.t>5*k
        pr[live,k]=(np.exp(logpost[:,live])*P[:,live,k]).sum(0)
        tm[live,k]=np.logaddexp.reduce(logpost[:,live]+T[:,live,k],axis=0)
        z=logpost[:,live]+J[:,live,k]
        path[live,k]=np.logaddexp.reduce(z,axis=0)
        logpost[:,live]=z-path[live,k]
        post.append(np.exp(logpost[1]).copy())
    end=np.logaddexp.reduce(l0+J.sum(-1),axis=0)
    error=float(np.max(abs(end-path.sum(-1))));assert error<1e-7
    tab={};ids=w.donor
    for d in np.unique(ids):
        idx=ids==d;eligible=idx&(w.t>15)
        tab[d]=dict(path=float(-path[idx].sum(1).mean()),time=float(-tm[idx].sum(1).mean()),joint15=float(-path[eligible,-1].mean()),time15=float(-tm[eligible,-1].mean()),expected=[float(pr[idx,k].sum()) for k in range(4)],observed=[int((idx&w.hit&(w.t>5*k)&(w.t<=5*(k+1))).sum()) for k in range(4)],total=int(idx.sum()),alive15=int(eligible.sum()))
    change={str(age):dict(mean=float(np.mean(post[k][w.t>age])),min=float(np.min(post[k][w.t>age])),max=float(np.max(post[k][w.t>age]))) for k,age in enumerate((0,5,10,15))}
    return dict(donors=tab,means={k:float(np.mean([u[k] for u in tab.values()])) for k in ('path','time','joint15','time15')},expected=np.sum([u['expected'] for u in tab.values()],axis=0).tolist(),observed=np.sum([u['observed'] for u in tab.values()],axis=0).tolist(),posterior_after_survival=change,max_filtering_log_identity_error=error)

def sources(w,mid):
    head=json.loads((ROOT/'fractional-telemetry/results.json').read_bytes())
    for g in ('flat','native_prices'):
        geo=coordinates(g);param=[np.array(head[g]['fits'][s]['parameters']) for s in ('0.0','1.0')]
        j,t,p,a=zip(*(components(w,mid,geo,param,zero) for zero in (False,True)))
        yield g,np.stack(j),np.stack(t),np.stack(p),list(a)

def run_fit():
    w,mid,p=raw('train');results={}
    for g,j,t,probs,audit in sources(w,mid):
        results[g]=fit(j,w.donor);print(g,results[g],flush=True)
    save(HERE/'frozen-fit.json',dict(cohorts=results,train_sha=sha(p),protocol_sha=sha(HERE/'PROTOCOL.md'),new_ids_sha=sha(HERE/'prospective-census.json'),priors_sha=sha(ROOT/'fractional-telemetry/results.json')))
def score(name):
    w,mid,p=raw(name);fr=json.loads((HERE/'frozen-fit.json').read_bytes());o={'geometries':{},'contrasts':{},'sha':sha(p),'fit_sha':sha(HERE/'frozen-fit.json')}
    ds=np.unique(w.donor);assert name=='train' or not set(ds)&set(fr['cohorts']['flat']['donors'])
    draw=np.random.default_rng(4112026).integers(len(ds),size=(20000,len(ds)))
    for g,J,T,P,audit in sources(w,mid):
        shares={'original':0.,'zero_clock':1.,'mixture':fr['cohorts'][g]['pi']}
        arms={arm:filtered(J,T,P,w,x) for arm,x in shares.items()}
        o['geometries'][g]={'arms':arms,'audit':audit}
    def comp(first,second):
        out={}
        for k in ('path','time','time15','joint15'):
            gap=np.array([first['donors'][d][k]-second['donors'][d][k] for d in ds])
            out[k]=dict(mean=float(gap.mean()),interval=np.quantile(gap[draw].mean(1),[.025,.975]).tolist(),negative=int((gap<0).sum()),positive=int((gap>0).sum()))
        return out
    for g in ('flat','native_prices'):
        arms=o['geometries'][g]['arms']
        for c in ('original','zero_clock'):o['contrasts'][g+'_mixture_minus_'+c]=comp(arms['mixture'],arms[c])
    o['contrasts']['native_minus_flat_mixture']=comp(o['geometries']['native_prices']['arms']['mixture'],o['geometries']['flat']['arms']['mixture'])
    save(HERE/(name+'-results.json'),o);print(name,len(ds),len(w.t),o['contrasts']['native_prices_mixture_minus_original'],flush=True)
if __name__=='__main__':
    if sys.argv[1]=='fit':run_fit()
    else:
        for n in sys.argv[1:]:score(n)
