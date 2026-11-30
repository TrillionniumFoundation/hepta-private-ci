"""Freeze deployable physical path heads and independently replay all their official test scores."""
import argparse
import json
from pathlib import Path
import tempfile
import zipfile
import numpy as np
from study import METHODS, balanced, extract, load_data, problem, ridge, solve, splits

def execute(data,raw,output):
    y,points,_=load_data(data)
    weights={};receipts={}
    seeds=(17,41,73)
    for seed in seeds:
        x=extract(points[:7494],"physical",seed)
        for c,o,v,s,anchors in splits(y):
            group=f"s{seed}_c{c}"
            mu=x[o].mean(0);sd=x[o].std(0);sd=np.where(sd>1.e-7,sd,1.)
            z=np.c_[(x-mu)/sd,np.ones(len(x))]
            yo=y[o]-(y[o]>c)
            old=ridge(z[o],yo,9)
            required=(z[s]@old).max(1)+.1
            p=problem(z[o],z[s],anchors,required)
            w=np.stack([solve("equality",p)[0],solve("inequality",p)[0],balanced(z[o],z[s],old,yo,anchors)[0]])
            cal=z[v]@w.T-(z[v]@old).max(1)[:,None]
            i=int(np.ceil((len(v)+1)*.99))-1
            tau=np.sort(cal,axis=0)[i]
            for k,a in dict(mu=mu,sd=sd,parent=old,edits=w,thresholds=tau).items():weights[group+"_"+k]=a
    np.savez_compressed(output/"physical_path_heads.npz",**weights)
    with np.load(output/"physical_path_heads.npz",allow_pickle=False) as sealed:
        for seed in seeds:
            # Process only test inputs, in reverse order, with a second partition.
            inv=np.arange(len(y)-7494)[::-1]
            segments=np.array_split(points[7494:][inv],11)
            features=np.concatenate([extract(block,"physical",seed) for block in segments])[inv]
            tests=y[7494:]
            original=json.loads((raw/f"physical_{seed}.json").read_text())["results"]["path"]
            for c in range(10):
                prefix=f"s{seed}_c{c}_"
                mu,sd,P,W,th=(sealed[prefix+k] for k in ("mu","sd","parent","edits","thresholds"))
                x=np.c_[(features-mu)/sd,np.ones(len(features))]
                scores=x@P
                old_order=np.array([k for k in range(10) if k!=c])
                prev=old_order[scores.argmax(1)]
                old=tests!=c
                for j,method in enumerate(METHODS):
                    yes=x@W[j]-scores.max(1)>th[j]
                    pred=np.where(yes,c,prev)
                    actual=[int(yes[~old].sum()),int(yes[old].sum()),int((pred[old]==tests[old]).sum())]
                    record=original[c]["methods"][method]["levels"]["0.01"]
                    expected=[record[f] for f in ("novel","old_flips","old_correct")]
                    if actual!=expected or abs(record["threshold"]-th[j])>1e-7:raise RuntimeError((method,c,seed,actual,expected))
                    receipts[prefix+method]=dict(counts=actual,threshold_max_abs_error=float(abs(record["threshold"]-th[j])))
    (output/"replay.json").write_text(json.dumps(receipts,indent=1)+"\n")

if __name__=="__main__":
    parser=argparse.ArgumentParser();parser.add_argument("--data",type=Path,required=True)
    parser.add_argument("--raw",type=Path,required=True);parser.add_argument("--out",type=Path,required=True)
    a=parser.parse_args();execute(a.data,a.raw,a.out)
