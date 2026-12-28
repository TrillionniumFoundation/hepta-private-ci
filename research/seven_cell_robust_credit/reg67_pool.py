"""Finite precision, equal-information prediction with immutable pending actions."""
from hashlib import sha256
import json
from pathlib import Path
from lineage_arithmetic import sealed_load
from lineage_source import check,digest,wire

ROOT=Path(__file__).resolve().parent
U=1<<16
W=1<<28
CAP=2*W
T=1<<16
BAD=2**64-1
PIN="7e73dc81c9d56b6a75a3b2ac4fb1bebf4e2c183aaca58f9ad4fb8fbb8135a061"


def load(folder):
    raw=(folder/"manifest.json").read_bytes()
    check(raw==(ROOT/"reg67_native.json").read_bytes() and sha256(raw).hexdigest()==PIN)
    handles=[]
    fn={}
    for name,item in json.loads(raw)["artifacts"].items():
        check(sha256((ROOT/item["source"]).read_bytes()).hexdigest()==item["source_sha256"])
        fn.update(sealed_load(folder/(name+".so"),item,handles,{name:{"mixmean":2,"poolstep":4}[name]}))
    return handles,fn["mixmean"],fn["poolstep"]


class Pool:
    def __init__(self,functions,names):
        self.handles,self.mean,self.step=functions
        self.names=tuple(names)
        k=len(names)
        check(k in (2,4,8,16) and k==len(set(names)))
        check(all(type(name) is str and name for name in names))
        self.weights=(W//k,)*k
        self.round=0
        self.pending=None
        self.ceiling=W
        self.loss=[0]*(k+1)

    def propose(self,expert_q16):
        check(self.pending is None and self.round<T and tuple(expert_q16)==self.names)
        p=tuple(expert_q16.values())
        check(all(type(x) is int and 0<=x<=U for x in p))
        w=sum(self.weights)
        check(0<w<=self.ceiling<=CAP)
        s=sum(x*y for x,y in zip(self.weights,p,strict=True))
        q=self.mean(w,s)
        check(q==(2*s+w)//(2*w))
        self.pending=(q,p)
        return q

    def observe(self,label):
        check(self.pending is not None and type(label) is int and label in (0,1))
        q,ps=self.pending
        next_weights=[]
        for w,p in zip(self.weights,ps,strict=True):
            updated=self.step(w,q,p,label)
            exact=w*(2*U*U+(q-U*label)*(q-p))
            check(updated==-(-exact//(2*U*U)) and 1<=updated<=CAP)
            next_weights.append(updated)
        self.ceiling+=self.ceiling//(4*U)+len(ps)
        check(sum(next_weights)<=self.ceiling<CAP)
        self.weights=tuple(next_weights)
        self.round+=1
        self.loss=[v+(x-label*U)**2 for v,x in zip(self.loss,(q,*ps),strict=True)]
        self.pending=None
