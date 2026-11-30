"""Shared physical v/a² and four drift weights in waveform and spike-time forecasts."""
import argparse
import json
import math
from pathlib import Path
import numpy as np
from scipy.special import ndtr
from conditional_newton import data,inputs,combined,numerical_moments,diff
from endpoint_likelihood import contract_grid,prepare,bridge
from joint_event_scale import prepare_windows
from landmark_fit import pooled,curve,object_,metrics,LOG2PI
from full_price_force import module

SCALES=(.08,.10,.125,.16,.20,.25,.32,.40,.50,.63,.80,1.,1.25,1.60)
RATIOS=(0.,.01,.03,.1,.3,1.,3.,10.,30.,100.,float('inf'))


def waves(raw,a):
    z=a*raw['z']; w=a*raw['w']; L=a*raw['L']; d=w-z
    survival_ratio=bridge(z,w,L,1.,4)
    assert survival_ratio.min()>0
    base=.5*(LOG2PI+np.log(raw['v']/a**2)+d*d)-np.log(survival_ratio)
    return dict(z=z,d=d,L=L,phi=raw['phi'],w=raw['weights'],base=base)


def moments(z,L,mu):
    # A second wall over 15 normal standard deviations beyond |drift| has
    # negligible effect. Integrate the full killed kernel for overlapping walls.
    dist=np.minimum(z,L-z); far=np.maximum(z,L-z)
    direct=(far<15+abs(mu))|(dist<1e-6)|(abs(mu)>10)
    near=(~direct)&(dist<15+abs(mu))
    S=np.ones(len(z)); E=mu.copy(); V=np.ones(len(z))
    if near.any():
        q=dist[near]; eps=np.where(z[near]<L[near]/2,1.,-1.);m=eps*mu[near]
        def integ(c):
            t=q+c;p=ndtr(t);b=np.exp(-.5*t*t)/np.sqrt(2*np.pi)
            return np.array([p,c*p+b,(c*c+1)*p+(c-q)*b])
        out=integ(m)-np.exp(-2*m*q)*integ(m-2*q)
        S[near]=out[0]; E[near]=eps*out[1]/out[0];V[near]=out[2]/out[0]-E[near]**2
    for k in np.flatnonzero(direct):
        S[k],E[k],V[k]=numerical_moments(z[k],L[k],mu[k],1)
    if min(S.min(),V.min())<=0:raise ValueError('waveform mass or variance underflow')
    return S,E,V


def waveobj(theta,g):
    P=g['phi'];m=P@theta
    S,E,V=moments(g['z'],g['L'],m);w=g['w']
    point=g['base']+.5*m*m-m*g['d']+np.log(S)
    return w@point,(w*(E-g['d']))@P,P.T@((w*V)[:,None]*P),point


def optimize(theta,v,e,ratio):
    alpha=ratio/(1+ratio) if np.isfinite(ratio) else 1.
    def obj(q):
        vw,gw,Hw,_=waveobj(q,v)
        ve,ge,He=object_(q,e,False)
        return (1-alpha)*vw+alpha*ve,(1-alpha)*gw+alpha*ge,(1-alpha)*Hw+alpha*He
    for k in range(60):
        loss,grad,H=obj(theta)
        if abs(grad).max()<4e-9:break
        if np.linalg.eigvalsh(H)[0]<=0:raise ValueError('singular readout Hessian')
        step=np.linalg.solve(H,grad)
        for j in range(28):
            f=2.**-j;c=theta-f*step
            if np.max(abs(v['phi']@c))>8.:continue
            try:ok=obj(c)[0]<=loss-1e-4*f*(grad@step)+1e-14
            except ValueError:ok=False
            if ok:break
        else:raise ValueError(('line search',ratio,theta,grad))
        theta=c
    if abs(grad).max()>1e-7:raise ValueError(('Newton residual',ratio,theta,grad))
    return dict(theta=theta.tolist(),train_wave=float(waveobj(theta,v)[0]),
                train_spike=float(object_(theta,e,False)[0]),iterations=k,max_gradient=float(abs(grad).max()),
                min_eig=float(np.linalg.eigvalsh(H)[0]))


