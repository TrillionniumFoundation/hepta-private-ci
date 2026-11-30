"""Forward analytic word-law derivatives cached once per arriving class."""
import argparse
import json
import math
from pathlib import Path
import random
import subprocess
import numpy as np
import torch
from libras import HERE,classes_only,constants,fit,mass,metrics,packet,sender_write,simplex,split_rows
from pebble import load


def old_tensors(x,w,bits):
    """Accumulate counts, first partials and second partials by product rule."""
    n,steps,d=x.shape;D=d+1
    row=torch.cat((x,torch.ones_like(x[...,:1])),-1)
    prev=x.new_zeros(n);prev_d=x.new_zeros(n,D);prev_H=x.new_zeros(n,D,D)
    val=x.new_ones(n,64);grad=x.new_zeros(n,64,D);hess=x.new_zeros(n,64,D,D)
    for t in range(steps):
        u=row[:,t]@w+.5*prev
        du=row[:,t]+.5*prev_d; h_u=.5*prev_H
        a=u.tanh();den=1+packet.GAIN*a
        prev=torch.log1p(packet.GAIN*a)
        fp=packet.GAIN*(1-a.square())/den
        fpp=-2*a*fp-fp.square()
        prev_d=fp[:,None]*du
        prev_H=fp[:,None,None]*h_u+fpp[:,None,None]*du[:,:,None]*du[:,None,:]
        p=(prev-packet.LO)/packet.SPAN
        sign=(bits[:,t].to(x.dtype)*2-1)[None]
        g=torch.where(bits[:,t],p[:,None],1-p[:,None])
        dg=sign[:,:,None]*prev_d[:,None]/packet.SPAN
        hg=sign[:,:,None,None]*prev_H[:,None]/packet.SPAN
        prod=grad[:,:,:,None]*dg[:,:,None,:]
        hess=hess*g[:,:,None,None]+val[:,:,None,None]*hg+prod+prod.transpose(-2,-1)
        grad=grad*g[:,:,None]+val[:,:,None]*dg
        val=val*g
    return val.sum(0),grad.sum(0),hess.sum(0)


def corrected(cache,delta,order):
    c,j,h=cache
    v=c+j@delta
    if order==2:v=v+.5*(h@delta*delta).sum(-1)
    return v


def deriv_check(x,w,bits):
    f=lambda param:mass(x[:1],param,bits).sum(0)
    direct=torch.func.jacfwd(f)(w)
    hessian=torch.func.jacfwd(torch.func.jacfwd(f))(w)
    c,j,h=old_tensors(x[:1],w,bits)
    assert (h-hessian).abs().max()<1e-10 and (j-direct).abs().max()<1e-10
    assert (c-f(w)).abs().max()<1e-13
    return {"first_max_error":float((j-direct).abs().max()),"second_max_error":float((h-hessian).abs().max())}


@torch.no_grad()
def trial(seed,train,test,k,f):
    x,y,keys=train;xt,yt=test;labels=y.argmax(1)
    bits,idx,reg=constants(x,f);V=y.shape[1];D=x.shape[-1]+1
    order=list(range(V));random.Random(41000+seed).shuffle(order)
    w=packet.initial_sender(x.shape[-1],seed,x)
    check=deriv_check(x,w,bits)
    memory={};refs={};stages=[];local=[]
    for start in range(0,V,k):
        group=order[start:start+k];seen=order[:start+k];old=order[:start]
        inc=torch.isin(labels,torch.tensor(group))
        w=sender_write(x[inc],y[inc],w,f,bits,idx,reg)
        for c in group:
            mark=labels==c; cnt=old_tensors(x[mark],w,bits)
            raw=mass(x[mark],w,bits).sum(0)
            assert float((cnt[0]-raw).abs().max())<1e-12
            keys_here={}
            for i in np.flatnonzero(mark.numpy()):keys_here.setdefault(keys[i],int(i))
            anchors=[keys_here[q] for q in sorted(keys_here)[:2]]
            memory[c]=(w.clone(),cnt,int(mark.sum()))
            refs[c]=anchors,mass(x[anchors],w,bits)
        counts={a:x.new_zeros(64,V) for a in ("stale","linear","quadratic","anchors","oracle")}
        for c in seen:
            at,cache,n=memory[c];delta=w-at
            C,J,H=cache
            counts["stale"][:,c]=C
            counts["linear"][:,c]=simplex(corrected(cache,delta,1),n)
            counts["quadratic"][:,c]=simplex(corrected(cache,delta,2),n)
            anchors,base=refs[c]
            counts["anchors"][:,c]=simplex(C+n*(mass(x[anchors],w,bits)-base).mean(0),n)
            mark=labels==c
            counts["oracle"][:,c]=mass(x[mark],w,bits).sum(0)
            if c in old and delta.norm()>1e-10:
                tests=[]
                for power in range(7):
                    d=delta/2**power
                    true=mass(x[mark],at+d,bits).sum(0)
                    tests.append({"fraction":2.**-power,
                        "linear_L1":float((corrected(cache,d,1)-true).abs().sum()/n),
                        "quadratic_L1":float((corrected(cache,d,2)-true).abs().sum()/n)})
                local.append({"stage":start//k+1,"class":int(c),"delta_norm":float(delta.norm()),"raw_expansion":tests})
        truth=counts["oracle"];hs,g=fit(truth,f,reg)
        ht=torch.isin(yt.argmax(1),torch.tensor(seen))
        held=mass(xt[ht],w,bits).T@yt[ht]
        arms={}
        for a,s in counts.items():
            hat,_=fit(s,f,reg);diff=hat-hs
            arms[a]={"current_train_excess":float((diff*(g@diff)).sum()),"count_l1_per_row":float((s-truth).abs().sum()/truth.sum()),
                     "old":metrics(classes_only(held,old),f,hat) if old else None,"new":metrics(classes_only(held,group),f,hat),
                     "seen":metrics(held,f,hat)}
        stages.append({"stage":start//k+1,"arms":arms})
    return {"seed":seed,"ad_check":check,"stages":stages,"local_errors":local,
            "cache_numbers_per_old_class":{"stale_word_count":64,"linear_with_sender":64*(1+D)+D,
            "quadratic_with_sender_and_packed_hessian":64*(1+D+D*(D+1)//2)+D}}


def main():
    p=argparse.ArgumentParser();p.add_argument("root",type=Path);p.add_argument("out",type=Path);a=p.parse_args()
    torch.set_num_threads(1);torch.set_num_interop_threads(1)
    js="console.log(JSON.stringify(require(process.argv[1]).receiver('physical')))"
    f=torch.tensor(json.loads(subprocess.check_output(["node","-e",js,str(HERE.parent/"bit_channel"/"study.cjs")])),dtype=torch.float64)
    tr,te,_=split_rows(a.root/"libras.csv")
    result={"libras":[trial(seed,tr,te,3,f) for seed in (17,41,73)]}
    tr,_=load(a.root,"TRAIN");te,_=load(a.root,"TEST")
    result["pebble"]=[trial(seed,tr,te[:2],2,f) for seed in (17,41,73)]
    a.out.write_text(json.dumps(result,sort_keys=True,indent=2,allow_nan=False)+"\n")

if __name__=="__main__":main()
