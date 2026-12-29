"""Numerical checks of the new renewal gain theorem, via SciPy matrix expm.

These are finite numerical checks in addition to the symbolic proof.  They do
not substitute for training, dataset evaluation, or whole-network stability.
"""
from pathlib import Path
import json
import math

import numpy as np
from scipy.linalg import expm


RHO, KAPPA = .5, .75
AC, AP, BETA = 3/16, 9/16, 1/4
DECAY = min(RHO, KAPPA*(1-BETA))
GAIN = max(1., KAPPA*(AC+AP+BETA))


def exact_map(u, dt):
    c,p,h = u
    # Coordinates are readout b, ready a, cumulative count n, constant 1.
    generator=np.array([[-KAPPA,KAPPA*BETA*h,0,KAPPA*(AC*c+AP*p)],
                        [0,-(RHO+h),0,RHO],
                        [0,h,0,0],
                        [0,0,0,0]],dtype=float)
    return expm(generator*dt)


def main():
    rng=np.random.default_rng(29122026)
    max_semigroup_ratio=0.
    max_invariant_violation=0.
    max_state_bound_ratio=0.
    max_count_bound_ratio=0.
    max_count_rate=0.
    for _ in range(1000):
        u=rng.uniform(0,1,3)
        dt=10**rng.uniform(-4,1)
        matrix=exact_map(u,dt)
        linear=matrix[:2,:2]
        ratio=np.linalg.norm(linear,ord=np.inf)/math.exp(-DECAY*dt)
        max_semigroup_ratio=max(max_semigroup_ratio,float(ratio))
        for b,a in ((0,0),(0,1),(1,0),(1,1)):
            out=matrix@np.array([b,a,0,1.])
            max_invariant_violation=max(max_invariant_violation,float(max(0,-out[0],-out[1],out[0]-1,out[1]-1)))
    # Independent time-varying input histories, exact on each held segment.
    for _ in range(50):
        initial=rng.uniform(0,1,2)
        z1=np.array([*initial,0,1.]);z2=z1.copy()
        bound=0.; count_bound=0.; total=0.
        for _ in range(100):
            u1=rng.uniform(0,1,3)
            u2=np.clip(u1+.02*rng.normal(size=3),0,1)
            dt=10**rng.uniform(-3,.5)
            perturbation=float(np.max(np.abs(u1-u2)))
            decay=math.exp(-DECAY*dt)
            # Integrate the bound on |delta a| over the held interval; include
            # direct |delta h| in the event readout derivative.
            integral_bound=bound*(1-decay)/DECAY
            integral_bound+=GAIN*perturbation/DECAY*(dt-(1-decay)/DECAY)
            count_bound+=perturbation*dt+integral_bound
            bound=decay*bound+GAIN*perturbation*(1-decay)/DECAY
            z1=exact_map(u1,dt)@z1;z2=exact_map(u2,dt)@z2
            total+=dt
            actual=float(np.max(np.abs(z1[:2]-z2[:2])))
            max_state_bound_ratio=max(max_state_bound_ratio,actual/max(bound,1e-30))
            max_count_bound_ratio=max(max_count_bound_ratio,abs(z1[2]-z2[2])/max(count_bound,1e-30))
            max_count_rate=max(max_count_rate,z1[2]/total,z2[2]/total)
            max_invariant_violation=max(max_invariant_violation,float(max(0,-min(z1[:2]),-min(z2[:2]),max(z1[:2])-1,max(z2[:2])-1)))
    result=dict(seed=29122026,method='Independent scipy.linalg.expm on augmented generator',
                proof_file='HX_GLOBAL_RENEWAL_THEOREMS_ZH.md',
                constants=dict(rho=RHO,kappa=KAPPA,alpha_call=AC,alpha_risk=AP,beta=BETA,
                               decay=DECAY,forcing_gain=GAIN,infinite_horizon_state_gain=GAIN/DECAY),
                frozen_map_cases=1000,corner_cases=4000,switched_histories=50,segments_per_history=100,
                maximum_semigroup_contraction_ratio=max_semigroup_ratio,
                maximum_state_gain_bound_ratio=max_state_bound_ratio,
                maximum_count_gain_bound_ratio=max_count_bound_ratio,
                maximum_invariance_violation=max_invariant_violation,
                maximum_mean_expected_event_rate=max_count_rate,
                interpretation='Finite numerical checks of the stated two-state system, not a whole-model accuracy or speed claim')
    assert max_semigroup_ratio<=1+2e-12
    assert max_state_bound_ratio<=1+2e-12
    assert max_count_bound_ratio<=1+2e-12
    assert max_invariant_violation<=2e-12
    assert max_count_rate<=1+2e-12
    Path(__file__).with_suffix('.json').write_text(json.dumps(result,indent=2)+'\n')
    print(json.dumps(result,indent=2))


if __name__=='__main__':
    main()
