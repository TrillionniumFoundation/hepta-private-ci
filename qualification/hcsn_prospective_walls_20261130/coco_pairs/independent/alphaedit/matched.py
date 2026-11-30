"""Cold, matched projected readout editing by direct solve or autograd."""
import argparse
import json
import os
import time
from time import perf_counter
import numpy as np
import torch
from study import HERE, SEEDS, basis, digest, load_inputs


def objective(D,z,r,history):
    return .5*((D@z-r).square().sum()+D.square().sum()+(D@history.T).square().sum())


def bp(z,r,history,conjugate):
    D=torch.zeros((len(r),len(z)),dtype=torch.float64,requires_grad=True)
    initial=None;prev=None;direction=None
    for j in range(512):
        value=objective(D,z,r,history)
        value.backward()
        with torch.no_grad():
            g=D.grad.clone();g2=(g*g).sum()
            if initial is None:initial=g2.item()
            if g2.item()<=initial*1e-18 or g2.item()==0.:
                return D.detach(),j+1,float(g2.item()/max(initial,1e-300))**.5
            direction=-g if not conjugate or prev is None else -g+(g2/prev)*direction
            curvature=direction.square().sum()+(direction@z).square().sum()+(direction@history.T).square().sum()
            alpha=-(g*direction).sum()/curvature
            D.add_(alpha*direction);D.grad.zero_();prev=g2
    raise RuntimeError('failed predeclared gradient threshold')


def run(seed,method):
    with torch.no_grad():
        ctx=load_inputs(seed,True);layer=ctx['model'].img.readout
        keys=ctx['keys'][2048:];target=ctx['base_raw'].norm(dim=1,keepdim=True)*ctx['text']
        scale=ctx['scale'];U=torch.from_numpy(basis(ctx['train'][ctx['piv'][:8]]/scale,32)[0])
        proj=keys.double()@U/scale
    tic=perf_counter();samples=[]
    for j,z in enumerate(proj):
        with torch.no_grad():r=(target[j]-layer(keys[j:j+1])[0]).double()
        history=proj[:j]
        if method=='direct':
            C=torch.eye(len(z),dtype=torch.float64)+history.T@history+torch.outer(z,z)
            d=torch.linalg.solve(C,z)
            D=r[:,None]*d
            cnt=0;error=0.
        else:
            D,cnt,error=bp(z,r,history,method=='conjugate')
        with torch.no_grad():
            layer.weight.copy_(layer.weight.double()+D@U.T/scale)
        samples.append((D,z,r,history,cnt,error))
    solve_s=perf_counter()-tic
    path=HERE/f'clock-{method}-{seed}.npz';np.savez_compressed(path,weight=layer.weight.detach().numpy())
    ticks=int(open('/proc/self/stat').read().rsplit(')',1)[1].split()[19])
    cold=time.clock_gettime(time.CLOCK_BOOTTIME)-ticks/os.sysconf('SC_CLK_TCK')
    gaps=[]
    for D,z,r,h,n,e in samples:
        C=torch.eye(len(z),dtype=torch.float64)+h.T@h+torch.outer(z,z)
        reference=r[:,None]*torch.linalg.solve(C,z)
        gaps.append(abs((objective(D,z,r,h)-objective(reference,z,r,h)).item()))
    res=dict(method=method,seed=seed,gradient_evaluations=[v[-2] for v in samples],relative_gradient=[v[-1] for v in samples],
             objective_gap=gaps,solve_and_apply_s=solve_s,cold_to_saved_s=cold,load_s=ctx['load_s'],bank_s=ctx['bank_s'],
             saved_sha=digest(path),original_cold_bp_train_seconds=ctx['seal']['cold_process_to_seal_seconds'])
    (HERE/f'clock-{method}-{seed}.json').write_text(json.dumps(res,indent=2,allow_nan=False)+'\n')
    print(method,seed,cold,solve_s,flush=True)


if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('seed',type=int,choices=SEEDS);p.add_argument('method',choices=('direct','steepest','conjugate'))
    a=p.parse_args();torch.set_num_threads(1);run(a.seed,a.method)
