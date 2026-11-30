"""Exact finite-time scores for the four frozen solvable families on raw voltage endpoints."""
import argparse
import json
import math
from pathlib import Path
import numpy as np
from scipy.integrate import cumulative_simpson,quad
from scipy.interpolate import CubicHermiteSpline
from scipy.special import log_ndtr
from full_price_force import module

LO,HI=.25,2.25
LOG2PI=math.log(2*math.pi)
ARMS=('full','drop_E','drop_P','drop_both')


def log_normal_interval(a,b):
    # log(Phi(b)-Phi(a)), using the survival tail when a>=0.
    u=np.where(a>=0,log_ndtr(-a),log_ndtr(b))
    l=np.where(a>=0,log_ndtr(-b),log_ndtr(a))
    with np.errstate(divide='ignore'):
        return u+np.log(-np.expm1(np.minimum(0.,l-u)))


def bridge(z,w,L,h,images):
    lower=-2*z*w/h
    upper=-2*(L-z)*(L-w)/h
    ratio=np.where(lower>upper,-np.expm1(lower)-np.exp(upper),-np.expm1(upper)-np.exp(lower))
    for k in range(-images,images+1):
        if k!=0:ratio+=np.exp(np.minimum(0.,-2*k*L*(w-z+k*L)/h))
        if k not in (0,-1):
            ratio-=np.exp(np.minimum(0.,-2*(z+k*L)*(w+k*L)/h))
    return ratio


def survival(z,L,mu,h,images):
    sd=np.sqrt(h)
    out=np.zeros_like(z)
    for k in range(-images,images+1):
        for sign,shift in [(1.,-2*k*L),(-1.,-2*(z+k*L))]:
            center=z+shift+mu*h
            logp=mu*shift+log_normal_interval(-center/sd,(L-center)/sd)
            out+=sign*np.exp(logp)
    # Near a wall, subtracting images of survival is ill-conditioned. In the
    # present domain the opposite wall is >32 sigmas away in this fallback.
    near=((np.minimum(z,L-z)<1e-6*sd)&(L/sd>35)&(np.abs(mu)*sd<3))
    if np.any(near):
        low=z[near]<(L[near]/2)
        d=np.minimum(z[near],L[near]-z[near]); b=np.where(low,mu[near],-mu[near])
        a=(d+b*h)/sd
        t=(-d+b*h)/sd
        delta=-2*b*d+log_ndtr(t)-log_ndtr(a)
        exact=np.exp(log_ndtr(a))*(-np.expm1(np.minimum(0.,delta)))
        slope=2*np.exp(-.5*(b*sd)**2)/np.sqrt(2*np.pi*h)+2*b*np.exp(log_ndtr(b*sd))
        out[near]=np.where(d<1e-8*sd,slope*d,exact)
    return out


def direct_checks():
    worst=0.
    for L,h,mu in [(8.,.8,-.3),(3.5,1.,.45),(6.,2.,-.5)]:
        for z in [.001,.15,L*.4,L-.001]:
            def den(w):
                ratio=bridge(np.array([z]),np.array([w]),np.array([L]),h,5)[0]
                return np.exp(-.5*(w-z-mu*h)**2/h)/np.sqrt(2*np.pi*h)*ratio
            v=quad(den,0,L,epsabs=1e-13,epsrel=1e-12)[0]
            a=survival(np.array([z]),np.array([L]),np.array([mu]),h,5)[0]
            worst=max(worst,abs(a-v))
    assert worst<2e-11
    return worst


def contract_grid(pde,price,n):
    x=np.linspace(LO,HI,n+1)
    e,de,p,dp=pde.financial(price,np.r_[x,1.])
    F=np.c_[np.ones(len(x)),e[:-1]/e[-1],p[:-1]/p[-1]]
    dF=np.c_[np.zeros(len(x)),de[:-1]/e[-1],dp[:-1]/p[-1]]
    return x,F,dF


def prepare(grid,m):
    x,F,dF=grid
    weights=np.array(m['weights_constant_E_P'])
    base=F@weights; deriv=dF@weights
    assert (base>0).all()
    zd=base**-.5
    z=cumulative_simpson(zd,x=x,initial=0)
    return CubicHermiteSpline(x,z,zd),CubicHermiteSpline(x,base,deriv),z[-1]


