import json
from pathlib import Path
import numpy as np
import torch
from switch import T, S, RESET, REF, count, compose, drift_at_contract

ROOT=Path(__file__).resolve().parent

def passage(z,c,rng):
    if abs(c)<1e-12:return (z/(S*rng.standard_normal(len(z))))**2
    gap=rng.wald(z/abs(c),(z/S)**2)
    if c<0:gap[rng.random(len(z))>np.exp(2*c*z/S**2)]=np.inf
    return gap


def conditional_survivor(z,dt,c,rng):
    res=np.empty(len(z));waiting=np.arange(len(z))
    while len(waiting):
        xx=z[waiting];tt=dt[waiting]
        y=xx-c*tt+S*np.sqrt(tt)*rng.standard_normal(len(waiting))
        chance=-np.expm1(-2*xx*np.maximum(y,0.)/(S*S*tt))
        accept=rng.random(len(waiting))<chance;res[waiting[accept]]=y[accept];waiting=waiting[~accept]
    return res


def segment(z,remaining,c,rng,full_state):
    n=len(z);nsp=np.zeros(n,dtype=int);margin=np.zeros(n);age=np.full(n,-1.)
    active=np.flatnonzero(remaining>0)
    while len(active):
        now=remaining[active];gap=passage(z[active],c,rng);hit=gap<=now
        if full_state and (~hit).any():
            loc=active[~hit];margin[loc]=conditional_survivor(z[loc],now[~hit],c,rng)
        idx=active[hit];left=now[hit]-gap[hit];nsp[idx]+=1
        linger=left<REF;age[idx[linger]]=left[linger]
        active=idx[~linger];remaining[active]=left[~linger]-REF;z[active]=RESET
    return nsp,margin,age


def mc(n,delta,c0,c1,seed):
    rng=np.random.default_rng(seed);q,margin,age=segment(np.full(n,.25),np.full(n,.80),c0,rng,True)
    ref=age>=0;im=(~ref)&(margin<=delta);active=~(im|ref)
    second_start=np.full(n,RESET);second_start[active]=margin[active]-delta
    remain=np.full(n,.65);remain[im]-=REF;remain[ref]-=REF-age[ref]
    q2,_,_=segment(second_start,remain,c1,rng,False);total=q+q2+im
    return dict(n=n,mean=total.mean(),mc_se=total.std()/np.sqrt(n),immediate=im.mean(),refractory=ref.mean())


def main():
    torch.set_num_threads(1);quotes=json.loads((ROOT/'quotes.json').read_text());results={'homogeneous':[],'switch':[]}
    c0=float(drift_at_contract(0.,quotes));target=float(count(1.45,.25,c0))
    for split in (.10,.53,.80,1.20):
        phase=compose(split,1.45-split,.25,c0,c0,0.)
        result={k:float(v) for k,v in phase.items()};result.update(split=split,total_single_window=target,absolute_error=abs(target-result['total']))
        assert abs(result['live']+result['refractory']-1)<2e-9 and result['absolute_error']<2e-8
        results['homogeneous'].append(result)
    for i,shift in enumerate([-.16,0.,.12,.23]):
        jump=T(shift).clone().requires_grad_();drift=drift_at_contract(jump,quotes)
        other=T(float(drift.detach())).requires_grad_()
        # Independent drift and full contract gain (direct margin shift and quotation response).
        z=compose(.80,.65,.25,c0,other,jump);dx,dc=torch.autograd.grad(z['total'],(jump,other))
        dp=torch.autograd.grad(drift,jump)[0];full=float(dx+dc*dp)
        def f(d,c=None):return float(compose(.80,.65,.25,c0,drift_at_contract(d,quotes) if c is None else c,d)['total'])
        h=1e-5;fd=(f(shift+h)-f(shift-h))/(2*h);fdc=(f(shift,float(other.detach())+h)-f(shift,float(other.detach())-h))/(2*h)
        q={k:float(v.detach()) for k,v in z.items()};sim=mc(300000,shift,c0,float(other.detach()),2345+i)
        q.update(log_wall_jump=shift,first_toward=c0,second_toward=float(other.detach()),exact_contract_gradient=full,contract_fd=fd,independent_drift_gradient=float(dc),drift_fd=fdc,reset_every_frame_mean=q['first']+float(count(.65,RESET,other.detach())),monte_carlo=sim)
        assert abs(q['total']-sim['mean'])<6*sim['mc_se'] and abs(full-fd)<1e-6 and abs(float(dc)-fdc)<1e-6
        results['switch'].append(q)
    print(json.dumps(results,indent=2,allow_nan=False))
if __name__=='__main__':main()
