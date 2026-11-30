"""Independent same-core full-trajectory trials of the CPU receiver implementation."""
import argparse
import json
import os
from pathlib import Path
import resource
import time
if __name__=="__main__":
    from wiki_slots import lease
    _lease=lease("supplement",1)
import torch
from fused_benchmark import optimized
from lm import stream_ids,table_tensor
from packet_cpu import library
from wiki_same_core import update
from wiki_train import corpus,mask_check,panel,score


def run(root,table,arm,seed):
    cold=float(os.environ.get("HCSN_LAUNCH_TIME",time.perf_counter()))
    init=time.perf_counter()
    (train,val,test),src=corpus(root)
    torch.manual_seed(seed)
    model=optimized(arm,table)
    if arm=="fused":library()
    opt=torch.optim.AdamW(model.parameters(),lr=.002,weight_decay=.01,foreach=False)
    feed=stream_ids(len(train),16,seed)
    start=time.perf_counter()
    for j in range(2048):update(model,opt,train[next(feed)].long())
    fit=time.perf_counter()-start
    model.eval();vv=panel(val);tt=panel(test)
    v=score(model,vv);h=score(model,tt);causal=mask_check(model,tt)
    return {"seed":seed,"implementation":arm,"training_targets":2048*1024,
            "affinity":sorted(os.sched_getaffinity(0)),"init_seconds":start-init,"fit_seconds":fit,
            "cold_complete_seconds":time.perf_counter()-cold,"peak_rss_kib":resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
            "validation":v,"test":h,"causal":causal,"input_train_sha256":src["partitions"]["train"]["stream_sha256"]}


if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("root",type=Path);p.add_argument("table",type=Path)
    p.add_argument("arm",choices=("physical","fused"));p.add_argument("seed",type=int);p.add_argument("out",type=Path);a=p.parse_args()
    torch.set_num_threads(1);torch.set_num_interop_threads(1)
    z=run(a.root,table_tensor(json.loads(a.table.read_text())),a.arm,a.seed)
    a.out.write_text(json.dumps(z,separators=(",",":"),allow_nan=False)+"\n")