def delta(d,ref):
    return diff(list(d.values()),[ref[key] for key in d])


def main():
    ap=argparse.ArgumentParser()
    for k in ['pricing','pde-component','prices','endpoints','landmarks','output']:
        ap.add_argument('--'+k,type=Path,required=True)
    for k in ['fits','voltage-benchmark','event-benchmark']:
        ap.add_argument('--'+k,type=Path)
    o=ap.parse_args()
    price_model=json.loads(o.prices.read_text())['1']['arms']['full']
    pde=module('financial_geometry_for_pareto',o.pde_component);price=pde.reference(o.pricing)
    geometry=prepare(contract_grid(pde,price,2048),price_model)
    wave_raw={d:inputs(pack['1'],geometry,price_model) for d,pack in data(o.endpoints).items()}
    event=prepare_windows(json.loads(o.landmarks.read_text()),40,'official',price_model,curve(pde,price,40,price_model))
    assert set(wave_raw)==set(event)
    donor_order=list(wave_raw); offsets=np.cumsum([0]+[len(v['z']) for v in wave_raw.values()])
    V=combined(wave_raw,1);E=pooled(event)
    pre=json.loads(o.fits.read_text()) if o.fits else None
    if pre:
        vw=json.loads(o.voltage_benchmark.read_text())['by_lag']['1']['arms']['drop_both']['values']['conditioned_newton']['held']
        ew=json.loads(o.event_benchmark.read_text())['40']['by_arm']
        events={k:ew[k]['event_newton'] for k in ('glm','glm4')}
        rng=np.random.default_rng(813091);resample=rng.integers(0,len(donor_order),(4000,len(donor_order)))
    rows={}
    selected={}
    for a in SCALES:
        v=waves(V,a);e=dict(E,d=a*E['d']);tag=str(a);rows[tag]={}
        theta=np.zeros(4)
        for ratio in RATIOS:
            name=str(ratio)
            if pre:
                theta=np.array(pre['rows'][tag][name]['theta'])
                arr=waveobj(theta,v)[-1];wd={d:float(arr[s:t].mean()) for d,s,t in zip(donor_order,offsets,offsets[1:])}
                ed={d:metrics(dict(g,d=a*g['d']),theta,False) for d,g in event.items()}
                wave=np.array([wd[d]-vw[d] for d in donor_order])
                tim=np.array([ed[d]['joint_nll']-events['glm'][d]['joint_nll'] for d in donor_order])
                b=(wave[resample].mean(1),tim[resample].mean(1))
                rows[tag][name]=dict(voltage=wd,event=ed,wave_gap=delta(wd,vw),
                     time_gap=delta({d:v['joint_nll'] for d,v in ed.items()},{d:v['joint_nll'] for d,v in events['glm'].items()}),
                     binary_gap=delta({d:v['binary_nll'] for d,v in ed.items()},{d:v['binary_nll'] for d,v in events['glm'].items()}),
                     glm4_time_gap=delta({d:v['joint_nll'] for d,v in ed.items()},{d:v['joint_nll'] for d,v in events['glm4'].items()}),
                     one_sided_upper=[float(np.quantile(y,.95)) for y in b],
                     joint_bootstrap_fraction_under_margin=float(np.mean((b[0]<=.01)&(b[1]<=.01))),
                     donors_both_strict=sum(int(x<=0 and y<=0) for x,y in zip(wave,tim)),
                     donors_both_margin=sum(int(x<=.01 and y<=.01) for x,y in zip(wave,tim)))
            else:
                r=optimize(theta,v,e,ratio);theta=np.array(r['theta']);rows[tag][name]=r
        print('held' if pre else 'train',tag,flush=True)
    if pre:selected=pre['selected']
    else:
        for ratio in RATIOS:
            alp=ratio/(1+ratio) if np.isfinite(ratio) else 1.
            selected[str(ratio)]=min(rows,key=lambda a:(1-alp)*rows[a][str(ratio)]['train_wave']+alp*rows[a][str(ratio)]['train_spike'])
    o.output.write_text(json.dumps(dict(rows=rows,selected=selected),separators=(',',':'),allow_nan=False)+'\n')


if __name__=='__main__':main()
