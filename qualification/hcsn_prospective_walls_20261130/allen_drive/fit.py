"""Fit current-dependent equilibria to measured voltage and differentiable upward-crossing counts."""
import argparse
import ctypes
import json
import os
from pathlib import Path
import subprocess
import sys
import time

for name in ('OPENBLAS_NUM_THREADS','OMP_NUM_THREADS','MKL_NUM_THREADS'):
    os.environ[name]='1'
import numpy as np
from scipy.optimize import minimize
ROOT=Path(__file__).resolve().parent
OLD=ROOT.parent/'allen_voltage';sys.path.insert(0,str(OLD))
from model import Dataset, Native, read_data, sha

ARMS=('full','generic','off_put','fast_only')
NATIVE_ARM={'full':0,'generic':2,'off_put':1,'fast_only':0}
# a, eps, eta, current gain, equilibrium pressure, mV scale, time increment in 5ms, slow drive per 100pA
LO=np.array([.03,.03,.05,.02,-1.8,.25,.03,.01]);HI=np.array([2.5,1.2,2.5,2.5,-.02,32.,1.2,2.5])
STARTS=[[.9,.15,.35,.4,-.22,10.,.25,.16],[1.4,.30,.25,.35,-.35,10.,.25,.5],
        [1.80,.20,.60,.4,-.50,8.,.45,.9],[2.05,.30,1.25,.45,-.78,6.,.48,.64]]


def write(path,obj):
    tmp=path.with_suffix('.tmp');tmp.write_text(json.dumps(obj,indent=2,allow_nan=False)+'\n');tmp.replace(path)


