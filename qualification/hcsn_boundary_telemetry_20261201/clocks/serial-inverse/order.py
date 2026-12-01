"""Infer stage order using globally timed stop-or-pass entrance probes."""
import json
import hashlib
from pathlib import Path
import numpy as np
from scipy.stats import beta
from serial import f,terminal_times

S=.25
RATE=.8

def exact(u,w,order):
    before=0.
    cost=np.zeros(len(u))
    for j in order:
        cost[j]=before
        before+=u[j]*(f(w[j],S+RATE)-f(w[j],S))
    baseline=np.exp(-np.sum(u*f(w,S)))
    return baseline*np.exp(-cost),cost

def observed(rng,u,w,order,gate,n):
    total=np.zeros(n)
    for j in order:
        if j==gate:
            dead=rng.exponential(1/RATE,size=n)<total
            total[dead]=np.inf
        total+=terminal_times(rng,u[j:j+1],w[j:j+1],n)
    return total

def failure_interval(fail,n):
    return [0. if not fail else float(beta.ppf(.025,fail,n-fail+1)),
        1. if fail==n else float(beta.ppf(.975,fail+1,n-fail))]

def investigate(case,u,w,order):
    expmass,exactcost=exact(u,w,order)
    assert np.array_equal(np.argsort(-expmass),order)
    rng=np.random.default_rng({'mixed':2704307,'rare':2704308,'identical':2704309}[case])
    outcomes={(n,h):[0,0,[]] for n in (128,512,4096,32768) for h in (3.,48.,np.inf)}
    for rep in range(72):
        obs=[observed(rng,u,w,order,j,32768) for j in range(len(u))]
        for n,h in outcomes:
            vals=np.array([np.sum(np.exp(-S*t[:n])*(t[:n]<=h))/n for t in obs])
            tie=len(np.unique(vals))<len(vals)
            fail=tie or not np.array_equal(np.argsort(-vals),order)
            row=outcomes[n,h]
            row[0]+=int(fail);row[1]+=int(tie)
            row[2].append(np.max(abs(vals-expmass)))
    rows=[]
    for (n,h),(fail,tie,err) in outcomes.items():
        rows.append(dict(paths_per_gate=n,horizon=str(h),replicates=72,ordering_failures=fail,ambiguous_ties=tie,
            failure_CP95=failure_interval(fail,72),median_max_abs_transform_error=np.median(err)))
    return dict(order=order.tolist(),theoretical_gated_masses=expmass.tolist(),prefix_cost=exactcost.tolist(),
        min_gap_in_gated_masses=float(np.min(-np.diff(expmass[order]))),sampling=rows)

def run():
    rng=np.random.default_rng(2704306)
    tests=[]
    for k in [3,5,9]:
        u=rng.uniform(.1,.8,k);w=rng.choice([-.6,0,.3],size=k);sequence=rng.permutation(k)
        vals,cc=exact(u,w,sequence)
        tests.append(dict(k=k,truth=sequence.tolist(),recovery=np.argsort(-vals).tolist(),min_gap=np.min(-np.diff(vals[sequence]))))
        assert np.array_equal(sequence,np.argsort(-vals))
    order=np.array([2,0,1])
    cases={k:investigate(k,u,w,order) for k,u,w in [('mixed',np.array([.48,.62,.55]),np.array([.20,.20,-.35])),
        ('rare',np.array([.48,.62,.55]),np.array([.90,.90,.80])),('identical',np.full(3,.5),np.full(3,.2))]}
    # Population scaling for fixed discount: RMS relative error of a sample mean.
    scale=[]
    for k in [1,3,6,12,24,48]:
        U=.5;W=.25;s=1.
        logratio=k*U*(2*f(W,s)-f(W,2*s))
        scale.append(dict(k=k,per_stage_normalized_distance=U,drift=W,discount=s,baseline_ever_hit=np.exp(-2*k*U*W),
            paths_for_one_percent_relative_rms=int(np.ceil(np.expm1(logratio)/.01**2))))
    return dict(protocol_sha256=hashlib.sha256(Path(__file__).with_name('ORDER_PROTOCOL.md').read_bytes()).hexdigest(),
        exact=tests,sampled=cases,depth_cost=scale)

if __name__=='__main__':print(json.dumps(run(),indent=2,allow_nan=False))
