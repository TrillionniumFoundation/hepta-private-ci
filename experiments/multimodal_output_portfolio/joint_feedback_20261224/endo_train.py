"""Fit all sixteen causal policies. The evaluation cache is not opened in this process."""
import time
import torch
import numpy as np
from endo_data import sample,account,verify,compare,digest,write,require
from endo_control import Controller,STEPS,SEED,cases
from downside import verify_native


class Adam:
    def __init__(self,net):
        self.net=net
        self.m={k:torch.zeros_like(p) for k,p in net.named_parameters()}
        self.v={k:torch.zeros_like(p) for k,p in net.named_parameters()}

    @torch.no_grad()
    def step(self,t):
        for k,p in self.net.named_parameters():
            lr=.01 if k.startswith('head.') else .001
            g=p.grad
            require(g is not None and bool(torch.isfinite(g).all()),'gradient')
            self.m[k].mul_(.9).add_(g,alpha=.1)
            self.v[k].mul_(.999).addcmul_(g,g,value=.001)
            # Ascend the specified utility.
            p.addcdiv_(self.m[k]/(1.-.9**t),(self.v[k]/(1.-.999**t)).sqrt()+1.e-8,value=lr)
        self.net.clamp()


def change(net,before):
    counts={}
    for k,v in net.state_dict().items():
        counts[k]=int((before[k]!=v).sum())
    require(sum(v.numel() for v in before.values())==12474,'trainable')
    return counts


def train(args,src,frozen,inputs,root,old,path,exe,build,dest,out):
    t0=time.perf_counter()
    ctx,bundle,ref,p,obs,utility=sample(args,src,frozen,inputs,root,old,path,True)
    dest.mkdir(mode=0o700)
    log=[]
    fits={}
    worst=np.zeros(3)
    for name,(body,risk,objective,source) in cases():
        action=source=='action'
        net=Controller(bundle,ref,body)
        theta={k:v.clone() for k,v in net.state_dict().items()}
        optimizer=Adam(net)
        history={}
        updates=0.
        for t in range(STEPS[-1]+1):
            net.zero_grad(set_to_none=True)
            start=time.perf_counter()
            a,b,_,_,_=net(*obs,action)
            cap=account(a,b)
            value,quality,u,vec,imp=utility.score(a,b,risk,objective)
            require(bool(torch.isfinite(value)),'loss')
            value.backward()
            middle=time.perf_counter()
            if t in STEPS:
                worst=np.maximum(worst,utility.audit(u,log))
                target=dest/f'{name}_{t}.pt'
                with target.open('xb') as f:
                    torch.save(net.state_dict(),f)
                row=dict(file=digest(target),objective=float(value.detach()),
                    raw=vec.detach().tolist(),relative=imp.detach().tolist(),peak=float(cap.max()),
                    ce=float(utility.combine(u,'fixed').detach()),changes=change(net,theta),
                    grad={k:float(v.grad.norm()) for k,v in net.named_parameters()},
                    diagnostics=verify(net,obs,action))
                if body=='phase' and t in (0,STEPS[-1]):
                    row['independent']=compare(net,obs,action,4)
                history[t]=row
            if t<STEPS[-1]:
                stamp=time.perf_counter()
                optimizer.step(t+1)
                updates+=middle-start+time.perf_counter()-stamp
        fits[name]=dict(history=history,seconds=updates)
        print(name,round(updates,3),history[STEPS[-1]]['objective'],flush=True)
    ctx.check()
    native=verify_native(exe,build,log)
    write(out,dict(frozen=digest(frozen),inputs=digest(inputs),anchor=digest(old),
          build=digest(build),seed=SEED,steps=STEPS,models=fits,native=native,
          check=worst.tolist(),elapsed=time.perf_counter()-t0))
