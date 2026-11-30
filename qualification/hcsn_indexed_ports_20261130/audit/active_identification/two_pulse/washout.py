"""Recover the unknown mixture from off-drive preparations and first-event probes."""
import argparse
import json
from pathlib import Path

import numpy as np
from scipy.linalg import expm

from two_pulse import chain, decompose, first_probe


def off_coefficient(mu, speed, recovery, mix, t):
    far,near,ref=mu
    n=near*np.exp(-speed*t)
    r=ref*np.exp(-recovery*t)
    return speed*mix*(1.-n-r),speed*(1.-mix)*n


def identify(a, b, tau):
    """The intercept of a constant plus a geometric sequence, with the double-root case."""
    z=b[1]/b[0]
    with np.errstate(divide="ignore",invalid="ignore"):
        speed=-np.log(z)/tau
        v=[a[j+1]-z*a[j] for j in range(3)]
        first=v[1]-v[0]
        second=v[2]-2*v[1]+v[0]
        scale=np.maximum(1.,np.maximum(abs(v[0]),abs(v[1])))
        constant=np.maximum(abs(first),abs(v[2]-v[1]))<=1.e-12*scale
        plateau=np.where(constant,v[0],v[0]-first*first/second)
        four=plateau/((1-z)*speed)
        long=a[4]/speed
    return speed,four,long


def finite(mu,speed,recovery,mix,tau,tail,h,rng=None,n=0,reps=1):
    off,_=chain(0.,speed,recovery,mix)
    points=[0.,tau,2*tau,3*tau,tail]
    probes=(.33,.94)
    a=[];b=[]
    for t in points:
        local=mu@expm(t*off)
        rates=[]
        for v in probes:
            if h==0:
                rates.append(local@chain(v,speed,recovery,mix)[1])
            else:
                early,late,none=first_probe(local,v,speed,recovery,mix,h)
                if rng is not None:
                    draws=rng.multinomial(n,[early,late,none],size=reps)
                    early,late=draws[:,:2].T/n
                rates.append((3*early-late)/h)
        quad,lin=decompose(rates,probes)
        a.append(quad);b.append(lin)
    return identify(a,b,tau)


def exact_tests():
    rows=[]
    for mu in (np.array([.4,.2,.4]),np.array([.2,.3,.5]),np.array([.31,.69,0.]),np.array([.15,.10,.75])):
        for speed,recovery in ((.08,.085),(.68,.8),(3.,2.),(.5,.5),(5.,.3),(2.,4.)):
            for mix in (.05,.25,.50,.82,.98):
                delta=.64/max(speed,recovery)
                tail=4./min(speed,recovery)
                coeff=[off_coefficient(mu,speed,recovery,mix,t) for t in (0.,delta,2*delta,3*delta,tail)]
                a,b=zip(*coeff)
                fitted,four,long=identify(a,b,delta)
                # Compare with a separate matrix exponential of the full generator.
                s2,x2,w2=finite(mu,speed,recovery,mix,delta,tail,0.)
                residual=mix*(mu[1]*np.exp(-speed*tail)+mu[2]*np.exp(-recovery*tail))
                assert abs(long+residual-mix)<2e-12
                assert residual<=mix*(mu[1]+mu[2])*np.exp(-min(speed,recovery)*tail)+1.e-15
                rows.append([abs(fitted-speed),abs(four-mix),abs(four-x2),abs(long-w2)])
    err=np.max(np.array(rows),axis=0)
    assert max(err)<3.e-10
    return dict(cases=len(rows),max_speed_error=err[0],max_four_snapshot_mix_error=err[1],
                max_analytic_vs_independent_matrix_mix_error=err[2],max_tail_vs_matrix_error=err[3])


def sampled():
    speed,recovery,tau,tail,h=3.,2.,.42,2.,.06
    stories=[(np.array([.4,.2,.4]),.25),(np.array([.2,.3,.5]),.5)]
    rng=np.random.default_rng(2026113052)
    out=[]
    for mu,mix in stories:
        exact=finite(mu,speed,recovery,mix,tau,tail,0.)
        finite_pop=finite(mu,speed,recovery,mix,tau,tail,h)
        trials=[]
        for n in (20000,2000000,200000000):
            fit,four,long=finite(mu,speed,recovery,mix,tau,tail,h,rng,n,1024)
            metrics={}
            for key,s in (("four_snapshot",four),("tail",long)):
                valid=np.isfinite(s)&np.isfinite(fit)&(fit>0)
                data=s[valid]
                metrics[key]=dict(valid_fraction=float(valid.mean()),
                        quantiles=np.quantile(data,[.025,.5,.975]).tolist(),
                        conditional_rmse=float(np.sqrt(np.mean((data-mix)**2))),
                        in_unit_interval_fraction=float((valid&(s>=0)&(s<=1)).mean()))
            trials.append(dict(n_per_group=n,groups=10,replicates=1024,**metrics))
        out.append(dict(initial=mu.tolist(),mix=mix,speed=speed,recovery=recovery,
                  delta=tau,tail=tail,probe_width=h,
                  instantaneous=dict(speed=exact[0],four_snapshot=exact[1],tail=exact[2]),
                  finite_probe_population=dict(speed=finite_pop[0],four_snapshot=finite_pop[1],tail=finite_pop[2]),
                  sampled=trials))
    return out


if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("output",type=Path);o=p.parse_args()
    with o.output.open("x") as f:
        json.dump(dict(exact=exact_tests(),finite=sampled()),f,indent=2,sort_keys=True,allow_nan=False)
        f.write("\n")
