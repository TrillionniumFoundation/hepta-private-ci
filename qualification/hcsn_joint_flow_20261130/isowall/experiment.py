from pathlib import Path
from dataclasses import replace
from itertools import product
from hashlib import sha256
import argparse,json,sys
import numpy as np
from scipy.integrate import quad

def settings(pricing,put,params):
    base=pricing.Prices(params)
    zero=pricing.Prices(replace(params,coupon=0))
    b=zero.boundary/params.principal;a=(base.boundary-b*params.principal)/params.coupon;rho=-a/b
    probe=pricing.Prices(replace(params,coupon=params.coupon+1,principal=params.principal+rho))
    return base,probe,a,b,rho
def solve(x,eq,B,base,probe,rho):
    p=base.p;s=B/base.boundary
    psi=probe.equity(x)-base.equity(x)
    y=(eq-s*base.equity(x))/psi
    return np.array([s*p.coupon+y,s*p.principal+rho*y]),psi

def run(a):
    sys.path.insert(0,str(a.dual.resolve()))
    from dual import load
    m=load(a.pricing);put=load(a.put).common_wall_put
    config=m.Contract();rows=[];rng=np.random.default_rng(61903);finite=[]
    for sig,mat,rec,prem in product([.17,.23,.32],[.5,1.,2.],[.35,.60,.75],[0.,.01,.03]):
        p=replace(config,sigma=sig,maturity=mat,recovery=rec,premium=prem)
        base,probe,ac,bp,rho=settings(m,put,p)
        r=dict(sigma=sig,maturity=mat,recovery=rec,liquidity_premium=prem,
               B_C=ac,B_P=bp,rho=rho,base_B=base.boundary,
               common_wall_abs_error=abs(base.boundary-probe.boundary))
        samples=np.geomspace(.01,2.06,97)
        psi=np.array([probe.equity(x)-base.equity(x) for x in samples])
        r.update(psi_min=float(psi.min()),psi_max=float(psi.max()),positive_increments=int(np.sum(np.diff(psi)>0)))
        max_b=max_q=max_e=max_c=max_p=max_x=0.
        for ti in range(15):
            s=rng.uniform(.78,1.23);y=rng.uniform(-2.5,2.5);x=rng.uniform(.025,1.8)
            cc=s*p.coupon+y;pp=s*p.principal+rho*y
            truth=m.Prices(replace(p,coupon=cc,principal=pp));B=truth.boundary
            E=truth.equity(x);Q=float(put(x,B,base.gamma))
            xr=-np.log(base.gamma*Q/B)/base.gamma
            coord,phi=solve(xr,E,B,base,probe,rho)
            max_b=max(max_b,abs(B-s*base.boundary));max_q=max(max_q,abs(Q-B*np.exp(-base.gamma*x)/base.gamma))
            max_e=max(max_e,abs(E-s*base.equity(x)-y*(probe.equity(x)-base.equity(x))))
            max_c=max(max_c,abs(coord[0]-cc));max_p=max(max_p,abs(coord[1]-pp));max_x=max(max_x,abs(x-xr))
            finite.append([sig,mat,rec,prem,s,y,x,B,E,Q,cc,pp,coord[0],coord[1]])
        r.update(max_B_error=max_b,max_Q_error=max_q,max_E_error=max_e,
                 max_recovered_C_error=max_c,max_recovered_P_error=max_p,max_recovered_x_error=max_x)
        rows.append(r)
    base,probe,ac,bp,rho=settings(m,put,config);gamma=base.gamma;eta=base.eta;D=base.var/2
    t=config.maturity;qrate=base.q
    ginf=-(1-config.tax)+(1/qrate-rho)*(-np.expm1(-qrate*t))/t
    def forcing(y):
        F=base.hit(y);G=base.hit(y,qrate)
        return ginf-(G-np.exp(-qrate*t)*F)/(t*qrate)-np.exp(-qrate*t)*rho*F/t
    small=[]
    for x in [1e-5,3e-5,1e-4,3e-4,.001,.003,.01,.03,.1,.26,.56,1.16]:
        integrand=lambda v:np.exp(-eta*v)*forcing(v)*(-np.expm1(-(eta+gamma)*(x-v)))
        psi=-np.exp(eta*x)*quad(integrand,0,x,epsabs=1e-18)[0]/(D*(eta+gamma))
        small.append(dict(x=x,psi_quadrature=psi,psi_contract_difference=probe.equity(x)-base.equity(x),
                       psi_over_x_squared=psi/x**2,C_error_per_one_cent_E=.01/psi))
    # Fixed instrument ranges for coupon/principal-inversion experiments.
    n=1024;B=rng.uniform(55.,80.,n);x=np.exp(rng.uniform(np.log(.006),np.log(1.5),n));yc=rng.uniform(-2.5,2.5,n)
    s=B/base.boundary;c=s*config.coupon+yc;pr=s*config.principal+rho*yc
    E0=np.array([base.equity(v) for v in x]);psi=np.array([probe.equity(v) for v in x])-E0
    E=s*E0+yc*psi;Q=B*np.exp(-gamma*x)/gamma
    assert np.all((E>=0)&(E<=420)) and np.all((Q>=0)&(Q<=80/gamma))
    instruments={}
    def measure(v,lo,hi,levels):return lo+np.rint((v-lo)*levels/(hi-lo))*(hi-lo)/levels
    quant={}
    for bit in [8,12,16]:
        L=2**bit-1;bm=measure(B,55,80,L);qm=measure(Q,0,80/gamma,L);em=measure(E,0,420,L)
        valid=(qm>0)&(gamma*qm<bm);xr=np.full(n,np.nan);cc=np.full(n,np.nan);pp=np.full(n,np.nan)
        xr[valid]=-np.log(gamma*qm[valid]/bm[valid])/gamma
        for i in np.flatnonzero(valid):
            (cc[i],pp[i]),_=solve(xr[i],em[i],bm[i],base,probe,rho)
        phys=valid&(cc>=0)&(pp>0)
        qrows=[]
        for mask,label in [(np.full(n,True),'all'),(x<.03,'x<.03'),((x>=.03)&(x<.3),'.03<=x<.3'),(x>=.3,'x>=.3')]:
            ok=mask&valid
            qrows.append(dict(group=label,count=int(mask.sum()),range_invalid=int((mask&~valid).sum()),
                econ_invalid=int((mask&valid&~phys).sum()),
                valid_median_abs_C_error=float(np.median(abs(cc[ok]-c[ok]))),
                valid_p95_abs_C_error=float(np.quantile(abs(cc[ok]-c[ok]),.95))))
        instruments[str(bit)]=qrows;quant[str(bit)+'_C']=cc;quant[str(bit)+'_x']=xr
    original=[]
    for y in [-3.,0.,3.]:
        p=m.Prices(replace(config,coupon=config.coupon+y,principal=config.principal+rho*y))
        original.append(dict(coupon=p.p.coupon,principal=p.p.principal,B=p.boundary,
                  Q_at_056=float(put(.56,p.boundary,gamma)),E_at_056=p.equity(.56),hit_at_056=p.hit(.56)))
    a.out.mkdir(parents=True,exist_ok=True);f=a.out/'witnesses.npz'
    np.savez_compressed(f,sweep=np.array(finite),C=c,P=pr,x=x,B=B,Q=Q,E=E,**quant)
    summary=dict(source_hashes={str(p.name):sha256(p.read_bytes()).hexdigest() for p in [a.pricing,a.put]},
        assumptions='total annual coupon; total face principal; maturity m; fixed other paper coefficients and linear asset recovery',
        structure_grid=rows,unique_contracts=len(finite),baseline=dict(B=base.boundary,B_C=ac,B_P=bp,rho=rho,
                psi_near_contact_limit=((1-config.tax)+rho/t)/base.var,g_infty=ginf,psi_infty=ginf/config.r),
        small_margin=small,equal_wall_original_prices=original,quantized=instruments,
        observation_ranges=dict(B=[55,80],Q=[0,80/gamma],E=[0,420]),arrays_sha256=sha256(f.read_bytes()).hexdigest())
    (a.out/'analysis.json').write_text(json.dumps(summary,indent=2)+"\n")
    print('eligible',sum(r['rho']>=0 for r in rows),'worst errors',max(r['max_E_error'] for r in rows),
          max(r['max_recovered_C_error'] for r in rows),'quad',small[0])
if __name__=='__main__':
    p=argparse.ArgumentParser()
    for k in ['dual','pricing','put']:p.add_argument(k,type=Path)
    p.add_argument('--out',default=Path('results'),type=Path);run(p.parse_args())
