"""Recompute from scratch after each support receipt and each loss of support."""
from itertools import permutations
import json
import sys
import numpy as np
from .mass_bank import Bank
from .mass_clock import solve,apply
from .mass_score import choice,decision,HERE
from .mass_inputs import data,admit,need,code,T,digest


def orderings(y,lang,f):
    i,_ = admit(y,lang,f)
    for name,ids in (("forward",i),("reverse",i[::-1]),
                     ("endpoint",sorted(i,key=lambda j:(lang[j],j)))):
        yield name,[(int(k),s) for k in ids for s in (1,2,4) if f[k,1]&s]


def run(root):
    need(choice(root)==["unit",.25,.5],"kernel lock")
    x,y,lang,owner,f,_ = data(root,True)
    ref = json.loads((HERE/"mass_score.json").read_bytes())["rows"]
    stats = {}
    worst = 0.
    least = float("inf")
    checked = decisions = 0
    for name,rows in orderings(y,lang,f):
        bank = Bank()
        active = set()
        log = []
        def audit():
            nonlocal checked,worst,least,decisions
            checked += 1
            ix = sorted({k for k,s in active})
            expected = {k:sum(s for j,s in active if j==k) for k in ix}
            need({k:r[2] for k,r in bank.items.items()}==expected,"receipt set")
            z = x[ix]
            labels = y[ix]
            count = np.bincount(labels,minlength=60)
            need(np.array_equal(bank.count,count),"histogram")
            truth = solve(z,labels)
            w = bank.weights()
            error = float(np.abs(truth-w).max())
            worst = max(worst,error)
            least = min(least,bank.minimum)
            need(error<1.e-10,"weight mismatch")
            if ix:
                pred = bank.decide(x)
                reference = apply(truth,x)
                need(np.array_equal(pred,reference),"choices")
                log.append(decision(pred))
                decisions += T
            else:
                log.append(None)
        for k,s in rows:
            bank.receive(k,x[k],int(y[k]),s)
            active.add((k,s))
            audit()
        need(len(rows)==130 and len(bank.items)==114,"support")
        changes = {}
        for seq in permutations((1,2,4)):
            retained = 7
            for source in seq:
                for k,s in rows:
                    if s==source:
                        bank.remove(k,s)
                        active.remove((k,s))
                        audit()
                retained ^= source
                if retained:
                    need(log[-1]==ref[f"selected_15_{retained}"]["decision"],"withdrawal lock")
                else:
                    need(not bank.items and not bank.count.any(),"empty")
                changes.setdefault(str(retained),set()).add(len(bank.items))
            for k,s in rows:
                bank.receive(k,x[k],int(y[k]),s)
                active.add((k,s))
                audit()
            need(log[-1]==ref["selected_15_7"]["decision"],"restore")
        need(all(len(v)==1 for v in changes.values()),"withdraw order")
        stats[name] = dict(log=digest(log),positions=len(log),remaining={k:min(v) for k,v in changes.items()})
    return dict(orders=stats,checked=checked,decisions=decisions,max_abs=worst,min_denominator=least)


if __name__=="__main__":
    print(code(run(sys.argv[1])))
