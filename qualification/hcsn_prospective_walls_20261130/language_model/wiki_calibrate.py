"""Train-only concentration/prior calibration of the original four written language layers."""
import argparse
import json
import math
from pathlib import Path
import time
if __name__=="__main__":
    from wiki_slots import lease
    _lease=lease("supplement",1)
import numpy as np
from scipy.optimize import minimize
import torch
from torch.nn import functional as F
from lm import metrics,stream_ids,table_tensor
from frozen import lda_head
from wiki_model import Big,D,T,V
from wiki_train import corpus,panel


def scalar_fit(chunks,logpri):
    logpri=np.asarray(logpri,dtype=np.float64)
    def objective(theta):
        a,b=theta;loss=0.;grad=np.zeros(2);n=0
        for features,labels in chunks:
            z=features.astype(np.float64)
            scores=a*z+b*logpri
            high=scores.max(1);den=np.exp(scores-high[:,None]);sums=den.sum(1)
            p=den/sums[:,None];ix=np.arange(len(labels))
            loss+=float((high+np.log(sums)-scores[ix,labels]).sum());n+=len(labels)
            grad[0]+=(p*z).sum()-z[ix,labels].sum()
            grad[1]+=(p*logpri).sum()-logpri[labels].sum()
        return loss/n+1e-8*float(theta@theta),grad/n+2e-8*theta
    r=minimize(objective,np.array([1.,0.]),jac=True,method="L-BFGS-B",bounds=[(0.,8.),(0.,8.)],
               options={"maxiter":100,"ftol":1e-13,"gtol":1e-8,"maxls":30})
    return r.x,{"success":bool(r.success),"calls":int(r.nfev),"iterations":int(r.nit),"status":str(r.message),
                 "calibration_cross_entropy":float(r.fun-1e-8*float(r.x@r.x)),"gradient":r.jac.tolist()}


@torch.no_grad()
def eval_heads(model,rows,heads):
    losses={a:[] for a in heads};hits={a:[] for a in heads}
    for row in rows.split(32):
        x=row.long();z=model.features(x[:,:-1]);y=x[:,1:]
        for a,(w,b) in heads.items():
            scores=F.linear(z,w,b)
            ll=F.cross_entropy(scores.flatten(0,1),y.reshape(-1),reduction="none").view(-1,T)
            losses[a].append(ll);hits[a].append(scores.argmax(-1)==y)
    return {a:metrics(torch.cat(losses[a]),torch.cat(hits[a])) for a in heads}


@torch.no_grad()
def run(folder,table,path):
    (rows,val,test),src=corpus(folder)
    ck=torch.load(path,map_location="cpu",weights_only=True)
    assert ck["arm"]=="hybrid" and ck["updates"]==2048
    seed=ck["seed"];m=Big("hybrid",table);m.load_state_dict(ck["state"]);m.eval()
    # Save old head strictly for scoring the original comparator.
    old=m.head.weight.detach().clone(),m.head.bias.detach().clone()
    gen=stream_ids(len(rows),16,seed)
    for _ in range(1639):next(gen)
    n=torch.zeros(V,dtype=torch.float64);s=torch.zeros(V,D,dtype=torch.float64)
    ss=torch.zeros(D,D,dtype=torch.float64);start=time.perf_counter()
    for _ in range(345):
        x=rows[next(gen)].long();y=x[:,1:].reshape(-1)
        h=m.features(x[:,:-1]).flatten(0,1).double()
        n+=y.bincount(minlength=V);s.index_add_(0,y,h);ss.addmm_(h.T,h)
    lda_head(m.head,n,s,ss);time_lda=time.perf_counter()-start
    pi=(n+1)/(n.sum()+len(n));prior=pi.log().float()
    chunks=[];start=time.perf_counter()
    for _ in range(64):
        x=rows[next(gen)].long();y=x[:,1:].reshape(-1)
        z=m(x[:,:-1]).flatten(0,1).contiguous()
        chunks.append((z.numpy(),y.numpy()))
    score_time=time.perf_counter()-start;start=time.perf_counter()
    (a,b),info=scalar_fit(chunks,prior.numpy());solver=time.perf_counter()-start;del chunks
    W,bias=m.head.weight.detach().clone(),m.head.bias.detach().clone()
    choices={"original_409":old,"lda_345":(W,bias),"prior_only":(torch.zeros_like(W),prior),
             "calibrated":(float(a)*W,float(a)*bias+float(b)*prior)}
    return {"seed":seed,"total_unique_train_targets":2097152,"verified_stage_counts":[410,410,410,409,345,64],
            "last_stage_times":{"lda":time_lda,"calibration_forward":score_time,"scalar_fit":solver},
            "a":float(a),"b":float(b),"solver":info,"observed_byte_classes":int((n>0).sum()),
            "validation":eval_heads(m,panel(val),choices),"test":eval_heads(m,panel(test),choices)}


if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("folder",type=Path);p.add_argument("table",type=Path)
    p.add_argument("weights",type=Path);p.add_argument("out",type=Path);a=p.parse_args()
    torch.set_num_threads(1);torch.set_num_interop_threads(1)
    a.out.write_text(json.dumps(run(a.folder,table_tensor(json.loads(a.table.read_text())),a.weights),
                                separators=(",",":"),allow_nan=False)+"\n")
