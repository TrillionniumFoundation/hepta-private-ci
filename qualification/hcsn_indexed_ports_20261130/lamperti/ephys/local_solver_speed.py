"""Equal-accuracy CPU timing for the fixed-geometry exact joint physical observation likelihood."""
import argparse
import json
import os
from pathlib import Path
import platform
from time import perf_counter_ns
import numpy as np
import torch
from coarsened_fit import ARMS,chart,observation,pooled,objective
from two_mode import weighted_fit
from full_price_force import module


def closed_torch(g):
    t,w,Q=g['t'],g['weights'],g['Q']
    B=Q.T@((w/t)[:,None]*Q)
    s=-torch.linalg.solve(B[1:,1:],B[1:,0])
    C=w@((Q[:,0]+Q[:,1:]@s)**2/t)
    good=~g['event'];cw=w[good];c=g['c'][good]
    lo=1/torch.sqrt(C);hi=torch.sqrt((1+2*cw.sum())/C)
    for k in range(52):
        mid=(lo+hi)*.5;u=mid**2*c
        residual=C*mid*mid-1-2*(cw@(u*torch.exp(-u)/(-torch.expm1(-u))))
        if float(residual)<0:lo=mid
        else:hi=mid
    q=(lo+hi)*.5
    return torch.cat([q.reshape(1),q*s]).numpy(),53


def lbfgs(g):
    param=torch.zeros(5,dtype=torch.float64,requires_grad=True)
    candidate=torch.optim.LBFGS([param],lr=1.,max_iter=160,max_eval=250,tolerance_grad=1e-10,
                                tolerance_change=1e-13,history_size=20,line_search_fn='strong_wolfe')
    calls=0;good=~g['event']
    def closure():
        nonlocal calls
        candidate.zero_grad();q=torch.cat([torch.exp(param[:1]),param[1:]])
        base=g['constant']-param[0]+.5*(g['Q']@q)**2/g['t']
        u=g['c'][good]*q[0]**2
        val=g['weights']@base-g['weights'][good]@torch.log(-torch.expm1(-u))
        val.backward();calls+=1
        return val
    candidate.step(closure)
    q=param.detach().numpy().copy();q[0]=np.exp(q[0]);return q,calls


def main():
    ap=argparse.ArgumentParser()
    for k in ['pricing','pde-component','prices','data','reference','output']:ap.add_argument('--'+k,type=Path,required=True)
    a=ap.parse_args();torch.set_num_threads(1);torch.set_num_interop_threads(1)
    obs=json.loads(a.data.read_text());prices=json.loads(a.prices.read_text())['1']['arms'];frozen=json.loads(a.reference.read_text())['fits']
    pde=module('solver_speed_contract',a.pde_component);p=pde.reference(a.pricing)
    cap=max(max(max(row[0],row[5]) for row in v['rows']) for v in obs.values())
    report={}
    for arm in ARMS:
        m=prices.get(arm);c=chart(pde,p,m,cap) if m is not None else None
        gd=pooled({d:observation(v['rows'],m,c) for d,v in obs.items()})
        gt={k:torch.from_numpy(v.copy()) for k,v in gd.items()}
        original=np.array(frozen[arm]['param']);best=objective(original,gd)[0]
        def solve_numpy():
            q,_=weighted_fit(gd,gd['weights'],(0.,np.inf));return q,None
        funcs=dict(numpy_schur=solve_numpy,torch_schur=lambda:closed_torch(gt),torch_autograd=lambda:lbfgs(gt))
        times={k:[] for k in funcs};cost={}
        for rep in range(11):
            keys=list(funcs)
            for name in keys[rep%3:]+keys[:rep%3]:
                s=perf_counter_ns();q,evals=funcs[name]();dt=(perf_counter_ns()-s)*1e-6
                loss=objective(q,gd)[0];err=abs(loss-best)
                if err>1e-8:raise AssertionError(('unequal attained NLL',arm,name,err))
                if rep>=2:times[name].append(dt)
                cost[name]=dict(objective_abs_error=err,params_max_error=float(abs(q-original).max()),evals=evals)
        for name in funcs:
            cost[name].update(median_ms=float(np.median(times[name])),
                              quartiles_ms=np.quantile(times[name],[.25,.75]).tolist(),raw_ms=times[name])
        report[arm]=cost
    cpu='unknown'
    for line in Path('/proc/cpuinfo').read_text().splitlines():
        if line.startswith('model name'):cpu=line.split(':',1)[1].strip();break
    env=dict(cpu=cpu,os=platform.platform(),python=platform.python_version(),torch=torch.__version__,numpy=np.__version__,
             torch_cpu_threads=torch.get_num_threads(),affinity_cpu_count=len(os.sched_getaffinity(0)))
    a.output.write_text(json.dumps(dict(environment=env,arms=report),separators=(',',':'),allow_nan=False)+'\n')


if __name__=='__main__':main()
