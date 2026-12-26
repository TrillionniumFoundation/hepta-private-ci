"""Verify positive-cycle exclusions and a realizable score table without running an optimizer."""
from collections import defaultdict,deque
from hashlib import sha256
from itertools import combinations
import json
from pathlib import Path
import sys

import numpy as np

from argument_eval import read
from argument_model import all_true,pick
from method_data import NONE,sha
from method_stage import sources
from prefix import require
from score_bound import active,make

FILES = ("SCORE_BOUND_PLAN.md","score_bound.py","score_verify.py","argument_eval.py","argument_model.py",
         "argument_eval1.json","argument_eval2.json")


def closure(edges):
    """Positive-cycle check via Boolean transitive closure, using bit rows."""
    raw = list(edges)
    keys = {a for i,j,t in raw for a in (i,j)}
    ix = dict(zip(sorted(keys),range(len(keys)),strict=True))
    reach = [1<<k for k in range(len(ix))]
    for i,j,t in raw:
        reach[ix[i]] |= 1<<ix[j]
    for k in range(len(ix)):
        for a in range(len(ix)):
            if reach[a]>>k&1:
                reach[a] |= reach[k]
    return any(t and (reach[ix[j]]>>ix[i]&1) for i,j,t in raw)


def certify(keys,weights,den,terms):
    """Each term proves that b classes in a small set have to lose all members."""
    require(type(den) is int and den>0 and type(terms) is list and len(keys)==len(weights),"denominator")
    spent = [0]*len(keys)
    tests,total = 0,0
    for row in terms:
        require(type(row) is list and len(row)==3,"term")
        q,b,p = row
        require(type(q) is type(b) is int and q>0 and type(p) is list and 1<=b<len(p)<=12 and
                all(type(k) is int and 0<=k<len(keys) for k in p) and p==sorted(set(p)),"integer weights")
        for sy in combinations(p,len(p)-b+1):
            require(closure(arc for j in sy for arc in keys[j]),"unproved loss")
            tests += 1
        for k in p:
            spent[k] += q
        total += b*q
    require(all(z<=den*w for z,w in zip(spent,weights,strict=True)),"overdrawn class")
    return dict(denominator=den,numerator=total,terms=len(terms),checks=tests,
                excluded=(total+den-1)//den)


def realize(items,n):
    """Integer longest improvements from a common zero source. Verify every retained edge."""
    require(not active(items,n),"retained cycle")
    adj = defaultdict(set)
    for edges in items.values():
        for i,j,t in edges:
            adj[i].add((j,t))
    q = deque(sorted(adj))
    pending = set(q)
    value = [0]*n
    while q:
        i = q.popleft()
        pending.remove(i)
        for j,t in adj.get(i,()):
            if value[j]<value[i]+t:
                value[j] = value[i]+t
                require(value[j]<n,"strict cycle")
                if j not in pending:
                    pending.add(j)
                    q.append(j)
    require(all(value[j]>=value[i]+t for ls in items.values() for i,j,t in ls),"score constraint")
    return np.array(value,dtype="<i4")


def replay(d,route,episode,score):
    # Construct keys via integer bit sums independently of the search code.
    raw = np.zeros(len(d.x),np.uint64)
    for j in reversed(range(d.x.shape[1])):
        raw <<= 1
        raw += d.x[:,j]
    keys = np.unique(raw)
    require(len(keys)==len(score),"key count")
    z = score[np.searchsorted(keys,raw)]
    a,_ = pick(z,d.bound)
    fields = all_true(a==d.target,d.field_end)&(d.extra==0)
    ref = d.chosen==d.truth[d.call]
    calls = np.flatnonzero(d.truth!=NONE)
    require(np.array_equal(d.call[ref],calls),"true calls")
    correct = route==d.truth
    correct[calls] &= fields[ref]
    if episode:
        good = np.bincount(d.group[~correct],minlength=int(d.group.max())+1)==0
    else:
        good = correct[calls]
    return set(np.flatnonzero(good).tolist())


def examine(d,route,ep,proof):
    require(set(proof)=={"drop","denominator","terms"},"proof format")
    u = make(d,route,ep)
    reduced = active(u.independent,u.nfeatures)
    ids = defaultdict(list)
    for k,pattern in reduced.items():
        require(set(pattern)<=set(u.independent[k]),"foreign arc")
        ids[pattern].append(k)
    keys = sorted(ids)
    result = certify(keys,[len(ids[k]) for k in keys],proof["denominator"],proof["terms"])
    dropped = proof["drop"]
    require(type(dropped) is list and all(type(k) is int and 0<=k<len(keys) for k in dropped)
            and dropped==sorted(set(dropped)),"dropped")
    bad = {i for k in dropped for i in ids[keys[k]]}
    remain = {k:v for k,v in u.independent.items() if k not in bad}
    score = realize(remain,u.nfeatures)
    achieved = replay(d,route,ep,score)
    high = len(u.independent)-result["excluded"]
    require(achieved==set(remain) and len(achieved)==high,"no common optimum")
    return dict(units=u.count,route=u.routed,covered=u.possible,tie_compatible=u.typed,
                individually_feasible=len(u.independent),active=len(reduced),classes=len(keys),bound=result,
                features=u.nfeatures,max_score=int(score.max()),scores=sha(score),optimum=high)


def verify(path,work,folder):
    d,pred,_ = read(path,work)
    result = {}
    pins = {}
    for level in ("dialogues","calls"):
        for kind,route in (("routed",pred),("given",d.truth)):
            name = f"score_{kind}_{level}.json"
            raw = (folder/name).read_bytes()
            pins[name] = sha256(raw).hexdigest()
            result[kind+"/"+level] = examine(d,route,level=="dialogues",json.loads(raw))
    return dict(inputs=sources(FILES),certificates=pins,results=result)


if __name__=="__main__":
    print(json.dumps(verify(*(Path(p) for p in sys.argv[1:])),indent=2,sort_keys=True))
