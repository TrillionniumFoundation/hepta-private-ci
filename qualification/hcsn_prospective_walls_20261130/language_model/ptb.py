"""Cross-corpus confirmation on original PTB distribution train/valid/test files."""
import argparse
import hashlib
import json
from pathlib import Path
import time
import numpy as np
import torch
from torch import nn
from torch.nn import functional as F
from layer_write import run as layer_run
from lm import T,Model,causal,evaluate,stream_ids,table_tensor
from long_run import reference_table
from ngram import Counts

BLOBS={"train":"04d78dc94771b5c04adc40b3be08bd8c82942e7f","valid":"7b3d9d9fd705825715695328b2de872ffbc14a84",
       "test":"8079cdf342f8d103e5647e1160a8fe3b58a213d5"}


def prepared(folder):
    strings={}
    for tag,expected in BLOBS.items():
        raw=(folder/f"ptb.{tag}.txt").read_bytes()
        assert hashlib.sha1(b"blob "+str(len(raw)).encode()+b"\0"+raw).hexdigest()==expected
        strings[tag]=raw
    alphabet=sorted(set(strings["train"]))
    # This corpus uses only the 50 bytes present in the training vocabulary.
    # A sentinel distinguishes unknown input from any valid symbol.
    lookup=np.full(256,255,dtype=np.uint8)
    lookup[alphabet]=np.arange(len(alphabet),dtype=np.uint8)
    parts=[];sources={}
    for tag,raw in strings.items():
        x=lookup[np.frombuffer(raw,dtype=np.uint8)]
        unknown=int((x==255).sum())
        if unknown:raise RuntimeError("Unrepresented byte in immutable PTB source")
        rows=torch.from_numpy(x).unfold(0,T+1,T)
        assert torch.equal(rows[:,1:].reshape(-1),torch.from_numpy(x[1:1+len(rows)*T]))
        sources[tag]={"bytes":len(raw),"blocks":len(rows),"targets":len(rows)*T,"unknown_bytes":unknown,
                      "git_blob":BLOBS[tag],"sha256":hashlib.sha256(raw).hexdigest()}
        parts.append(rows)
    return parts,{"vocab":alphabet,"files":sources}


def overlap(folder):
    tr=(folder/"ptb.train.txt").read_bytes()
    groups={}
    for tag in ("valid","test"):
        raw=(folder/f"ptb.{tag}.txt").read_bytes()
        groups[tag]=[raw[i:i+33] for i in range(0,len(raw)-32,32)]
    held=set(groups["valid"]+groups["test"])
    found=set()
    for i in range(len(tr)-32):
        block=tr[i:i+33]
        if block in held:found.add(block)
    return {tag:{"total_held_blocks":len(rows),"exact_substrings_of_any_train_position":sum(r in found for r in rows)} for tag,rows in groups.items()}


def run(data,table,arm,seed):
    parts,src=data
    rows,val,test=parts;v=len(src["vocab"])
    if arm=="written":
        r=layer_run(None,table,"written",seed,None,prepared=data,batch_count=980)
        return {"arm":arm,"seed":seed,"source":src,"epochs":[{"updates":980,"train_tokens":r["train_tokens"],"fit_seconds":r["fit_seconds"],
                "validation":r["validation"],"test":r["test"],"causal_errors":r["causal_errors"]}],"stage_tokens":r["stage_tokens"]}
    feed=stream_ids(len(rows),32,seed)
    if arm=="ngram":
        counts=Counts(v)
        start=time.perf_counter()
        for _ in range(980):
            counts.add(rows[next(feed)].tolist())
        sec=time.perf_counter()-start
        return {"arm":arm,"seed":seed,"source":src,"epochs":[{"updates":980,"train_tokens":1003520,"fit_seconds":sec,
            "validation":counts.score(val),"test":counts.score(test),"num_nonzero_counts":sum(len(c) for c in counts.rows.values())}]}
    torch.manual_seed(seed)
    model=Model("hepta" if arm=="reference" else arm,reference_table() if arm=="reference" else table,v)
    opt=torch.optim.AdamW(model.parameters(),lr=.002,weight_decay=.01,foreach=False)
    start=time.perf_counter();eval_seconds=0.;endpoints=[]
    for j in range(1,7841):
        row=rows[next(feed)].long()
        out=model(row[:,:-1]);loss=F.cross_entropy(out.reshape(-1,v),row[:,1:].reshape(-1))
        opt.zero_grad(set_to_none=True);loss.backward()
        nn.utils.clip_grad_norm_(model.parameters(),1.);opt.step()
        if j not in (980,7840):continue
        tick=time.perf_counter();model.eval();dev=torch.device("cpu")
        record={"updates":j,"train_tokens":j*32*T,"fit_seconds":tick-start-eval_seconds,
                "validation":evaluate(model,val,dev),"test":evaluate(model,test,dev),"causal_errors":causal(model,val,dev,v)}
        endpoints.append(record);model.train()
        eval_seconds+=time.perf_counter()-tick
        print(arm,seed,j,round(record["test"]["bpc"],4),flush=True)
    return {"arm":arm,"seed":seed,"source":src,"parameters":sum(p.numel() for p in model.parameters()),
            "epochs":endpoints,"total_seconds":time.perf_counter()-start,"eval_seconds":eval_seconds}


if __name__=="__main__":
    ap=argparse.ArgumentParser();ap.add_argument("directory",type=Path);ap.add_argument("table",type=Path)
    ap.add_argument("arm",choices=("hepta","lif","transformer","reference","written","ngram","audit"));ap.add_argument("seed",type=int);ap.add_argument("out",type=Path)
    a=ap.parse_args();torch.set_num_threads(1);torch.set_num_interop_threads(1)
    source=prepared(a.directory)
    if a.arm=="audit":out={"source":source[1],"overlap":overlap(a.directory)}
    else:out=run(source,table_tensor(json.loads(a.table.read_text())),a.arm,a.seed)
    a.out.write_text(json.dumps(out,separators=(",",":"),allow_nan=False)+"\n")
