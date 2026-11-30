"""Fit each cell from original donor traces, and lock all weights before opening external voltages."""
import argparse
import json
import os
import time
from pathlib import Path

for env in ('OPENBLAS_NUM_THREADS','OMP_NUM_THREADS','MKL_NUM_THREADS'):
    os.environ[env]='1'
import numpy as np
from scipy.optimize import minimize, minimize_scalar
from model import ARMS, TAUS, ROOT, Native, filter_design, read_data, sha

# a, epsilon, eta, input gain per 100 pA, resting pressure, mV per unit, model time per 5 ms
LO=np.array([.02,.03,.05,.02,-2., .25,.015]); HI=np.array([2.2,1.,4.,2.5,-.03,32.,.6])
STARTS=[(.65,.20,.55,.36,-.65,10.,.15),(1.35,.30,1.20,.32,-.28,12.,.17),(1.80,.12,.3,.65,-1.1,6.,.30)]

def write(path,v):
    tmp=path.with_suffix('.tmp');tmp.write_text(json.dumps(v,indent=2,allow_nan=False)+'\n');tmp.replace(path)

def coordinates(q):
    # Optimization in log magnitudes. Resting pressure has a fixed negative sign.
    p=np.exp(q);p[4]*=-1;return p

def cell(arm,slot):
    out=ROOT/'working'/f'{arm}-{slot}.json'
    if out.exists():return
    train=read_data('train'); dev=read_data('dev'); kernel=Native(); t=time.perf_counter(); levels=[]
    start=np.array(STARTS[slot]);lower=np.minimum(np.log(abs(LO)),np.log(abs(HI))); upper=np.maximum(np.log(abs(LO)),np.log(abs(HI)))
    def error(q):
        p=coordinates(q);v,g,_,_=kernel.compute(train,arm,p,gradient=True);levels.append(v)
        return v,g*p
    ans=minimize(error,np.log(abs(start)),method='L-BFGS-B',jac=True,bounds=list(zip(lower,upper)),
                 options=dict(maxiter=120,maxls=30,ftol=1e-10,gtol=1e-6,maxcor=10))
    q=coordinates(ans.x);v=kernel.compute(dev,arm,q)[0];cost=time.perf_counter()-t
    write(out,dict(arm=arm,slot=slot,params=q.tolist(),train_loss=ans.fun,dev_loss=v,elapsed=cost,
                   success=bool(ans.success),message=str(ans.message),iterations=ans.nit,evaluations=ans.nfev,train_evaluations=levels))
    print(arm,slot,ans.nit,ans.nfev,ans.fun,v,cost,flush=True)

def fixed():
    out=ROOT/'working/controls.json';t=time.perf_counter();train=read_data('train');dev=read_data('dev')
    def solve(x):
        wx=x*train.weights[:,None]
        return np.linalg.lstsq(wx.T@x,wx.T@train.response,rcond=1e-12)[0]
    def rc(logtau,ret=False):
        x=filter_design(train,[np.exp(logtau)]);b=solve(x);v=float(train.weights@((x@b-train.response)**2))
        return (b,v) if ret else v
    ans=minimize_scalar(rc,bounds=(np.log(1),np.log(2000)),method='bounded', options={'xatol':1e-7})
    b,v=rc(ans.x,True);tau=float(np.exp(ans.x));dv=filter_design(dev,[tau])@b
    result={'rc':dict(tau=[tau],coeff=b.tolist(),train_loss=v,dev_loss=float(dev.weights@((dv-dev.response)**2)))}
    x=filter_design(train,TAUS);b=solve(x);y=x@b;dv=filter_design(dev,TAUS)@b
    result['history']=dict(tau=TAUS.tolist(),coeff=b.tolist(),train_loss=float(train.weights@((y-train.response)**2)),dev_loss=float(dev.weights@((dv-dev.response)**2)))
    result['elapsed']=time.perf_counter()-t;write(out,result)

def seal():
    rows={}
    for arm in ARMS:
        opts=[json.loads((ROOT/'working'/f'{arm}-{j}.json').read_text()) for j in range(len(STARTS))]
        selected=min(range(len(opts)),key=lambda i:opts[i]['dev_loss']);rows[arm]=dict(slot=selected,params=opts[selected]['params'],options=opts)
    sources=['PROTOCOL.zh.md','voltage.cpp','model.py','train.py','evaluate.py','acquire.py','prepare_table.py','prices.json','prices.npz','development-sources.json']
    write(ROOT/'seal.json',dict(bound_files={n:sha(ROOT/n) for n in sources},physical=rows,
        controls=json.loads((ROOT/'working/controls.json').read_text()),train_steps_per_bin=2,lower_bounds=LO.tolist(),upper_bounds=HI.tolist(),fixed_starts=STARTS))

if __name__=='__main__':
    cli=argparse.ArgumentParser();cli.add_argument('mode',choices=(*ARMS,'fixed','seal'));cli.add_argument('slot',type=int,nargs='?');args=cli.parse_args()
    if args.mode=='fixed':fixed()
    elif args.mode=='seal':seal()
    else:cell(args.mode,args.slot)
