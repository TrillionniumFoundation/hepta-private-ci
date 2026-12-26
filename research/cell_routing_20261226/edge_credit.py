"""Streams of observable requests. Parallel exact evaluation using one bit per policy."""
from dataclasses import replace
from fractions import Fraction as F

import numpy as np

from action_edge import ALL,BITS,K,MASKS,NAMES,WEIGHT,edge,live
from method_data import NONE,sha
from prefix import require

SEED = 52840
UNIVERSE = (1<<len(MASKS))-1
WANTS = tuple(int.from_bytes(np.packbits(BITS[:,k],bitorder="little").tobytes(),"little") for k in range(K))


def streams(group,c):
    return [np.flatnonzero(c.eligible&(group%4==i)) for i in range(4)]


def permit(keys,mask,initial=0):
    require(0<=initial<=6 and 0<=mask<=ALL,"initial")
    balance = initial
    answers = bytearray()
    for key in keys:
        k = int(key)
        require(0<=k<K,"bucket")
        balance = min(6,balance+1)
        allow = balance>=3 and ((mask>>k)&1)
        balance -= 3*allow
        answers.append(allow)
    return bytes([balance])+answers


def allow(c,groups,mask):
    use = np.zeros(len(c.key),bool)
    final = []
    for ix in streams(groups,c):
        raw = permit(c.key[ix],mask)
        final.append(raw[0])
        use[ix] = np.frombuffer(raw[1:],np.uint8)
        require(np.all(3*np.cumsum(use[ix])<=np.arange(1,len(ix)+1)),"prefix")
    return use,final


def run_live(d,c,head,use):
    require(use.dtype==bool and np.all(~use|c.eligible),"eligibility")
    patched = replace(c,weight=use.astype(np.int32))
    decisions,used = live(d.base,d.group,patched,head,1)
    require(np.array_equal(used,use),"actions")
    return decisions


def advance(state,k):
    a,b,c,d,e,f,g = state
    yes = WANTS[k]
    no = UNIVERSE^yes
    paid = (c|d|e|f|g)&yes
    return (c&yes,a|(d&yes),b|(e&yes),(c&no)|((f|g)&yes),d&no,e&no,(f|g)&no),paid


def increment(count,v):
    j = 0
    while v:
        if j==len(count):
            count.append(v)
            return
        carry = count[j]&v
        count[j] ^= v
        j += 1
        v = carry


def unpack(count):
    a = np.zeros(len(MASKS),np.int32)
    for j,v in enumerate(count):
        bit = np.frombuffer(v.to_bytes(len(MASKS)//8,"little"),np.uint8)
        a += np.unpackbits(bit,bitorder="little").astype(np.int32)<<j
    return a


def teacher(d,c,heads):
    ix = np.flatnonzero(c.eligible)
    a = {}
    for name,h in heads.items():
        y = c.baseline.copy()
        y[ix] = edge(d.base[ix],c.rel,d.prev[ix],h)
        a[name] = y
    return a


def sweep(groups,y,c,active):
    n = int(groups.max())+1
    call = y!=NONE
    impossible = (c.gate!=call)|(call&(~c.eligible)&(c.baseline!=y))
    clean = np.bincount(groups[impossible],minlength=n)==0
    ok = {name:[UNIVERSE if t else 0 for t in clean] for name in active}
    taken = []
    for ix in streams(groups,c):
        z = (UNIVERSE,0,0,0,0,0,0)
        for t in ix:
            z,p = advance(z,c.key[t])
            increment(taken,p)
            g = groups[t]
            if clean[g]:
                default = c.baseline[t]==y[t]
                for name,a in active.items():
                    if default and a[t]!=y[t]:
                        ok[name][g] &= UNIVERSE^p
                    if not default:
                        ok[name][g] &= p if a[t]==y[t] else 0
    reads = unpack(taken)
    budget = sum(len(ix)//3 for ix in streams(groups,c))
    require(reads[0]==0 and reads[-1]==budget and np.all(reads<=budget),"budget")
    complete = {}
    for name,values in ok.items():
        count = []
        for v in values:
            increment(count,v)
        complete[name] = unpack(count)
    return reads,complete


def summary(reads,quality):
    best = MASKS[quality==quality.max()]
    best = best[reads[best]==reads[best].min()]
    best = best[WEIGHT[best]==WEIGHT[best].min()]
    k = int(best.min())
    mean = lambda a:str(F(int(a.sum()),len(a)))
    return dict(selected=k,perfect=int(quality[k]),reads=int(reads[k]),open=int(quality[-1]),
                closed=int(quality[0]),budget=int(reads[-1]),uniform=dict(success=mean(quality),reads=mean(reads)),
                identities=[sha(reads),sha(quality)])
