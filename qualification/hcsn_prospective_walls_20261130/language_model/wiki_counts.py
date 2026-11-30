"""Same-byte Witten–Bell order-five count baseline for the larger raw text panel."""
import argparse
import json
import math
from pathlib import Path
import time
import numpy as np
import torch
from lm import stream_ids
from ngram import Counts
from wiki_model import V
from wiki_train import corpus,panel


def score(counts,blocks):
    # Keep only leaf probability vectors for seen contexts. Unseen contexts
    # back off exactly, so need not consume another 256-dimensional allocation.
    n=counts.rows
    u=np.ones(V)
    for k,z in n[0].items():u[k]+=z
    prob={0:u/u.sum()};guesses={0:int(u.argmax())}
    all_loss=[];all_hit=[]
    for block in blocks.tolist():
        last=[];loss=[];hit=[]
        for x,y in zip(block,block[1:]):
            keys=[x+1]+[key*(V+1)+x+1 for key in last[:3]]
            parent=0
            for key in keys:
                c=n.get(key)
                if not c:continue
                if key not in prob:
                    types=len(c);z=prob[parent]*types
                    for lab,ct in c.items():z[lab]+=ct
                    prob[key]=z/(sum(c.values())+types)
                    guesses[key]=int(z.argmax())
                parent=key
            loss.append(-math.log(prob[parent][y]));hit.append(guesses[parent]==y)
            last=keys
        all_loss.append(float(np.mean(loss)));all_hit.append(sum(hit))
    avg=float(np.mean(all_loss));total=len(blocks)*64
    return {"n":total,"nll":avg,"bpc":avg/math.log(2),"ppl":math.exp(avg),
            "acc":sum(all_hit)/total,"chunk_nll":all_loss}


def main():
    p=argparse.ArgumentParser();p.add_argument("directory",type=Path);p.add_argument("seed",type=int);p.add_argument("out",type=Path);a=p.parse_args()
    torch.set_num_threads(1);torch.set_num_interop_threads(1)
    (rows,val,test),src=corpus(a.directory);feed=stream_ids(len(rows),16,a.seed)
    counts=Counts(V);tick=time.perf_counter();eval_time=0.;marks={}
    for j in range(1,8193):
        counts.add(rows[next(feed)].tolist())
        if j not in (2048,8192):continue
        t=time.perf_counter()
        d={"updates":j,"train_bytes":j*1024,"fit_seconds":t-tick-eval_time,
           "sparse_counts":sum(map(len,counts.rows.values())),"validation":score(counts,panel(val)),"test":score(counts,panel(test))}
        if j==8192:
            d["full_validation"]=score(counts,val);d["full_test"]=score(counts,test)
        marks["2M" if j==2048 else "8M"]=d;eval_time+=time.perf_counter()-t
        print("ngram",a.seed,j,round(d["test"]["bpc"],4),flush=True)
    a.out.write_text(json.dumps({"seed":a.seed,"arm":"ngram","source":src,"marks":marks,"total_seconds":time.perf_counter()-tick},
                                separators=(",",":"),allow_nan=False)+"\n")

if __name__=="__main__":main()
