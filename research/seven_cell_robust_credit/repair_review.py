"""Reproduce all projection choices from an independent scalar GEPA current-best replay."""
from hashlib import sha256
import json
from pathlib import Path
import sys
from repair_search import HERE,PLAN,check,digest,dump,pin,read_tasks,sources


def score(pred,gold):
    both = pred.bit_count()+gold.bit_count()
    return 10000 if not both else 10000*(both-(pred^gold).bit_count())//both


def audit(rows,seed,mode,expected):
    n,w = len(rows),len(rows[0][0])
    start = (8,)*w
    errors = []
    for j in range(w):
        errors.append([frozenset(i for i,(vs,g,_) in enumerate(rows) if (vs[j]>=t)!=bool(g&(1<<j)))
                       for t in range(18)])
    def evaluate(table):
        answer = tuple(sum(2**j for j in range(w) if vs[j]>=table[j]) for vs,_,_ in rows)
        values = [score(answer[i],row[1]) for i,row in enumerate(rows)]
        matrix.update([answer])
        stream.update(bytes(table)+b"".join(x.to_bytes(2,"little") for x in values))
        tried.add(table)
        return values
    stream = sha256()
    tried,matrix = set(),set()
    parent,ledger = start,[]
    current = evaluate(parent)
    kept = 1
    scans = calls = fallbacks = 0
    def key(t):
        return sha256(bytes((seed,*t))).digest()
    for step in range(24):
        eligible = []
        for i,(v,g,_) in enumerate(rows):
            valid = sum(2**j for j,x in enumerate(v) if x>=0)
            if current[i]!=10000 and (g|valid)==valid:
                eligible.append((sha256(bytes([seed,step,i])).digest(),i))
        opts = []
        prior = [errors[j][u] for j,u in enumerate(parent)]
        original = set().union(*prior)
        for _,i in sorted(eligible)[:14]:
            votes,y,_ = rows[i]
            out = []
            for j,p in enumerate(parent):
                valid = [t for t in range(18) if (votes[j]>=t)==bool(y&(1<<j))]
                out.append(min(valid,key=lambda a:abs(a-p)))
                calls += votes[j]>=0
                scans += 1
            t = tuple(out)
            if t in tried:
                continue
            after = [errors[j][u] for j,u in enumerate(t)]
            damaged = set().union(*after)-original
            check(i not in set().union(*after),"target")
            # For every solved peer, a lost answer requires a disjoint interval in at least one tool.
            for peer in damaged:
                vs,gold,_ = rows[peer]
                check(any(((y^gold)>>j)&1 and (votes[j] if y&(1<<j) else vs[j])<=
                          (vs[j] if y&(1<<j) else votes[j]) for j in range(w)),"loss certificate")
            fixed = sum(len(u-v) for u,v in zip(prior,after,strict=True))
            diff = sum(map(len,after))-sum(map(len,prior))
            rank = (len(damaged),diff,-fixed) if mode=="preserve" else (current[i],)
            dist = sum(abs(x-z) for x,z in zip(t,parent,strict=True))
            opts.append((rank,dist,key(t),t,i))
        if not opts:
            fallbacks += 1
            for j,p in enumerate(parent):
                choices = [p+d for r in range(1,18) for d in (-r,r) if 0<=p+d<=17]
                for v in choices[:3]:
                    scans += 1
                    t = tuple(v if z==j else a for z,a in enumerate(parent))
                    if t in tried:
                        continue
                    old,new = prior[j],errors[j][v]
                    opts.append(((len(new)-len(old),-len(old-new)),0,key(t),t,-1))
        *_,chosen,i = min(opts)
        ledger.append([bytes(parent).hex(),bytes(chosen).hex(),i])
        trial = evaluate(chosen)
        if sum(trial)>sum(current):
            parent,current = chosen,trial
            kept += 1
    cost = expected["cost"]
    check(len(tried)==25 and len(matrix)==expected["distinct"],"candidate count")
    check(stream.hexdigest()==expected["stream"] and pin(dump(ledger))==expected["moves"],"ordered transcript")
    check(bytes(parent).hex()==expected["rule"] and sum(current)==expected["train"],"choice")
    check(cost["scans"]==scans and cost["retained"]==kept and cost["predictions"]==25*n,"counts")
    check(calls==expected["stats"]["project"] and fallbacks==expected["stats"].get("fallback",0),"kernel")
    return (scans,calls,fallbacks,len(matrix),kept)


def review(old,bench,train):
    rows = read_tasks(old,bench,"A")
    models = json.loads(train.read_bytes())
    check(models["plan"]==PLAN and models["code"]==sources(),"models")
    out = {}
    for name,data in rows.items():
        result = models["results"][name]
        out[name] = {}
        for key in ("preserve","worst"):
            check(len(result[key])==16,"seeds")
            runs = [audit(data,i,key,t) for i,t in enumerate(result[key])]
            fields = ("scans","project","fallback","matrices","kept")
            stats = {k:sum(z) for k,z in zip(fields,zip(*runs,strict=True),strict=True)}
            out[name][key] = dict(stats,total=len(runs),trials=pin(dump(runs)))
    return dict(code=digest(HERE/"repair_review.py"),model=digest(train),results=out)


if __name__=="__main__":
    print(json.dumps(review(*map(Path,sys.argv[1:])),sort_keys=True,indent=2))
