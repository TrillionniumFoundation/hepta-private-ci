"""One cold fit on sequential arrivals, with one prespecified head solver."""
import argparse
import json
from pathlib import Path
import random
import subprocess
import time

import numpy as np
from scipy.optimize import minimize
import torch
from libras import HERE, constants, mass, metrics, packet, sender_write, split_rows
from pebble import load as load_pebble


def fit_method(method,G,R,previous):
    if method=="direct":
        return torch.linalg.solve(G,R),{"iterations":1,"calls":1,"status":"direct"}
    scale=G.diag().sqrt()
    G0=G/scale[:,None]/scale[None,:]; R0=R/scale[:,None]
    dim=R.shape
    if method=="analytic_lbfgs":
        A,B=G0.numpy(),R0.numpy()
        def objective(flat):
            w=flat.reshape(dim)
            aw=A@w
            return float(np.sum(w*(aw-2*B))), (2*(aw-B)).ravel()
    elif method=="autograd_lbfgs":
        def objective(flat):
            w=torch.from_numpy(flat).reshape(dim).requires_grad_(True)
            value=(w*(G0@w-2*R0)).sum()
            (grad,)=torch.autograd.grad(value,w)
            return value.detach().item(),grad.detach().numpy().ravel()
    else: raise ValueError(method)
    solved=minimize(objective,(scale[:,None]*previous).numpy().ravel(),jac=True,method="L-BFGS-B",
                    options=dict(maxiter=400,maxcor=25,gtol=1e-9,ftol=1e-15,maxls=50))
    fitted=torch.from_numpy(solved.x).reshape(dim)/scale[:,None]
    return fitted,{"iterations":int(solved.nit),"calls":int(solved.nfev),"status":str(solved.message)}


def run(data,dataset,seed,method):
    if dataset=="libras":
        (x,y,_),(xt,yt),_=split_rows(data/"libras.csv")
        size=3
    else:
        (x,y,_),_=load_pebble(data,"TRAIN")
        (xt,yt,_),_=load_pebble(data,"TEST")
        size=2
    js="console.log(JSON.stringify(require(process.argv[1]).receiver('physical')))"
    f=torch.tensor(json.loads(subprocess.check_output(["node","-e",js,str(HERE.parent/"bit_channel"/"study.cjs")])),dtype=torch.float64)
    bits,ix,reg=constants(x,f)
    w=packet.initial_sender(x.shape[-1],seed,x)
    k=y.shape[1]; order=list(range(k));random.Random(41000+seed).shuffle(order)
    C=x.new_zeros(64,k);prev=x.new_zeros(f.shape[1],k)
    results=[]
    for start in range(0,k,size):
        cohort=order[start:start+size];seen=order[:start+size]
        train=torch.isin(y.argmax(1),torch.tensor(cohort));test=torch.isin(yt.argmax(1),torch.tensor(seen))
        with torch.no_grad():
            tick=time.perf_counter()
            w=sender_write(x[train],y[train],w,f,bits,ix,reg)
            C+=mass(x[train],w,bits).T@y[train]
            freq=C/C.sum()
            G=f.T@(freq.sum(1,keepdim=True)*f)+reg
            R=f.T@freq
            sender_and_stats=time.perf_counter()-tick
        tick=time.perf_counter()
        h,info=fit_method(method,G,R,prev)
        head_seconds=time.perf_counter()-tick
        prev=h.detach()
        held=mass(xt[test],w,bits).T @ yt[test]
        # The raw 64-word scores let the parent verify actual prediction identity.
        results.append({"status":info,"train":metrics(C,f,h),"held":metrics(held,f,h),
                        "head_seconds":head_seconds,"sender_and_stats_seconds":sender_and_stats,
                        "word_scores":(f@h).tolist()})
    return results


def main():
    p=argparse.ArgumentParser();p.add_argument("data",type=Path);p.add_argument("dataset",choices=("libras","pebble"))
    p.add_argument("seed",type=int);p.add_argument("method",choices=("direct","analytic_lbfgs","autograd_lbfgs"))
    p.add_argument("out",type=Path);args=p.parse_args()
    torch.set_num_threads(1);torch.set_num_interop_threads(1);torch.use_deterministic_algorithms(True)
    stages=run(args.data,args.dataset,args.seed,args.method)
    args.out.write_text(json.dumps(stages,separators=(",",":"),allow_nan=False))


if __name__=="__main__":
    main()
