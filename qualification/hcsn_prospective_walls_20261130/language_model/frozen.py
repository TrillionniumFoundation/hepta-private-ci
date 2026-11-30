"""Probabilistic direct and softmax-BP readouts on the same fixed HCSN features."""
import argparse
import json
from pathlib import Path
import time
import torch
from torch import nn
from torch.nn import functional as F
from lm import Model,T,causal,evaluate,split,stream_ids,table_tensor


@torch.no_grad()
def lda_head(head,n,S,S2):
    means=S/n.clamp_min(1).unsqueeze(-1)
    pooled=(S2-S.T@means)/n.sum()
    pooled=pooled+.001*torch.eye(len(pooled),dtype=pooled.dtype)
    W=torch.linalg.solve(pooled,means.T).T
    b=(n+1).log()-(n.sum()+len(n)).log()-.5*(W*means).sum(1)
    head.weight.copy_(W)
    head.bias.copy_(b)


def run(raw,table,arm,seed):
    start=time.perf_counter()
    (rows,val,test),source=split(raw)
    v=len(source["vocab"])
    torch.manual_seed(seed)
    model=Model("hepta",table,v)
    model.requires_grad_(False)
    if arm=="ce_head":
        model.head.requires_grad_(True)
        optimizer=torch.optim.AdamW(model.head.parameters(),lr=.002,weight_decay=.01,foreach=False)
    else:
        counts=torch.zeros(v,dtype=torch.float64)
        sums=torch.zeros(v,32,dtype=torch.float64)
        S2=torch.zeros(32,32,dtype=torch.float64)
    def state():
        return {k:z.detach().clone() for k,z in model.head.state_dict().items()}
    marks={};prevtime=0.;previous=None
    t0=time.perf_counter()
    for step,ids in enumerate(stream_ids(len(rows),32,seed),1):
        batch=rows[ids].long();tgt=batch[:,1:].reshape(-1)
        with torch.no_grad():h=model.features(batch[:,:-1]).flatten(0,1)
        if arm=="ce_head":
            pred=model.head(h)
            loss=F.cross_entropy(pred,tgt)
            optimizer.zero_grad(set_to_none=True);loss.backward()
            nn.utils.clip_grad_norm_(model.head.parameters(),1.)
            optimizer.step()
        else:
            vals=h.double()
            counts+=tgt.bincount(minlength=v)
            sums.index_add_(0,tgt,vals)
            S2.addmm_(vals.T,vals)
            lda_head(model.head,counts,sums,S2)
        elapsed=time.perf_counter()-t0
        if step==len(rows)//32:marks["tokens"]=state(),step,elapsed
        if elapsed<=30:
            prevtime=elapsed;previous=state()
        elif "wall" not in marks:
            marks["wall"]=previous,step-1,prevtime;previous=None
        if len(marks)==2:break
    totalfit=time.perf_counter()-t0
    results={}
    for key,(save,j,t) in marks.items():
        model.head.load_state_dict(save)
        dev=torch.device("cpu")
        results[key]={"updates":j,"train_tokens":j*32*T,"fit_seconds":t,
                      "validation":evaluate(model,val,dev),"test":evaluate(model,test,dev),
                      "causal_errors":causal(model,val,dev,v)}
    return {"arm":arm,"seed":seed,"source":source,"budgets":results,
            "total_fit_seconds":totalfit,"total_seconds":time.perf_counter()-start}


if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("raw",type=Path);p.add_argument("table",type=Path)
    p.add_argument("arm",choices=("lda","ce_head"));p.add_argument("seed",type=int);p.add_argument("out",type=Path)
    args=p.parse_args();torch.set_num_threads(1);torch.set_num_interop_threads(1)
    out=run(args.raw.read_bytes(),table_tensor(json.loads(args.table.read_text())),args.arm,args.seed)
    args.out.write_text(json.dumps(out,separators=(",",":"),allow_nan=False)+"\n")
