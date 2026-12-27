"""Finite identification for a balanced four-tool teaching batch.

No phrase list, decomposition, test groups, answer masks or template indices
are arguments of the learner. All candidates are untrusted suggestions.
"""
from collections import Counter
from itertools import combinations,permutations
from hashlib import sha256
import numpy as np
from .wide_peer import BITS,need
from .wide_archive import matrix


VALID = {x:x.bit_count() for x in range(16) if 1<=x.bit_count()<=2}
BATCH = sum(VALID.values())


def worlds(xs):
    """Enumerate assignments supported by at least one column per atom."""
    need(len(xs)==BATCH and all(type(x) is int and 0<x<1<<BITS for x in xs),"batch")
    columns = {sum(((v>>k)&1)<<i for i,v in enumerate(xs)) for k in range(BITS)}
    pool = sorted(c for c in columns if c.bit_count()==7)
    out = set()
    for group in combinations(pool,4):
        if any((a&b).bit_count()!=2 for a,b in combinations(group,2)):
            continue
        rows = tuple(sum(((v>>i)&1)<<j for j,v in enumerate(group)) for i in range(BATCH))
        if Counter(rows)!=VALID:
            continue
        for order in permutations((1,2,4,8)):
            transform = {x:sum(b for j,b in enumerate(order) if (x>>j)&1) for x in VALID}
            out.add(tuple(transform[v] for v in rows))
    return sorted(out),len(pool)


def evidence(row):
    need(all(type(v) is int and 0<=v<16 and type(ok) is bool for v,ok in row),"format")
    yes = {v for v,ok in row if ok}
    no = {v for v,ok in row if not ok}
    if len(yes)>1 or not yes<=VALID.keys() or yes&no:
        return set(),set(),True
    return yes,no,False


def identify(space,logs,active,mode):
    need(type(active) is int and 0<=active<8 and len(logs)==BATCH and all(len(r)==3 for r in logs),"log")
    need(mode in ("raw","pass","both"),"mode")
    info = [evidence([e for j,e in enumerate(row) if active>>j&1]) for row in logs]
    direct = [next(iter(a)) if a else 0 for a,b,c in info]
    feasible = []
    conflict = any(c for a,b,c in info)
    if mode!="raw" and not conflict:
        feasible = [w for w in space if all((not a or y in a) and (mode=="pass" or y not in b)
                                          for y,(a,b,_) in zip(w,info,strict=True))]
    if not feasible:
        return direct,dict(direct=sum(map(bool,direct)),bits=4*sum(map(bool,direct)),compatible=0,
                           conflict=conflict or mode!="raw")
    bits = 0
    full = []
    for column in zip(*feasible,strict=True):
        possible = set(column)
        full.append(column[0] if len(possible)==1 else 0)
        bits += sum(len({v>>i&1 for v in possible})==1 for i in range(4))
    need(all(not v or v==x for v,x in zip(direct,full)) and (active or bits==0),"sound")
    return full,dict(direct=sum(map(bool,direct)),bits=bits,compatible=len(feasible),conflict=False)


def predict(x,labels,queries):
    use = [j for j,y in enumerate(labels) if y]
    if not use:
        return bytes(len(queries))
    a = x[use]
    y = np.array([[float(labels[j]>>c&1) for c in range(4)] for j in use])
    scores = (queries@a.T)@np.linalg.solve(a@a.T+4*np.eye(len(y)),y)
    emit = np.rint(scores*2**24)>=2**23
    return np.sum(emit*(1<<np.arange(4)),axis=1).astype("u1").tobytes()


def learn(bits,logs,questions):
    need(len(bits)==len(logs)==128 and len(questions)==512,"size")
    x,q = matrix(bits),matrix(questions)
    spaces = [worlds(bits[j:j+BATCH]) for j in range(0,128,BATCH)]
    actions,arms = {},{}
    for method in ("raw","pass","both"):
        for mask in range(8):
            name = method+str(mask)
            labels,details,online = [],[],b""
            for k,(space,count) in enumerate(spaces):
                start = k*BATCH
                end = start+BATCH
                online += predict(x,labels,x[start:end])
                ys,d = identify(space,logs[start:end],mask,method)
                labels.extend(ys)
                details.append(dict(d,full=sum(map(bool,ys))))
            held = predict(x,labels,q)
            actions[name] = (labels,online,held)
            arms[name] = dict(labels=sha256(bytes(labels)).hexdigest(),online=sha256(online).hexdigest(),
                              held=sha256(held).hexdigest(),batches=details,count=sum(map(bool,labels)),
                              bits=sum(d["bits"] for d in details),calls=sum(c.bit_count() for c in held))
    return actions,dict(arms=arms,spaces=[dict(columns=n,assignments=len(s)) for s,n in spaces])
