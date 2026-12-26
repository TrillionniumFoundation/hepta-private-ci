"""Exact three-detail visible-state integrals. Rebuild and compare the fit receipt before scoring."""
from collections import defaultdict
from fractions import Fraction
from hashlib import sha256
import json
from pathlib import Path
import sys

import numpy as np

from . import fit as f
from prefix import encoded,root

m,check,a=f.m,f.check,f.a


def batch(cases,weights):
    w=np.asarray(weights,dtype=np.int64).T
    x=np.asarray([c.features for c in cases],dtype=np.int64)
    count=np.asarray([c.counts for c in cases],dtype=np.int64)
    check(x.shape==(len(cases),7,m.WIDTH) and w.shape==(m.WIDTH,len(weights)))
    check(0<=x.min()<=x.max()<=4 and abs(w).max()<=m.LIMIT and 4*m.WIDTH*m.LIMIT<2**63)
    check(0<=count.min()<=count.max()<=m.lines.TOTAL and m.lines.TOTAL*len(cases)<2**63)
    scores=x@w
    winners=scores.argmax(axis=1)
    totals=count[np.arange(len(cases))[:,None],winners].sum(axis=0).tolist()
    # Use original host ranking and the full integer matrix on both endpoints and a middle head.
    for j in sorted({0,len(weights)//2,len(weights)-1}):
        direct=m.evaluate(cases,weights[j],True)["hits"]
        check(sum(direct.values())==totals[j])
    return totals


def paired(rows,original,selection,labels):
    check(len(rows)==len(labels)>0)
    def sample(indices):
        subset=[rows[i] for i in indices]
        return dict(n=len(subset),mean=str(Fraction(sum(subset),len(subset))),
                    wins=sum(x>original for x in subset),ties=subset.count(original),
                    losses=sum(x<original for x in subset))
    data=dict(baseline=original,uniform=sample(range(len(rows))),best=max(rows),worst=min(rows),
              order=root(rows))
    for name,j in selection.items():
        control=None if j is None else sample(i for i,v in enumerate(labels) if v==labels[j])
        data[name]=dict(adopt=j is not None,hits=original if j is None else rows[j],matched=control)
    return data


def measure(models,cases):
    base,offers,labels,selection=models
    weights=sorted(set(base.values())|{w for seq in offers.values() for w in seq})
    positions={w:i for i,w in enumerate(weights)}
    first=cases[0]
    check(all(c.label()==first.label() for c in cases))
    minimal=m.minimal(first.mode)
    values=batch(cases,weights+[minimal])
    scores={w:values[i] for w,i in positions.items()}
    pairs={}
    for (i,j),seq in offers.items():
        pairs[f"{i}/{j}"]=paired([scores[w] for w in seq],scores[base[i]],selection[i,j],labels)
    return dict(mass=sum(c.mass for c in cases),cap=sum(max(c.counts) for c in cases),
                states=len(cases),heads=len(weights),minimal=values[-1],pairs=pairs)


def run(repo):
    start=a.tick()
    receipt,models,times=f.run(repo)
    raw=(f.HERE/"selection.json").read_bytes()
    check(json.loads(encoded(receipt))==json.loads(raw))
    stamp=a.tick()
    env=m.lines.u.environment(repo)
    groups=defaultdict(list)
    for literal in (False,True):
        for c in m.examples(env,literal):
            if len(c.state.seen)==3:
                label=c.label()[:-2]+("/literal" if literal else "/canonical")
                groups[label].append(c)
    check(len(groups)==6)
    table={k:measure(models,items) for k,items in groups.items()}
    check(all(v["minimal"]==v["cap"] for k,v in table.items() if k.endswith("/canonical")))
    return dict(selection=sha256(raw).hexdigest(),scores=table),dict(replay=times,
                score=a.elapsed(stamp),total=a.elapsed(start))


if __name__=="__main__":
    m.p.emit(*run(Path(sys.argv[2])),Path(sys.argv[1]))