def score(rows,h,m,curves,images):
    x,y,ii,si=rows.T
    i=ii/10.
    s=-1+(si+.5)/2
    scale=np.exp(m['params'][0]+m['params'][1]*i+m['params'][2]*s)
    root=np.sqrt(scale)
    u=m['drift']
    mu=u[0]+u[1]*i+u[2]*s+u[3]*i*s
    zfun,bfun,cap=curves
    z=zfun(x)/root; w=zfun(y)/root; L=cap/root
    vx=scale*bfun(x);vy=scale*bfun(y)
    slope=scale*bfun(x,1)
    b=mu*np.sqrt(vx)+.25*slope
    euler=.5*(LOG2PI+np.log(h*vx)+(y-x-b*h)**2/(h*vx))
    transformed=.5*(LOG2PI+np.log(h*vy)+(w-z-mu*h)**2/h)
    R=bridge(z,w,L,h,images)
    S=survival(z,L,mu,h,images)
    if np.min(R)<=0 or np.min(S)<=0 or max(S.max(),R.max())>1+1e-10:
        raise ValueError(('image mass outside support',R.min(),S.min(),R.max(),S.max()))
    exact=transformed-np.log(R)+np.log(S)
    return dict(euler=float(euler.mean()),chart_density=float(transformed.mean()),
                conditional_exact=float(exact.mean()),n=len(x),minimum_observed_survival=float(S.min()),
                min_width_in_sd=float(np.min(L)/np.sqrt(h)),max_inc_fraction_box=float(np.max(abs(y-x))/(HI-LO)))


def evaluate(data,g,fits,images):
    by={}
    for h in [1,2,5]:
        arms=fits[str(h)]['arms']
        curves={k:prepare(g,arms[k]) for k in ARMS}
        scored={}
        for donor,all_rows in data.items():
            raw=all_rows[str(h)]
            ok=(raw[:,0]>LO)&(raw[:,0]<HI)&(raw[:,1]>LO)&(raw[:,1]<HI)
            clipped=raw[ok]
            scored[donor]=dict(excluded=int((~ok).sum()),raw=len(raw),
              arms={k:score(clipped,h,arms[k],curves[k],images) for k in ARMS})
        by[str(h)]=scored
    return by


def summarize(rows):
    output={}
    for h,r in rows.items():
        idx=np.random.default_rng(813081).integers(0,len(r),(4000,len(r)))
        result={}
        for method in ['euler','chart_density','conditional_exact']:
            scores={k:float(np.mean([v['arms'][k][method] for v in r.values()])) for k in ARMS}
            diff={}
            for k in ARMS[1:]:
                v=np.array([g['arms']['full'][method]-g['arms'][k][method] for g in r.values()])
                diff[k]=dict(mean=float(v.mean()),ci95=np.quantile(v[idx].mean(1),[.025,.975]).tolist())
            result[method]=dict(scores=scores,full_minus=diff)
        output[h]=dict(methods=result,excluded=sum(d['excluded'] for d in r.values()),
                       accepted=sum(d['arms']['full']['n'] for d in r.values()))
    return output


def compare(a,b):
    return max(abs(v['arms'][k][m]-b[h][d]['arms'][k][m])
               for h,e in a.items() for d,v in e.items() for k in ARMS for m in
               ['euler','chart_density','conditional_exact'])


def main():
    ap=argparse.ArgumentParser()
    for a in ['pricing','pde-component','endpoints','frozen','output']:
        ap.add_argument('--'+a,type=Path,required=True)
    args=ap.parse_args()
    pde=module('endpoint_full_contract',args.pde_component);price=pde.reference(args.pricing)
    fits=json.loads(args.frozen.read_text())
    receipt=json.loads((args.endpoints/'endpoint_receipt.json').read_text())
    data={}
    for rec in receipt:
        d=str(rec['donor'])
        with np.load(args.endpoints/(d+'.npz')) as pack:data[d]={k:pack[k] for k in pack.files}
    numeric=direct_checks()
    g=contract_grid(pde,price,2048)
    final=evaluate(data,g,fits,3)
    fewer=evaluate(data,g,fits,2)
    coarse=evaluate(data,contract_grid(pde,price,512),fits,3)
    out=dict(table_512_vs_2048_max_nll=compare(final,coarse),images_2_vs_3_max_nll=compare(final,fewer),
             trig_free_mass_integral_error=numeric,summary=summarize(final),by_donor=final)
    args.output.write_text(json.dumps(out,separators=(',',':'),allow_nan=False)+'\n')
    for h,v in out['summary'].items():print(h,v['accepted'],v['excluded'],v['methods']['conditional_exact'])
    print('grid refinement',out['table_512_vs_2048_max_nll'],'images',out['images_2_vs_3_max_nll'],'integral',numeric)


if __name__=='__main__':main()
