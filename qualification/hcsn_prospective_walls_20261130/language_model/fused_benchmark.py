"""Test the analytic CPU derivative against autograd, then clock full model updates."""
import argparse
import copy
import json
import os
from pathlib import Path
from statistics import median
import time
import torch
from torch import nn
from torch.nn import functional as F
from lm import LO,SPAN,bern,stream_ids,table_tensor
from wiki_model import Big,V
from wiki_train import corpus
from wiki_same_core import update
from packet_cpu import AlternateReceiver,PacketFunction,library


def plain(q,f):
    w=F.pad(q.transpose(1,2),(5,0),value=-LO/SPAN).unfold(-1,6,1)
    first=bern(w[...,:3]);high=bern(w[...,3:])
    t=f.reshape(8,8,4).permute(1,0,2).reshape(8,32)
    return ((first@t).unflatten(-1,(8,4))*high.unsqueeze(-1)).sum(-2).transpose(1,2)


def optimized(arm,table):
    model=Big("reference" if arm in ("reference","closed_reference") else "physical",table)
    if arm in ("closed_reference","fused"):
        model.blocks=nn.Sequential(*[AlternateReceiver(b,table,arm=="closed_reference") for b in model.blocks])
    return model


def checks(table,batch):
    rng=torch.Generator().manual_seed(30216)
    parts=[]
    for dims in ((2,1,3),(3,7,8),(2,31,32),(1,64,32)):
        for kind in ("random","zero_one","uniform"):
            q=torch.rand(*dims,generator=rng)
            if kind=="zero_one":q=(q>.5).float()
            if kind=="uniform":q.fill_(.5)
            q.requires_grad_(True)
            a=plain(q,table);b=PacketFunction.apply(q,table);up=torch.randn(a.shape,generator=rng)
            ga=torch.autograd.grad((a*up).sum(),q)[0];gb=torch.autograd.grad((b*up).sum(),q)[0]
            de=float((a-b).abs().max());ge=float((ga-gb).abs().max())
            assert de<=2e-5 and ge<=1e-4
            parts.append({"shape":dims,"kind":kind,"max_forward":de,"max_derivative":ge})
    fs={}
    for old,new in (("physical","fused"),("reference","closed_reference")):
        torch.manual_seed(17);m=optimized(old,table)
        torch.manual_seed(17);alt=optimized(new,table)
        outputs=[]
        for model in (m,alt):
            z=model(batch[:,:-1]);loss=F.cross_entropy(z.reshape(-1,V),batch[:,1:].reshape(-1));loss.backward()
            grad={k:p.grad.clone() for k,p in model.named_parameters()}
            outputs.append((z.detach(),grad))
        (za,ga),(zb,gb)=outputs
        err=float((za-zb).abs().max());assert set(ga)==set(gb)
        gerr=max(float((a-gb[k]).abs().max()) for k,a in ga.items())
        assert err<1e-4 and gerr<1e-4
        fs[new]={"max_logits":err,"max_parameter_gradient":gerr}
    return {"local":parts,"models":fs}


def run(directory,table):
    (rows,_,_),_=corpus(directory)
    gen=stream_ids(len(rows),16,17);sample=rows[next(gen)].long()
    verify=checks(table,sample)
    arms=("physical","fused","reference","closed_reference")
    models={};warm=[rows[next(gen)].long() for _ in range(2)]
    for arm in arms:
        torch.manual_seed(17);m=optimized(arm,table);o=torch.optim.AdamW(m.parameters(),lr=.002,weight_decay=.01,foreach=False)
        for batch in warm:update(m,o,batch)
        models[arm]=m,o
    out=[]
    for rep in range(8):
        order=arms[rep%4:]+arms[:rep%4]
        if rep>=4:order=tuple(reversed(order))
        data=[rows[next(gen)].long() for _ in range(4)];times={}
        for arm in order:
            m,o=models[arm];t=time.perf_counter()
            for row in data:update(m,o,row)
            times[arm]=time.perf_counter()-t
        out.append({"order":list(order),"seconds":times})
    pairs={}
    for old,new in (("physical","fused"),("reference","closed_reference")):
        ratios=[r["seconds"][old]/r["seconds"][new] for r in out]
        pairs[new]={"median_speed_ratio":median(ratios),"num_faster":sum(v>1 for v in ratios),"ratios":ratios}
    return {"affinity":sorted(os.sched_getaffinity(0)),"torch":torch.__version__,"checks":verify,"updates_per_round":4,
            "bytes_per_update":1024,"eight_rounds":out,"paired":pairs}


if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("data",type=Path);p.add_argument("table",type=Path);p.add_argument("out",type=Path);a=p.parse_args()
    torch.set_num_threads(1);torch.set_num_interop_threads(1)
    a.out.write_text(json.dumps(run(a.data,table_tensor(json.loads(a.table.read_text()))),indent=2,sort_keys=True)+"\n")
