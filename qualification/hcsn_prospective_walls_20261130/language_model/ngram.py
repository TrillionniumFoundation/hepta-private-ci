"""Training-only Witten–Bell order-5 count baseline on exactly the neural chunk stream."""
import argparse
from collections import Counter, defaultdict
import json
import math
from pathlib import Path
import time

import numpy as np
import torch
from lm import T,split,stream_ids


class Counts:
    def __init__(self,vocab):
        self.vocab = vocab
        self.base = vocab+1
        self.rows = {0:Counter()}

    def add(self,blocks,sign=1):
        rows = self.rows
        base = self.base
        for row in blocks:
            previous = []
            for x,y in zip(row,row[1:]):
                char = x+1
                contexts = [char]+[k*base+char for k in previous[:3]]
                if sign>0:
                    rows[0][y]+=1
                    for key in contexts:
                        if key not in rows:rows[key]=Counter()
                        rows[key][y]+=1
                else:
                    rows[0][y]-=1
                    for key in contexts:
                        rows[key][y]-=1
                        if rows[key][y]==0:del rows[key][y]
                        if not rows[key]:del rows[key]
                previous=contexts

    def score(self,blocks):
        v,base=self.vocab,self.base
        counts=self.rows
        unigram=np.ones(v,dtype=np.float64)
        for key,n in counts[0].items():unigram[key]+=n
        prob={0:unigram/unigram.sum()}
        logarithm={0:np.log(prob[0])}
        guesses={0:int(unigram.argmax())}
        losses=[];correct=[]
        for row in blocks.tolist():
            previous=[];ll=[];ok=[]
            for x,y in zip(row,row[1:]):
                char=x+1
                history=[char]+[k*base+char for k in previous[:3]]
                parent=0
                for h in history:
                    if h not in prob:
                        found=counts.get(h)
                        if found:
                            seen=len(found)
                            mass=sum(found.values())
                            z=seen*prob[parent]
                            for k,n in found.items():z[k]+=n
                            prob[h]=z/(seen+mass)
                        else:prob[h]=prob[parent]
                        logarithm[h]=np.log(prob[h])
                        guesses[h]=int(prob[h].argmax())
                    parent=h
                ll.append(-logarithm[parent][y])
                ok.append(guesses[parent]==y)
                previous=history
            losses.append(ll);correct.append(ok)
        losses=np.asarray(losses)
        nll=float(losses.mean())
        return {"n":int(losses.size),"nll":nll,"bpc":nll/math.log(2),"ppl":math.exp(nll),
                "acc":float(np.mean(correct)),"chunk_nll":losses.mean(1).tolist()}


def main():
    p=argparse.ArgumentParser();p.add_argument("raw",type=Path);p.add_argument("seed",type=int)
    p.add_argument("out",type=Path);a=p.parse_args()
    torch.set_num_threads(1)
    boot=time.perf_counter()
    (train,val,test),source=split(a.raw.read_bytes())
    vocab=len(source["vocab"]); target=len(train)//32
    model=Counts(vocab)
    marks={};previous_elapsed=0.;step=0
    tick=time.perf_counter()
    for idx in stream_ids(len(train),32,a.seed):
        block=train[idx].tolist()
        model.add(block)
        step+=1
        elapsed=time.perf_counter()-tick
        if step==target:marks["tokens"]=(step,elapsed)
        if elapsed>30 and "wall" not in marks:
            marks["wall"]=(step-1,previous_elapsed)
        previous_elapsed=elapsed
        if len(marks)==2:break
    train_time=time.perf_counter()-tick
    # Rebuild exact count snapshots separately, off the measured training clock.
    replay_start=time.perf_counter()
    scored={}
    c=Counts(vocab)
    for j,idx in enumerate(stream_ids(len(train),32,a.seed),1):
        c.add(train[idx].tolist())
        for key,(length,t) in marks.items():
            if j!=length:continue
            scored[key]={"updates":j,"train_tokens":j*32*T,"fit_seconds":t,
                         "distinct_contexts":len(c.rows),"distinct_counts":sum(map(len,c.rows.values())),
                         "validation":c.score(val),"test":c.score(test)}
        if len(scored)==2:break
    result={"seed":a.seed,"arm":"ngram","source":source,"budgets":scored,"train_seconds":train_time,
            "replay_for_scoring_seconds":time.perf_counter()-replay_start,"runtime_seconds":time.perf_counter()-boot}
    a.out.write_text(json.dumps(result,separators=(",",":"),allow_nan=False)+"\n")

if __name__=="__main__":main()
