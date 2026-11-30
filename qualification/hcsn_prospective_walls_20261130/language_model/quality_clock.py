"""Observe first validation-quality crossing with a held test read only at that time."""
import argparse
import json
import os
from pathlib import Path
import sys
import time
import torch
from torch import nn
from torch.nn import functional as F
from lm import Model,T,evaluate,split,stream_ids,table_tensor
from layer_write import run as direct_fit
from ptb import prepared


def short(q):
    return {k:v for k,v in q.items() if k!="chunk_nll"}


def measure(corpus,raw,ptb,tab,target_file,method,seed):
    stamp=time.perf_counter()
    origin=float(os.environ.get("HCSN_PARENT_START",stamp))
    z=json.loads(target_file.read_text())
    r=z["epochs"][0] if corpus=="ptb" else z
    target=r["validation"]["bpc"]
    expected_test=r["test"]["bpc"]
    dev=torch.device("cpu")
    data=prepared(ptb) if corpus=="ptb" else split(raw.read_bytes())
    (rows,val,test),source=data
    v=len(source["vocab"]);table=table_tensor(json.loads(tab.read_text()))
    marks=[]
    if method=="written":
        model,fit_seconds=direct_fit(None,table,"written",seed,None,prepared=data,batch_count=980,return_fit=True)
        begin=time.perf_counter();vd=evaluate(model,val,dev);monitor=time.perf_counter()-begin
        assert abs(vd["bpc"]-target)<1e-12
        marks=[{"step":980,"validation_bpc":vd["bpc"],"fit_seconds":fit_seconds}]
        j=980
    else:
        torch.manual_seed(seed)
        model=Model("hepta",table,v)
        opt=torch.optim.AdamW(model.parameters(),lr=.002,weight_decay=.01,foreach=False)
        gen=stream_ids(len(rows),32,seed);monitor=0.
        train_start=time.perf_counter()
        limit=72 if method=="BP72" else 980
        for j in range(1,limit+1):
            x=rows[next(gen)].long()
            opt.zero_grad(set_to_none=True)
            loss=F.cross_entropy(model(x[:,:-1]).reshape(-1,v),x[:,1:].reshape(-1))
            loss.backward();nn.utils.clip_grad_norm_(model.parameters(),1.);opt.step()
            if method=="BP72" and j!=limit:continue
            if j%8 and j!=limit:continue
            begin=time.perf_counter()
            fit_seconds=begin-train_start-monitor
            model.eval();vd=evaluate(model,val,dev);model.train()
            monitor+=time.perf_counter()-begin
            marks.append({"step":j,"validation_bpc":vd["bpc"],"fit_seconds":fit_seconds})
            if vd["bpc"]<=target:break
    validated_in=time.perf_counter()-stamp
    cold=time.perf_counter()-origin
    model.eval();held=evaluate(model,test,dev)
    if method=="written":assert abs(held["bpc"]-expected_test)<1e-12
    return {"dataset":corpus,"method":method,"seed":seed,"target_validation_bpc":target,"target_test_bpc":expected_test,
            "updates":j,"train_tokens":j*32*T,"reached":vd["bpc"]<=target+1e-12,
            "test_as_good_as_direct":held["bpc"]<=expected_test+1e-12,"validation":short(vd),"test":short(held),
            "fit_seconds":fit_seconds,"validation_monitor_seconds":monitor,
            "in_process_to_validation_seconds":validated_in,"cold_to_validation_seconds":cold,"trajectory":marks}


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("corpus",choices=("shakespeare","ptb"));p.add_argument("raw",type=Path);p.add_argument("ptb",type=Path)
    p.add_argument("table",type=Path);p.add_argument("target",type=Path);p.add_argument("method",choices=("written","BP","BP72"))
    p.add_argument("seed",type=int);p.add_argument("out",type=Path);a=p.parse_args()
    torch.set_num_threads(1);torch.set_num_interop_threads(1)
    result=measure(a.corpus,a.raw,a.ptb,a.table,a.target,a.method,a.seed)
    a.out.write_text(json.dumps(result,indent=2,sort_keys=True,allow_nan=False)+"\n")
