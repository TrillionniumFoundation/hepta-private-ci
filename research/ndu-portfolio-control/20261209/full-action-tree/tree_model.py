"""Exact empirical Bellman recursion from complete stopped-word interventions."""
from collections import defaultdict
from decimal import Decimal, localcontext
from fractions import Fraction as F
from functools import lru_cache
import hashlib
import json
import math
from pathlib import Path

import numpy as np


SCALE=10**15
EPS=F(1,SCALE)


def canonical(x):
    return json.dumps(x,sort_keys=True,separators=(",",":"))


def read(path):
    return json.loads(path.read_bytes())


def sha(path):
    with path.open("rb") as f:
        return hashlib.file_digest(f,"sha256").hexdigest()


def quantized_kernel(a,b):
    d=F(int(np.count_nonzero(a["text"]!=b["text"])))
    for k,scale in [("image",255),("video",255),("audio",32767)]:
        delta=a[k].astype(np.int64)-b[k].astype(np.int64)
        d+=F(int((delta*delta).sum(dtype=np.int64)),delta.size*scale*scale)
    with localcontext() as ctx:
        ctx.prec=50
        x=Decimal(d.numerator)/Decimal(d.denominator)
        s=sum((-x*r).exp() for r in (Decimal(50),Decimal(50)/9,Decimal(1)/2))
        return F(int((s*SCALE/3).to_integral_value()),SCALE)


class TreeModel:
    def __init__(self,root,fold):
        self.words=[tuple(w) for w in read(root/"words.json")]
        self.index={w:i for i,w in enumerate(self.words)}
        self.actions=tuple(w[0] for w in self.words if len(w)==1)
        self.cells=defaultdict(list)
        self.records=[]
        self.observations=[]
        self.kt=[]
        hashes=[]
        with np.load(root/"target.npz",allow_pickle=False) as f:
            target={k:f[k].copy() for k in f.files}
        for j in range(16):
            metadata=root/fold/f"seed-{j:02d}.json"
            rec=read(metadata)
            assert rec["scenario"]==j and rec["fold"]==fold
            hashes.append(sha(metadata))
            npz=root/fold/f"seed-{j:02d}-observations.npz"
            assert sha(npz)==rec["observations_sha256"]
            with np.load(npz,allow_pickle=False) as f:
                obs={k:f[k].copy() for k in f.files}
            self.observations.append(obs)
            self.records.append(rec["records"])
            target_values=[]
            for i,(word,v) in enumerate(zip(self.words,rec["records"],strict=True)):
                assert v["word_index"]==i and v["cost"]==65+sum(40 if a=="shared" else 25 for a in word)
                history=tuple(zip(word,v["events"],strict=True))
                self.cells[history].append(j)
                k=quantized_kernel({name:table[i] for name,table in obs.items()},target)
                assert abs(float(k)-v["k_target"])<3e-14
                target_values.append(k)
            self.kt.append(target_values)
        self.N=len(self.records)
        assert len(self.words)==156 and self.N==16
        assert self.cells[()]==list(range(self.N))
        self.depths=sorted(self.cells,key=lambda h:(-len(h),h))
        self.manifest=hashlib.sha256(canonical(hashes).encode()).hexdigest()
        self.edges={}
        for h,group in self.cells.items():
            if len(h)==3:
                continue
            for a in self.actions:
                child=[h+((a,b),) for b in (0,1)]
                populations=[self.cells.get(k,[]) for k in child]
                assert sorted(populations[0]+populations[1])==group
                self.edges[h,a]=[(k,F(len(pop),len(group))) for k,pop in zip(child,populations) if pop]

    def bellman(self,lam,fixed=None,training_table=None):
        values={}
        policy={}
        assert fixed is None or training_table is None
        for h in self.depths:
            word=tuple(a for a,b in h)
            i=self.index[word]
            group=self.cells[h]
            stop=sum(1/(1+self.kt[j][i]+lam*F(190-self.records[j][i]["cost"],190)) for j in group)/len(group)
            alternatives={"stop":stop}
            if len(h)<3:
                if fixed is not None:
                    actions=[fixed[len(h)]] if len(h)<len(fixed) else []
                elif training_table is not None:
                    a=training_table.get(canonical(h),"stop")
                    actions=[a] if a!="stop" else []
                else:
                    actions=self.actions
                for a in actions:
                    mean=sum(p*values[ch] for ch,p in self.edges[h,a])
                    alternatives[a]=mean/(1+mean/16)
            if fixed is not None:
                action=fixed[len(h)] if len(h)<len(fixed) else "stop"
            elif training_table is not None:
                action=training_table.get(canonical(h),"stop")
            else:
                action=min(alternatives,key=alternatives.get)
            policy[h]=action
            values[h]=alternatives[action]
        return values[()],policy

    def realize(self,table):
        selected=[]
        unseen=0
        for j in range(self.N):
            h=()
            while True:
                key=canonical(h)
                if key not in table:
                    unseen+=1
                action=table.get(key,"stop")
                if action=="stop":
                    break
                assert len(h)<3
                word=tuple(a for a,b in h)+(action,)
                v=self.records[j][self.index[word]]
                h=tuple(zip(word,v["events"],strict=True))
            selected.append(self.index[tuple(a for a,b in h)])
        return tuple(selected),unseen

    @lru_cache(maxsize=None)
    def cross(self,j,i,l,u):
        if j==l and i==u:
            return F(1)
        left={name:a[i] for name,a in self.observations[j].items()}
        right={name:a[u] for name,a in self.observations[l].items()}
        return quantized_kernel(left,right)

    def risk(self,ids):
        n=self.N
        pairs=sum(self.cross(j,ids[j],l,ids[l]) for j in range(n) for l in range(j))
        return (n+2*pairs)/(n*n)-2*sum(self.kt[j][i] for j,i in enumerate(ids))/n+1

    def describe(self,table):
        ids,unseen=self.realize(table)
        counts={str(d):sum(len(self.words[i])==d for i in ids) for d in range(4)}
        costs=[self.records[j][i]["cost"] for j,i in enumerate(ids)]
        return dict(selected_words=list(ids),unobserved_history_visits=unseen,stopped_lengths=counts,
                    mean_credits=sum(costs)/self.N,maximum_credits=max(costs),risk=self.risk(ids))


def json_table(policy):
    return {canonical(h):a for h,a in policy.items()}


def fixed_table(model,word):
    return {canonical(h):(word[len(h)] if len(h)<len(word) else "stop") for h in model.cells}


def value(w):
    return {"W":float(w),"U":float(1/w),"inverse_rational":str(w)}
