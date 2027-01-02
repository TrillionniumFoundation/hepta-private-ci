"""Renewal event paths, common-clock statistics and an independent finite-grid simulation."""
import os
os.sched_setaffinity(0,{0})
from pathlib import Path
import sys,json,itertools
import numpy as np,mpmath as mp
from scipy.special import erfc
from threadpoolctl import threadpool_info
from ..clock import sha,base,eta,wall,hit,rate,pin
here=Path(__file__).resolve().parent
OFFSETS=(.1,.001,1.e-7)
N=65536
END=40
STEP=2.**-13
WAIT=-np.log(eta)

def validate():
    pin()
    path=here/'MANIFEST.json'
    cfg=json.loads(path.read_bytes())
    for p,h in cfg['files'].items():assert sha(base/p)==h,p
    assert os.sched_getaffinity(0)=={0} and all(t['num_threads']==1 for t in threadpool_info())
    return sha(path)

def oracle(a0,fixed):
    mp.mp.dps=75
    a=mp.mpf(str(a0))
    rho=mp.mpf('1.5')/(mp.exp(mp.mpf('.5'))+mp.mpf('.5')/mp.e)
    def H(a,s,start=False):
        u=1-a
        v=mp.acosh(mp.e*mp.cosh(u))
        return mp.cosh(mp.sqrt(s)*(mp.mpf('.9') if start else u))/mp.cosh(mp.sqrt(s)*v)
    def mean(a,s,start=False):return H(a,s,start)/(1-rho**s*H(a,s))
    def mixed(a,s,t):
        return mean(a,s+t,fixed)*(1+rho**s*mean(a,s)+rho**t*mean(a,t))
    def var(a,s):return mixed(a,s,s)-mean(a,s,fixed)**2
    def first(a):return -mp.diff(lambda s:mean(a,s,fixed),1)
    def higher(a,k,start):
        if k==0:return mp.mpf(1)
        z=H(a,k,start)/(1-rho**k*H(a,k))
        return z*sum(mp.binomial(k,i)*rho**i*higher(a,i,False) for i in range(k))
    def stat(center,variance,slope):
        return dict(mean=float(center),variance=float(variance),slope=float(slope),
             local_draws=int(mp.ceil(variance/(slope**2*mp.mpf('1e-4')))) if abs(slope)>mp.mpf('1e-50') else None)
    mu=mean(a,1,fixed)
    v=var(a,1)
    assert abs(higher(a,2,fixed)-mixed(a,1,1))<mp.mpf('1e-65')
    fourth=higher(a,4,fixed)-4*mu*higher(a,3,fixed)+6*mu**2*higher(a,2,fixed)-3*mu**4
    weighted=first(a)
    m2=mp.diff(lambda s,t:mixed(a,s,t),(1,1),(1,1))
    result={
        'Z':stat(mu,v,mp.diff(lambda b:mean(b,1,fixed),a) if fixed else mp.mpf(0)),
        'M':stat(weighted,m2-weighted**2,mp.diff(first,a)),
    }
    if not fixed:
        assert abs(mu-1/(mp.e-rho))<mp.mpf('1e-65')
        result['square']=stat(v,fourth-v**2,mp.diff(lambda b:var(b,1),a))
    for eps in OFFSETS:
        g=mp.mpf(str(eps))
        t=1+g
        sec=lambda b:(mean(b,1,fixed)-mean(b,t,fixed))/g
        vp=var(a,t)
        cov=mixed(a,1,t)-mu*mean(a,t,fixed)
        deriv=mp.diff(sec,a)
        result[f'same_{eps:g}']=stat(sec(a),(v+vp-2*cov)/g**2,deriv)
        result[f'pair_{eps:g}']=stat(sec(a),(v+vp)/g**2,deriv)
        result[f'raw_{eps:g}']=stat(mean(a,t,fixed),vp,mp.diff(lambda b:mean(b,t,fixed),a))
    return result

