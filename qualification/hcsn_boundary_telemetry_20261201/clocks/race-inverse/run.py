"""Frozen grid, simulation, counterexamples and competing-model comparisons."""
from pathlib import Path
import hashlib
import json
import numpy as np
from race import T,LAGS,draw,joint,marginal,mark_marginals,observed_curve,race_survival,recover_surface,single_lag

def intervals(trials):
    x=np.array(trials)
    return dict(median=np.median(x,axis=0).tolist(),q90=np.quantile(x,.9,axis=0).tolist())

def sample(coupling):
    rng=np.random.default_rng({'independent':62301,'shared':62302,'opposite':62303}[coupling])
    S=np.stack([marginal(T,j) for j in range(2)])
    J=joint(T[:,None],T[None,:],coupling)
    curves=np.stack([race_survival(T,d,coupling) for d in LAGS])
    one=single_lag(curves[8],curves[9])
    two=recover_surface(curves)
    assert np.max(abs(two-J))<1e-14
    if coupling=='independent':assert np.max(abs(one-S))<1e-14
    known=dict(max_single_lag_marginal_error=np.max(abs(one-S)),max_two_sided_surface_error=np.max(abs(two-J)),
        single_lag_by_branch=one.tolist(),true_mar=S.tolist(),
        interaction_4=float(1-S[0,-1]-S[1,-1]+J[-1,-1]),true_surface=J.tolist())
    result={}
    for n in [512,8192]:
        selected=[];violated=0;failed=0
        for rep in range(36):
            obs=[];marked=None
            for d in LAGS:
                t,mark=draw(rng,n,d,coupling)
                obs.append(observed_curve(t))
                if d==0:marked=mark_marginals(t,mark)
            obs=np.array(obs)
            try:rec=single_lag(obs[8],obs[9])
            except ValueError:
                failed+=1;continue
            nonphysical=np.any(rec<0)|np.any(rec>1+1e-12)|np.any(np.diff(rec,axis=1)>1e-12)
            violated+=int(nonphysical)
            both=recover_surface(obs)
            est_j=1-obs[0,-1]-obs[-1,-1]+obs[8,-1]
            # A third empirical alternative paths makes the information budget explicit.
            direct=np.stack([obs[0],obs[-1]])
            selected.append([np.max(abs(rec-S)),np.max(abs(marked-S)),np.max(abs(both-J)),
                             np.max(abs(direct-S)),abs(est_j-known['interaction_4'])])
        result[str(n)]=dict(reps=36,undefined_single_lag=failed,invalid_single_lag_shape=violated,errors=intervals(selected))
    return dict(population=known,sampled=result)

def topology():
    rng=np.random.default_rng(62304)
    totals={}
    for kind in ['race','route','serial']:
        out=[]
        for rep in range(72):
            # launch later than the landmark so this branch cannot fire before it.
            p=[]
            for d in [0.,-4.,4.]:
                t,_=draw(rng,4096,d,'shared',kind)
                p.append(float(np.mean(t<=4)))
            out.append([*p,p[1]+p[2]-p[0]])
        out=np.array(out)
        totals[kind]=dict(reps=72,per_arm=4096,mean=out.mean(0).tolist(),
            sample_q025_q975=np.quantile(out,[.025,.975],axis=0).T.tolist())
    return totals

def bump_example():
    # Start with exp(-x-y). Disjoint supports x in [2,3], y in [0,.25] are invisible on ALL y>=x.
    # Bound derivative of b=16(x-2)^2(3-x)^2 by 8, of c=(1-4y)^2 by 8.
    eps=.0005
    density_floor=np.exp(-3.25)-64*eps
    assert density_floor>0
    return dict(epsilon=eps,strict_lower_bound_density_on_perturbed_rectangle=density_floor,
            changed_X_survival_at_2_5=eps,all_nonnegative_branch1_lags_identical=True,
            all_nonnegative_branch1_lags_and_winner_marks_identical=True)

if __name__=='__main__':
    result=dict(protocol_sha256=hashlib.sha256(Path(__file__).with_name('PROTOCOL.md').read_bytes()).hexdigest(),
        grid=T.tolist(),signed_lags=LAGS.tolist(),
        sampling_metrics=['single_delay_max_marginal_error','mark_Nelson_Aalen_max_marginal_error',
            'two_sided_scan_max_joint_survival_error','two_shutdown_arms_max_marginal_error','race_interaction_abs_error'],
        scenarios={k:sample(k) for k in ['independent','shared','opposite']},
        topology=topology(),counterexample=bump_example())
    print(json.dumps(result,indent=2,allow_nan=False))
