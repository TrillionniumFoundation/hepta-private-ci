"""Safeguarded Newton for the profile scale, retaining the proven physical bracket."""
import argparse
import json
from pathlib import Path
from time import perf_counter_ns
import numpy as np
import torch
from coarsened_fit import ARMS,chart,observation,pooled,objective
from full_price_force import module
from local_solver_speed import lbfgs,closed_torch


def solver(g):
    w=g['weights'];Q=g['Q'];t=g['t']
    B=Q.T@((w/t)[:,None]*Q)
    slope=-torch.linalg.solve(B[1:,1:],B[1:,0]);C=w@((Q[:,0]+Q[:,1:]@slope)**2/t)
    alive=~g['event'];wc=w[alive];c=g['c'][alive]
    low=1/C;high=(1+2*wc.sum())/C
    rho=low
    for i in range(30):
        u=rho*c;e=torch.exp(-u);den=-torch.expm1(-u)
        ratio=u*e/den
        value=C*rho-1-2*(wc@ratio)
        if abs(float(value))<2e-13:break
        # h'(u), h=u/(exp(u)-1); the series avoids cancellation at the origin.
        derivative=torch.where(u<1e-4,-.5+u/6-u**3/180,e*(den-u)/(den*den))
        d=C-2*(wc@(c*derivative))
        if float(value)<0:low=rho
        else:high=rho
        trial=rho-value/d
        rho=trial if float(low)<float(trial)<float(high) else (low+high)*.5
    else:raise ValueError('scale root not converged')
    a=torch.sqrt(rho)
    return torch.cat([a.reshape(1),a*slope]).numpy(),i+1


def main():
    ap=argparse.ArgumentParser()
    for k in ['pricing','pde-component','prices','data','reference','output']:ap.add_argument('--'+k,type=Path,required=True)
    a=ap.parse_args();torch.set_num_threads(1);torch.set_num_interop_threads(1)
    obs=json.loads(a.data.read_text());prices=json.loads(a.prices.read_text())['1']['arms'];ref=json.loads(a.reference.read_text())['fits']
    pm=module('fixed_price_newton',a.pde_component);pr=pm.reference(a.pricing)
    cap=max(max(max(row[0],row[5]) for row in d['rows']) for d in obs.values());out={}
    for name in ARMS:
        m=prices.get(name);shape=chart(pm,pr,m,cap) if m else None
        g=pooled({d:observation(v['rows'],m,shape) for d,v in obs.items()})
        gt={k:torch.from_numpy(v.copy()) for k,v in g.items()}
        base=np.array(ref[name]['param']);cost=objective(base,g)[0]
        funcs=dict(newton=solver,bisection=closed_torch,autograd=lbfgs);times={k:[] for k in funcs};stats={}
        for i in range(11):
            keys=list(funcs)
            for k in keys[i%3:]+keys[:i%3]:
                st=perf_counter_ns();q,n=funcs[k](gt);dt=(perf_counter_ns()-st)*1e-6
                if i>=2:times[k].append(dt)
                err=float(abs(objective(q,g)[0]-cost))
                assert err<1e-8
                stats[k]=dict(objective_error=err,param_error=float(abs(q-base).max()),evaluations=n)
        for k in funcs:stats[k].update(median_ms=float(np.median(times[k])),quartiles_ms=np.quantile(times[k],[.25,.75]).tolist(),raw_ms=times[k])
        out[name]=stats
    a.output.write_text(json.dumps(out,separators=(',',':'),allow_nan=False)+'\n')


if __name__=='__main__':main()