def law(a,x):
    u=1-x
    v=1-wall(a)
    grid=STEP*np.arange(1,int(END/STEP)+1)
    def images(T):
        ratio=.5/np.sqrt(T)
        return sum((-1.)**n*(erfc(((2*n+1)*v-u)*ratio)+erfc(((2*n+1)*v+u)*ratio)) for n in range(10))
    def eigen(T):
        return 1.-sum(4./np.pi*(-1.)**n/(2*n+1)*np.cos((2*n+1)*np.pi*u/(2*v))*
                    np.exp(-((2*n+1)*np.pi/(2*v))**2*T) for n in range(10))
    region=v**2*np.linspace(.2,.3,1001)
    error=float(abs(images(region)-eigen(region)).max())
    short=grid<=v*v/4.
    f=np.empty_like(grid)
    f[short]=images(grid[short])
    f[~short]=eigen(grid[~short])
    f=np.concatenate(([0.],f))
    assert error<1.e-12 and np.min(np.diff(f))>=-1.e-15 and f.min()>=0 and f.max()<=1
    f=np.maximum.accumulate(f)
    report=dict(overlap=error,cdf_end=float(f[-1]),transforms={})
    mass=np.diff(f)
    for s in (.25,1.,2.,4.):
        analytic=np.cosh(np.sqrt(s)*u)/np.cosh(np.sqrt(s)*v)
        lower=mass@np.exp(-s*grid)
        upper=lower*np.exp(s*STEP)+(1.-f[-1])*np.exp(-s*END)
        assert lower<analytic<upper
        report['transforms'][str(s)]=dict(lower=float(lower),exact=float(analytic),upper=float(upper))
    return f,report

def simulate(rng,start,restart,fixed):
    time=np.zeros(N)
    live=np.arange(N)
    series={name:np.zeros((3,N)) for name in ('Z','M',*[f'same_{d:g}' for d in OFFSETS],
                                                    *[f'raw_{d:g}' for d in OFFSETS])}
    draws=0
    for j in range(1,257):
        if not len(live):break
        idx=np.searchsorted(start if j==1 else restart,rng.random(len(live)),side='right')
        draws+=len(live)
        t=time[live]+(idx-.5)*STEP
        lo=t-j*.5*STEP
        hi=t+j*.5*STEP
        good=lo<END
        live=live[good]
        t,lo,hi=t[good],lo[good],hi[good]
        time[live]=t+WAIT
        v=np.stack([lo,t,hi])
        e=np.exp(-v)
        series['Z'][:,live]+=e[::-1]
        def bump(name,f,peak):
            crossed=(lo<=peak)&(peak<=hi)
            series[name][0,live]+=np.minimum(f[0],f[2])
            series[name][1,live]+=f[1]
            series[name][2,live]+=np.where(crossed,np.exp(-peak)/(1. if name=='M' else 1.+eps),np.maximum(f[0],f[2]))
        bump('M',e*v,1.)
        for eps in OFFSETS:
            series[f'raw_{eps:g}'][:,live]+=np.exp(-(1.+eps)*v[::-1])
            bump(f'same_{eps:g}',e*(-np.expm1(-eps*v))/eps,np.log1p(eps)/eps)
    assert not len(live)
    tail=np.exp(-END)*(END/(1.-eta)+WAIT*eta/(1.-eta)**2)
    for vals in series.values():vals[2]+=tail
    if not fixed:
        z=series['Z']-1./(np.e-eta)
        y=z*z
        series['square']=np.stack([np.where((z[0]<=0.)&(z[2]>=0.),0.,np.minimum(y[0],y[2])),
                                  y[1],np.maximum(y[0],y[2])])
    for d in OFFSETS:
        z=series['Z'][:,:N//2]
        w=series[f'raw_{d:g}'][:,N//2:]
        series[f'pair_{d:g}']=(z-w[::-1])/d
    return series,dict(draws=draws,tail=float(tail),max_cycles=j-1)

def run():
    result=dict(manifest=validate(),grid=STEP,horizon=END,n=N,cases={})
    seed=2026121015
    for a in (.2,.35,.5):
        first,c0=law(a,.1)
        repeat,c1=law(a,a)
        for fixed in (False,True):
            exact=oracle(a,fixed)
            rng=np.random.Generator(np.random.PCG64(seed))
            series,detail=simulate(rng,first if fixed else repeat,repeat,fixed)
            row=dict(seed=seed,cdf=c0 if fixed else c1,sample=detail,reference=exact,observed={})
            seed+=1
            for name,ref in exact.items():
                l,x,h=series[name]
                assert np.min(x-l)>-1.e-8 and np.min(h-x)>-1.e-8
                m=x.mean()
                var=x.var(ddof=1)
                se=np.sqrt(ref['variance']/len(x))
                y=(x-m)**2
                sevar=np.std(y,ddof=1)/np.sqrt(len(x))
                row['observed'][name]=dict(mean=float(m),variance=float(var),standard_error=float(se),
                    mean_z=float((m-ref['mean'])/se),variance_z=float((var-ref['variance'])/sevar),
                    bracket_mean_width=float((h-l).mean()),bracket_max_width=float((h-l).max()))
            result['cases'][f'{a}_{int(fixed)}']=row
            print(a,fixed,detail,flush=True)
    return result

if __name__=='__main__':
    with Path(sys.argv[1]).open('x') as f:json.dump(run(),f,indent=2,allow_nan=False)
