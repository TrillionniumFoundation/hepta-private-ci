"""Longer fixed-token causal fits and identical-network quote replacement."""
import argparse
import json
from pathlib import Path
import time
import torch
from torch import nn
from torch.nn import functional as F
from lm import Model,T,causal,evaluate,split,stream_ids,table_tensor


def reference_table():
    signed=(2*((torch.arange(64)[:,None]>>torch.arange(6))&1)-1).double()
    weights=2.**torch.arange(-5.,1.,dtype=torch.float64)
    table=torch.stack((signed[:,-1],signed@weights,signed[:,-2:].prod(1),signed[:,-3:].prod(1)),dim=1)
    return ((table-table.mean(0))/table.std(0,unbiased=False)).float()


def train(raw,table,arm,seed):
    train,src=split(raw)
    rows,val,test=train
    V=len(src["vocab"])
    b=32
    epochs=len(rows)//b
    torch.manual_seed(seed)
    model=Model("hepta" if arm=="reference" else arm,reference_table() if arm=="reference" else table,V)
    opt=torch.optim.AdamW(model.parameters(),lr=.002,weight_decay=.01,foreach=False)
    started=time.perf_counter()
    eval_time=0.;out=[]
    for j,ids in enumerate(stream_ids(len(rows),b,seed),1):
        x=rows[ids].long()
        z=model(x[:,:-1])
        loss=F.cross_entropy(z.reshape(-1,V),x[:,1:].reshape(-1))
        opt.zero_grad(set_to_none=True);loss.backward()
        nn.utils.clip_grad_norm_(model.parameters(),1.)
        opt.step()
        if j not in {epochs*2,epochs*4,epochs*8}:continue
        tick=time.perf_counter()
        model.eval()
        record={"epochs":j//epochs,"tokens":j*T*b,"fit_seconds":tick-started-eval_time,
                "causal_errors":causal(model,val,torch.device("cpu"),V),"validation":evaluate(model,val,torch.device("cpu")),
                "test":evaluate(model,test,torch.device("cpu"))}
        model.train()
        eval_time+=time.perf_counter()-tick
        out.append(record)
        print(seed,arm,record["epochs"],round(record["test"]["bpc"],4),flush=True)
        if j==8*epochs:break
    return {"arm":arm,"seed":seed,"source":src,"epochs":out,"eval_seconds":eval_time,
            "elapsed":time.perf_counter()-started,"parameters":sum(p.numel() for p in model.parameters())}


if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("raw",type=Path);p.add_argument("table",type=Path)
    p.add_argument("arm");p.add_argument("seed",type=int);p.add_argument("out",type=Path);args=p.parse_args()
    torch.set_num_threads(1);torch.set_num_interop_threads(1)
    result=train(args.raw.read_bytes(),table_tensor(json.loads(args.table.read_text())),args.arm,args.seed)
    args.out.write_text(json.dumps(result,separators=(",",":"),allow_nan=False)+"\n")