class Weights:
    def __init__(self,d):
        self.data=d;self.bins=np.zeros_like(d.response);self.windows=np.zeros_like(d.response)
        groups={r[0] for r in d.sweeps}; n=len(groups)
        for donor in groups:
            spans=[(a,b) for (a,b),r in zip(zip(d.edges[:-1],d.edges[1:]),d.sweeps) if r[0]==donor]
            nbin=sum(max(0,b-a-10) for a,b in spans);nwin=sum(max(0,(b-a-10)//40) for a,b in spans)
            for a,b in spans:
                self.bins[a+10:b]=1/(n*nbin)
                self.windows[a+10:b-39:40]=1/(n*nwin)


class Kernel:
    def __init__(self):
        lib=ROOT/'working/libdrive.so'
        if not lib.exists() or lib.stat().st_mtime<max((ROOT/'drive.cpp').stat().st_mtime,(OLD/'voltage.cpp').stat().st_mtime):
            subprocess.run(['c++','-std=c++17','-shared','-fPIC','-O3',str(ROOT/'drive.cpp'),'-o',str(lib)],check=True)
        native=Native();self.e,self.s,self.gamma=native.e,native.s,native.gamma
        self.f=ctypes.CDLL(str(lib)).run_drive
        n=ctypes.c_int; a=np.ctypeslib.ndpointer(np.float64,1,flags='C_CONTIGUOUS');i=np.ctypeslib.ndpointer(np.int32,1,flags='C_CONTIGUOUS')
        self.f.argtypes=[n,n,n,i,a,a,i,a,a,a,n,a,a,ctypes.c_double,a,n,a,a,a,a];self.f.restype=ctypes.c_double

    def apply(self,panel,arm,params,sub=2,reverse=False):
        d=panel.data;v=np.empty_like(d.response);u=np.empty_like(v);g=np.zeros(8);parts=np.zeros(3)
        p=np.array(params,dtype=float)
        if arm=='fast_only':p[7]=0.
        loss=self.f(NATIVE_ARM[arm],sub,len(d.edges)-1,d.edges,d.current,d.response,d.spikes,d.weights,panel.bins,panel.windows,
                    len(self.e),self.e,self.s,self.gamma,p,int(reverse),g,v,u,parts)
        if arm=='fast_only':g[7]=0.
        return loss,g,v,u,parts


def hard_counts(d,u,rest):
    individual={}
    for a,b,rec in zip(d.edges[:-1],d.edges[1:],d.sweeps):
        predictions=(np.r_[rest,u[a:b-1]]<0)&(u[a:b]>=0)
        count=(b-a-10)//40;side=slice(10,10+40*count)
        error=predictions[side].reshape(-1,40).sum(1)-d.spikes[a:b][side].reshape(-1,40).sum(1)
        group=individual.setdefault(rec[0],[0.,0]);group[0]+=float(error@error);group[1]+=len(error)
    rows={k:float(np.sqrt(s/n)) for k,(s,n) in individual.items()}
    return float(np.mean(list(rows.values()))),rows


def params(q):
    p=np.exp(q);p[4]*=-1.;return p


def fit(arm,which):
    path=ROOT/'working'/f'{arm}-{which}.json'
    if path.exists():return
    train=Weights(read_data('train'));dev=Weights(read_data('dev'));k=Kernel();level=[];bad_steps=0;t=time.perf_counter()
    start=np.array(STARTS[which]);lower=np.minimum(np.log(abs(LO)),np.log(abs(HI)));upper=np.maximum(np.log(abs(LO)),np.log(abs(HI)))
    def loss(q):
        nonlocal bad_steps
        p=params(q);f,g,_,_,parts=k.apply(train,arm,p,reverse=True)
        if not np.isfinite(f) or not np.isfinite(g).all():
            bad_steps+=1;return 1e50+float(q@q),2*q
        level.append([float(f),*parts.tolist()]);return f,g*p
    ans=minimize(loss,np.log(abs(start)),jac=True,method='L-BFGS-B',bounds=list(zip(lower,upper)),
                 options={'maxiter':140,'maxls':35,'ftol':1e-10,'gtol':2e-6})
    p=params(ans.x);dev_loss,_,v,u,parts=k.apply(dev,arm,p);cd,_=hard_counts(dev.data,u,p[4]);voltage=float(dev.data.weights@((v-dev.data.response)**2))
    d=dict(arm=arm,slot=which,params=p.tolist(),effective_slow_drive=0. if arm=='fast_only' else p[7],
           initial=start.tolist(),iterations=ans.nit,evaluations=ans.nfev,numerical_rejections=bad_steps,
           success=bool(ans.success),reason=str(ans.message),elapsed=time.perf_counter()-t,final_train=ans.fun,
           train_trace=level,dev_soft=dev_loss,dev_components=parts.tolist(),dev_count_rmse=cd,dev_voltage_mse=voltage)
    write(path,d);print(arm,which,cd,voltage,ans.nit,ans.nfev,bad_steps,d['elapsed'],flush=True)


def fixed_rates():
    d=read_data('train');counts={}
    for a,b,row in zip(d.edges[:-1],d.edges[1:],d.sweeps):
        n=(b-a-10)//40;cs=d.spikes[a+10:a+10+40*n].sum();v=counts.setdefault((row[0],row[3]),[0,0]);v[0]+=int(cs);v[1]+=n
    return {kind:float(np.mean([cs/n for (donor,k),(cs,n) in counts.items() if kind==k])) for kind in sorted({r[3] for r in d.sweeps})}


def seal():
    result={}
    for arm in ARMS:
        rows=[json.loads((ROOT/'working'/f'{arm}-{i}.json').read_text()) for i in range(len(STARTS))]
        idx=min(range(len(rows)),key=lambda i:(rows[i]['dev_count_rmse'],rows[i]['dev_voltage_mse'],i));result[arm]=dict(selected=idx,params=rows[idx]['params'],candidates=rows)
    src=['fit.py','drive.cpp','evaluate.py','acquire_external.py','check_gradient.py','gradient.json','../allen_voltage/acquire.py','PROTOCOL.zh.md','../allen_voltage/voltage.cpp','../allen_voltage/model.py','../allen_voltage/seal.json','../allen_voltage/prices.npz']
    write(ROOT/'seal.json',dict(training_sources={f:sha(ROOT/f) for f in src},arms=result,constant_by_stimulus=fixed_rates(),lower=LO.tolist(),upper=HI.tolist(),starts=STARTS,train_sub=2))

if __name__=='__main__':
    cli=argparse.ArgumentParser();cli.add_argument('arm',choices=(*ARMS,'seal'));cli.add_argument('slot',nargs='?',type=int);a=cli.parse_args()
    if a.arm=='seal':seal()
    else:fit(a.arm,a.slot)
