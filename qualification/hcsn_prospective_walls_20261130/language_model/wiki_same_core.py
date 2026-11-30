"""Counterbalanced four-arm update clocks, on one real host CPU core."""
import argparse
import json
import os
from pathlib import Path
from statistics import median
import time
import torch
from torch import nn
from torch.nn import functional as F
from lm import stream_ids,table_tensor
from wiki_model import Big,V
from wiki_train import corpus


def update(model,opt,data):
    opt.zero_grad(set_to_none=True)
    loss=F.cross_entropy(model(data[:,:-1]).reshape(-1,V),data[:,1:].reshape(-1))
    loss.backward();nn.utils.clip_grad_norm_(model.parameters(),1.);opt.step()


def run(directory,table):
    (rows,_,_),_=corpus(directory)
    arms=("physical","reference","lif","transformer")
    gen=stream_ids(len(rows),16,17)
    warm=[rows[next(gen)].long() for _ in range(2)]
    models={}
    for a in arms:
        torch.manual_seed(17);model=Big(a,table);opt=torch.optim.AdamW(model.parameters(),lr=.002,weight_decay=.01,foreach=False)
        for x in warm:update(model,opt,x)
        models[a]=model,opt
    runs=[]
    for rep in range(8):
        shift=rep%4
        order=arms[shift:]+arms[:shift]
        if rep>=4:order=tuple(reversed(order))
        block=[rows[next(gen)].long() for _ in range(4)]
        sec={}
        for a in order:
            m,o=models[a];start=time.perf_counter()
            for x in block:update(m,o,x)
            sec[a]=time.perf_counter()-start
        runs.append({"order":list(order),"seconds":sec})
    rates={a:median(4096/r["seconds"][a] for r in runs) for a in arms}
    ratios={a:median(r["seconds"]["physical"]/r["seconds"][a] for r in runs) for a in arms[1:]}
    return {"affinity":sorted(os.sched_getaffinity(0)),"threads":torch.get_num_threads(),"torch":torch.__version__,
            "updates_per_timed_segment":4,"bytes_per_update":1024,"rounds":runs,"updates_bytes_per_second_median":rates,
            "paired_physical_seconds_over_reference_seconds":ratios}


if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("data",type=Path);p.add_argument("table",type=Path);p.add_argument("out",type=Path);a=p.parse_args()
    torch.set_num_threads(1);torch.set_num_interop_threads(1)
    a.out.write_text(json.dumps(run(a.data,table_tensor(json.loads(a.table.read_text()))),sort_keys=True,indent=2)+"\n")
