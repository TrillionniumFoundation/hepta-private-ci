"""Replay fixed fits and compare against an independent teacher at a random-pair ceiling."""
from pathlib import Path
import json
import math
import time
import sys

import numpy as np
import torch
import train as tr
from numpy_check import path,chronological

LIMIT=6144
RESERVE=5
BLOCK=256


def independent(x,bits):
    rng=np.random.default_rng(7911001)
    probs=[]
    for a,b,c in x.numpy():
        par=(.11+.16*a,.55,1.08+.72*b,.45+.12*c,1.,0.,.8)
        draw=path(par,rng,tr.TEACHER_PATHS)
        _,_,v,A=chronological(par,draw)
        n=draw[0]
        logits=np.stack((2*(2*(n>0)-1),2.2*(n-1.75),6*(v-.18),
                        2.4*(A-1.30)-.4*(n-1.75)),axis=-1)
        p=1/(1+np.exp(-logits))
        # Enumerate four independent conditional Bernoulli bits directly.
        probs.append(np.prod(np.where(bits.numpy()[None]==1,p[:,None],1-p[:,None]),axis=-1))
    return torch.as_tensor(np.stack(probs))


@torch.no_grad()
def constrained(net,x,arm,k,number,abc):
    # Path count is fixed before any draw. Do not condition on the realized counts.
    reps=LIMIT//(k+2*RESERVE if arm=='timed' else k)
    gen=tr.seed(197105+number+k)
    total=x.new_zeros((len(x),16))
    pairs=x.new_full((len(x),),float(k*reps))
    start=time.perf_counter()
    for i in range(0,reps,BLOCK):
        count=min(BLOCK,reps-i)
        q,_,events=net(x,arm,k,count,abc[0],gen)
        total+=q.sum(1)
        if arm=='timed':
            pairs+=2*events.view(len(x),count).sum(1)
    elapsed=time.perf_counter()-start
    if pairs.max()>LIMIT:
        raise OverflowError('random-pair allowance exceeded, no result')
    return total/reps,dict(paths=reps,mean_pairs=float(pairs.mean()),
                           max_pairs=int(pairs.max()),seconds=elapsed)


def run(report):
    torch.set_default_dtype(torch.float64)
    torch.set_num_threads(1)
    torch.use_deterministic_algorithms(True)
    abc=tr.alphabets()
    data=tr.dataset(abc[0])
    ref=independent(data[2],abc[0])
    oracle=tr.metrics(ref.mean(1),ref,abc)
    consistency=tr.metrics(data[3].mean(1),ref,abc)
    results=dict(budget=LIMIT,reserve=RESERVE,chunk=BLOCK,oracle=oracle,
                 original_teacher_against_independent=consistency,runs={})
    for k in tr.TRAIN_CLOCKS:
        results['runs'][k]={}
        for number in tr.SEEDS:
            group={}
            for arm in tr.ARMS:
                torch.manual_seed(number)
                net=tr.Model()
                saved=report['runs'][str(k)][str(number)][arm]
                assert tr.digest(net)==saved['initial']
                tr.train(net,arm,k,number,data,abc)
                assert tr.digest(net)==saved['training']['trained']
                group[arm]={}
                for clk in tr.CLOCKS:
                    q,cost=constrained(net,data[2],arm,clk,number,abc)
                    group[arm][clk]=dict(**tr.metrics(q,ref,abc),**cost)
            results['runs'][k][number]=group
    print(json.dumps(results,allow_nan=False,separators=(',',':')))


if __name__=='__main__':
    run(json.loads(Path(__file__).with_name('train.json').read_bytes()))
