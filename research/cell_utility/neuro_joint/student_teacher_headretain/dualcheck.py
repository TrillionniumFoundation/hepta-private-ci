"""Check every exclusion using integer cuts and a separate signed-domain branch search."""
from collections import Counter
from functools import lru_cache
import json
from pathlib import Path
import sys

import numpy as np

from . import verify as v

g,r,c,m,check=v.g,v.r,v.c,v.m,v.check


def masks(line):
    return sum(1<<(2*j+int(coefficient<0)) for j,coefficient in enumerate(line) if coefficient)


def cuts(terms,a,h,bases):
    check(terms and all(type(i) is int and type(count) is int and 0<=i<len(a) and count>0
                        for i,count in terms))
    coeff=[sum(int(w)*int(column[i]) for i,w in terms) for column in a.T]
    rhs=sum(int(w)*int(h[i]) for i,w in terms)
    tag=masks(coeff)
    check(tag)
    # Independent verification with Python integers. No assumption about LP tolerances.
    ids={k for k,x in enumerate(bases) if sum(v*int(x[j]) for j,v in enumerate(coeff) if v)<rhs}
    return tag,ids


def initial(a,h,bases,proofs):
    rows=[]
    for proof in proofs:
        for i,j in proof:
            check(0<=i<=j<len(a))
            rows.append((a[i]+a[j],h[i]+h[j]))
    rows.extend(zip(a,h,strict=True))
    pool=[set() for _ in bases]
    for line,rhs in rows:
        mask=masks(line)
        for idx in np.flatnonzero(bases@line<rhs):
            check(mask)
            pool[idx].add(mask)
    return pool


def simplify(required):
    # One hit in any retained subset suffices for each dropped superset.
    remaining=[]
    for k in sorted(set(required),key=lambda x:(x.bit_count(),x)):
        if not any(x&k==x for x in remaining):
            remaining.append(k)
    return tuple(remaining)


def exists(required,budget):
    @lru_cache(maxsize=120000)
    def visit(todo,quota):
        if not todo:
            return True
        if quota<=0 or not todo[0]:
            return False
        pack=used=0
        for k in todo:
            if not used&k:
                used|=k
                pack+=1
                if pack>quota:
                    return False
        smallest=todo[0]
        while smallest:
            chosen=smallest&-smallest
            smallest-=chosen
            reverse=1<<((chosen.bit_length()-1)^1)
            pending=[k&~reverse for k in todo if not k&chosen]
            if not pending:
                return True
            # Only order by size here. Canonical counterfactual is independent of the proposal LP.
            if visit(tuple(sorted(set(pending),key=lambda y:(y.bit_count(),y))),quota-1):
                return True
        return False
    value=visit(simplify(required),budget)
    return value,visit.cache_info().misses


def check_proposal(q,record,inputs,d,n):
    changed=[k for k,_ in record]
    check(len(changed)==len(set(changed))<=n)
    w=q.copy()
    for j,p in record:
        check(type(p) is int and 0<=j<85 and abs(p)<=g.CAP and p!=q[j])
        w[j]=p
    wanted=v.raw.rate(inputs,d[None,:])
    got=v.raw.rate(inputs,w[None,:])
    check(v.raw.matches(got,wanted).all())


def audit(info,prior,q,keys,d,n,limit):
    a,h,_=v.rows(keys,d)
    inputs=v.raw.blocks(keys)
    bases,freq=np.unique(q,axis=0,return_counts=True)
    obligations=initial(a,h,bases,prior["proofs"])
    next_index=0
    counts=Counter()
    effort=0
    for i,(record,weight) in enumerate(zip(info["verdicts"],freq,strict=True)):
        status,edit,start,end,_=record
        check(start==next_index and start<=end<=len(info["cuts"]) and end-start<=limit)
        for proof in info["cuts"][start:end]:
            key,affected=cuts(proof,a,h,bases)
            check(i in affected and key not in obligations[i])
            for j in affected:
                obligations[j].add(key)
        next_index=end
        counts[status]+=int(weight)
        if status=="head":
            check_proposal(bases[i],edit,inputs,d,n)
        else:
            check(edit is None and status in ("excluded","unknown","limit"))
            candidate,visits=exists(obligations[i],n)
            check(candidate==(status!="excluded"))
            effort+=visits
            if status=="limit":
                check(end-start==limit)
    check(counts==info["times"] and next_index==len(info["cuts"]))
    return dict(times=dict(counts),states=effort,added=next_index)


def run(repo,reference):
    stamp=c.tick()
    q=r.inputs(reference)
    cases=g.source.b.groups(repo)
    proof=(g.HERE/"dual.json").read_bytes()
    earlier=(g.HERE/"signed.json").read_bytes()
    result=json.loads(proof)
    old=json.loads(earlier)
    check((result["budget"],result["limit"],result["input"])==(11,64,g.sha256(earlier).hexdigest()))
    costs=dict(setup=c.time_since(stamp))
    reports={}
    for mode in m.MODES:
        now=c.tick()
        reports[mode]=audit(result["results"][mode],old[mode],q,r.keys_for(cases,mode),r.direction(mode),11,64)
        costs[mode]=c.time_since(now)
    costs["total"]=c.time_since(stamp)
    return dict(digest=g.sha256(proof).hexdigest(),bytes=len(proof),results=reports),costs


if __name__=="__main__":
    check(len(sys.argv)==4)
    m.p.emit(*run(*map(Path,sys.argv[2:])),Path(sys.argv[1]))
