"""Reuse the locked action archive and fit count and position heads on source tasks only."""
from hashlib import sha256
import json
from pathlib import Path
import resource
import sys

import numpy as np
from threadpoolctl import threadpool_limits

from prefix import ACTIONS,DOMAINS
from ..amplitude.signals import check
from ..tool_choices import fit,multi,records

HERE=Path(__file__).parent
HEADS=("pair","ema","hepta")
FILES=("PLAN.md","slots.py","../tool_choices/lock.json")


def train_positions(z,labels,names):
    lengths=np.array([len(q) for q in labels])
    cap=int(max(lengths))
    count=multi.ridge(z,np.eye(cap+1)[lengths])
    weights=[count]
    for j in range(cap):
        target=np.array([q[j]-1 for q in labels if len(q)>j],dtype=int)
        check(0<=target.min()<=target.max()<names)
        weights.append(multi.ridge(z[lengths>j],np.eye(names)[target]))
    return weights


def unique(logits):
    idx=logits.argmax(axis=1)
    idx[(logits==logits.max(axis=1,keepdims=True)).sum(axis=1)>1]=-1
    return idx


def predict(z,weights,known=None):
    size=unique(z@weights[0]) if known is None else np.array(list(map(len,known)))
    check(len(size)==len(z))
    guesses=[unique(z@w)+1 for w in weights[1:]]
    out=[]
    for i,n in enumerate(size):
        if n<0 or n>len(guesses):
            out.append(None)
            continue
        entry=tuple(int(col[i]) for col in guesses[:n])
        out.append(None if 0 in entry else entry)
    return out


def digest(heads):
    return [fit.digest("fixed",a) for a in heads]


def lockfile(binary):
    prior=json.loads((fit.HERE/"lock.json").read_bytes())
    check(sha256(binary.read_bytes()).hexdigest()==prior["rust"])
    for key,h in prior["sources"].items():
        check(sha256((fit.HERE/key).read_bytes()).hexdigest()==h)
    return prior


def train(archive,binary,domain,old):
    src=records.read(archive,domain,True)
    graph=fit.s.earlier.edge_map(src.packets)
    check(src.metadata()==old["archive"] and fit.root(graph)==old["graph"])
    inputs,state=records.channels(binary,src,graph)
    check(state["config"]==old["states"]["config"])
    models,info={},{}
    for key in HEADS:
        start=fit.mark()
        z=fit.design(inputs,key)
        models[key]=train_positions(z,src.labels,len(ACTIONS[domain])-1)
        spent=fit.duration(start)
        info[key]=dict(weights=digest(models[key]),elapsed=spent)
    support=np.bincount([len(v) for v in src.labels])
    return models,dict(models=info,label_counts=support.tolist())


def freeze(archive,binaries):
    begin=fit.mark()
    binary=binaries/"adaptive"
    lock=lockfile(binary)
    docs={domain:train(archive,binary,domain,lock["domains"][domain])[1] for domain in DOMAINS}
    return dict(trials=docs,total=fit.duration(begin),peak_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
                sources={k:sha256((HERE/k).read_bytes()).hexdigest() for k in FILES})


if __name__=="__main__":
    with threadpool_limits(limits=1):
        print(json.dumps(freeze(*map(Path,sys.argv[1:])),sort_keys=True,indent=2,allow_nan=False))
