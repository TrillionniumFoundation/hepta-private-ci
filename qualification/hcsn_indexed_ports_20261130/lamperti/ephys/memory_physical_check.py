"""Simulate the physical non-Markovian voltage process with its real causal filter and explicit Ito drift."""
import argparse
import json
from pathlib import Path
import numpy as np
from scipy.special import expit
from coarsened_fit import chart
from full_price_force import module
from landmark_fit import law


def simulate(dt,stepsize,curve,var,level,alpha,initial,mu,slope_mv,seed):
    n=stepsize;T=20.;N=round(T/dt);delay=[round(x/dt) for x in (.2,2.,8.)];k0,k2,k8=delay
    ringlen=k8+k0+1
    offsets=np.array([0.,2.,8.])
    const= -40.-20*initial
    raw=np.empty((ringlen,n))
    for t in range(-ringlen+1,1):raw[t%ringlen]=const+slope_mv*t*dt
    # Discrete integral of linearly interpolated history over the trailing duration.
    sm=np.tile((const-slope_mv*(offsets+.1))[:,None],(1,n))
    value=np.full(n,initial);hit=np.zeros(n,bool);refhit=np.zeros(n,bool)
    zcum=np.zeros(n);variance=0.;exposures=0;amin=np.inf;amax=-np.inf
    rng=np.random.default_rng(seed)
    def filters(means):
        gm=(means[0]-means[1:])/np.array([2.,8.])[:,None]
        y=expit(np.arcsinh(gm));s,r=y
        a=(1-s)*(1-r)*alpha[0]+s*(1-r)*alpha[1]+(1-s)*r*alpha[2]+s*r*alpha[3]
        da_s=((1-r)*(alpha[1]-alpha[0])+r*(alpha[3]-alpha[2]))*s*(1-s)/np.sqrt(1+gm[0]**2)
        da_r=((1-s)*(alpha[2]-alpha[0])+s*(alpha[3]-alpha[1]))*r*(1-r)/np.sqrt(1+gm[1]**2)
        return a,np.array([da_s,da_r])
    a,_=filters(sm);z0=float(a[0]*curve(initial)/np.sqrt(level));Z=np.full(n,z0)
    for j in range(N):
        a,da=filters(sm)
        dvmean=np.array([(raw[(j-k)%ringlen]-raw[(j-k-k0)%ringlen])/.2 for k in (0,k2,k8)])
        dg=(dvmean[0]-dvmean[1:])/np.array([2.,8.])[:,None]
        adot=(da*dg).sum(axis=0)
        g=var(value)*level;sdphys=np.sqrt(g)/a
        D=curve(value)/np.sqrt(level)
        b=sdphys*(mu-D*adot)+level*var(value,1)/(4*a*a)
        dw=np.sqrt(dt)*rng.standard_normal(n);next_x=value+b*dt+sdphys*dw
        next_z=Z+mu*dt+dw
        u=rng.uniform(size=n)
        # Each Euler substep has frozen coefficients, with its Gaussian bridge crossings.
        p=np.exp(np.minimum(0.,-2*value*next_x/(sdphys*sdphys*dt)))
        p_ref=np.exp(np.minimum(0.,-2*Z*next_z/dt))
        hit|=(next_x<=0)|(u<p)
        refhit|=(next_z<=0)|(u<p_ref)
        # Post-hit trajectories are cemetery paths. Their continuation is excluded.
        value=np.where(hit,.01,np.maximum(next_x,0.))
        raw[(j+1)%ringlen]=-40.-20*value
        sm+=dt*dvmean
        a_next,_=filters(sm)
        S=~hit
        if S.any():
            rerr=a_next[S]*curve(value[S])/np.sqrt(level)-next_z[S]
            variance+=float(rerr@rerr);exposures+=len(rerr)
            amin=min(amin,float(a_next[S].min()));amax=max(amax,float(a_next[S].max()))
        Z=next_z
    _,lf,_,_=law(np.array([z0]),np.array([T]),np.array([mu]))
    return dict(dt=dt,paths=n,analytic_hit=float(np.exp(lf[0])),reference_hit=float(refhit.mean()),
                actual_physical_hit=float(hit.mean()),paired_hit_disagreement=float((hit!=refhit).mean()),
                all_surviving_time_points_coordinate_rmse=float(np.sqrt(variance/exposures)),minimum_a=amin,maximum_a=amax,
                initial_z=z0)


def main():
    ap=argparse.ArgumentParser()
    for k in ['pricing','pde-component','prices','output']:ap.add_argument('--'+k,type=Path,required=True)
    a=ap.parse_args();pm=module('finite_memory_reference_contract',a.pde_component);pr=pm.reference(a.pricing)
    m=json.loads(a.prices.read_text())['1']['arms']['full']
    z,v=chart(pm,pr,m,5.);level=np.exp(m['params'][0])
    results=[]
    for x,mu,s in [(.35,-.15,.6),(.30,.05,-.4)]:
        alpha=np.array([.04,.16,.20,.08])
        runs=[simulate(dt,3072,z,v,level,alpha,x,mu,s,813236+n) for n,dt in enumerate([.05,.025,.0125])]
        results.append(dict(initial=x,mu=mu,pre_voltage_slope_mV_per_ms=s,corner_scales=alpha.tolist(),runs=runs))
    a.output.write_text(json.dumps(results,separators=(',',':'),allow_nan=False)+'\n')


if __name__=='__main__':main()
