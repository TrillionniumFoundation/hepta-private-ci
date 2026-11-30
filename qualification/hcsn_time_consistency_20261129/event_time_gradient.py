"""Differentiate positive physical delay and external slope-change times.

The physical duration order is locally fixed. Derivatives at collisions of
moving knot families are intentionally outside this smooth-domain operator.
"""
import argparse
from bisect import bisect_right
from fractions import Fraction
import hashlib
import json
from pathlib import Path

import numpy as np
from scipy.sparse.linalg import expm_multiply
from threadpoolctl import threadpool_limits

from delay_ladder import independent_dde, model_blocks, segment_matrix, starting


def knots(tau,switches,T):
    tau,T=Fraction(str(tau)),Fraction(str(T))
    starts=[Fraction(0)]+[Fraction(str(s)) for s in switches]
    if not (tau>0 and T>0 and all(a<b<T for a,b in zip(starts,starts[1:]))):
        raise ValueError('Require increasing interior switch times and positive delay/horizon')
    args=1+len(switches)
    stamps={Fraction(0):np.zeros(args),T:np.zeros(args)}
    for regime,s in enumerate(starts):
        for j in range(int(T/tau)+1):
            u=s+j*tau
            if u==0 or u>T:
                continue
            derivative=np.zeros(args)
            derivative[0]=j
            if regime:
                derivative[regime]=1.
            if u in stamps and not np.array_equal(stamps[u],derivative):
                raise ValueError('Distinct physical-clock families collide at the evaluation point')
            stamps[u]=derivative
    return tau,starts,sorted(stamps),stamps


def clock_derivatives(k,params,tau,switches,T=1.):
    tau,starts,intervals,speeds=knots(tau,switches,T)
    width=k+1
    info=1+len(switches)
    state=np.zeros((1+info,1,width))
    state[0,0,:k]=starting(k)
    for lo,hi in zip(intervals,intervals[1:]):
        if int(lo/tau)+1>state.shape[1]:
            extra=np.zeros((1+info,1,width))
            extra[0,0,:k]=starting(k)
            state=np.concatenate((state,extra),axis=1)
        mid=(lo+hi)/2
        indices=[(bisect_right(starts,mid-j*tau)-1)%2 for j in range(state.shape[1])]
        full=segment_matrix(k,indices,params)
        order=state.shape[1]*width
        a=full[:order,:order]
        entered=state.reshape(1+info,order)
        state=expm_multiply(float(hi-lo)*a,entered.T).T.reshape(state.shape)
        # Derivative of exp(Delta A) wrt duration. The generator stays
        # fixed on this branch of the ordered-physical-clock decomposition.
        generator_action=(a@state[0].ravel()).reshape(state.shape[1:])
        state[1:]+=(speeds[hi]-speeds[lo])[:,None,None]*generator_action[None,:,:]
    return np.stack([state[:,0,:k].sum(1),state[:,0,-1],
                     state[:,0,-1]-(state[:,1,-1] if state.shape[1]>1 else 0.)],axis=1)


def experiment():
    params0=np.array([.23,.37,.82])
    h=2e-5
    rows=[]
    for k,regimes in [(1,[.9,1.8]),(12,[.2,-.28]),(24,[.2,-.28])]:
        out=clock_derivatives(k,regimes,params0[0],params0[1:])
        def independent(physical):
            tau,s1,s2=physical
            return independent_dde(k,tau,regimes,[(0,0),(s1,1),(s2,0)])
        fd=[]
        for off in h*np.eye(3):
            f=lambda scale:independent(params0+scale*off)
            fd.append((f(-2)-8*f(-1)+8*f(1)-f(2))/(12*h))
        err=float(np.abs(np.asarray(fd)-out[1:]).max())
        rows.append(dict(atoms=k,regimes=regimes,primal_and_clock_jac=out.tolist(),
                         independent_dde_4point= np.asarray(fd).tolist(),
                         max_abs_derivative_error=err,
                         max_abs_derivative_mass_balance=float(abs(out[1:,0]+out[1:,2]).max())))
    collisions=0
    for delay,ss in [(.25,[.37,.82]),(.23,[.46,.82])]:
        try:
            knots(delay,ss,1.)
        except ValueError as e:
            if 'collide' not in str(e):
                raise
            collisions+=1
    assert collisions==2
    assert max(r['max_abs_derivative_error'] for r in rows)<1e-7
    assert max(r['max_abs_derivative_mass_balance'] for r in rows)<1e-10
    return dict(parameters=['physical delay','time of first slope change','time of second slope change'],
                stimulus=params0.tolist(),observables=['live mass','expected count','refractory mass'],
                cases=rows,explicit_collision_rejections=collisions,
                sources={n:hashlib.sha256(Path(__file__).with_name(n).read_bytes()).hexdigest()
                         for n in ('event_time_gradient.py','delay_ladder.py')})


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('--output',type=Path,required=True)
    args=parser.parse_args()
    with threadpool_limits(limits=1):
        result=experiment()
    with args.output.open('x') as f:
        json.dump(result,f,indent=2,allow_nan=False)
        f.write('\n')
