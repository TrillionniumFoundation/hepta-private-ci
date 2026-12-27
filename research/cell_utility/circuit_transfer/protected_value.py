"""Revalue all teacher subsets under the fixed protected edit, including distribution changes."""
from pathlib import Path
from itertools import permutations
from math import lcm
from fractions import Fraction as Q
import json
import os
import sys
import numpy as np
import allocation as alloc
import compile_edit as c
p,m,check = c.p,c.m,c.check


def accuracy(acts,old,tests):
    out = {}
    offset = 0
    for name,(x,y,lang) in tests.items():
        score = {i:v[offset:offset+len(x)]==y for i,v in acts.items()}
        sums = {str(i):np.bincount(lang[ok],minlength=10).tolist() for i,ok in score.items()}
        check(sums["7"]==old["scores"][name]["solve"]["lang"])
        check(sums["0"]==old["scores"][name]["parent"]["lang"])
        edges = {}
        for a in range(8):
            for bit in alloc.BITS:
                if a&bit:
                    continue
                b = a|bit
                rise,fall = score[b]&~score[a],score[a]&~score[b]
                gain = np.array(sums[str(b)])-sums[str(a)]
                check(sum(gain)==rise.sum()-fall.sum())
                pair = [[int(z[lang<4].sum()),int(z[lang>=4].sum())] for z in (rise,fall)]
                edges[str(a)+">"+str(b)] = dict(wins=pair[0],losses=pair[1],gain=gain.tolist())
        fresh = [sum(sums[str(i)][4:]) for i in range(8)]
        pathway = []
        for order in permutations(alloc.BITS):
            a = 0
            steps = []
            for bit in order:
                steps.append(fresh[a|bit]-fresh[a])
                a |= bit
            pathway.append(steps)
        out[name] = dict(fresh_size=int(sum(lang>=4)),scores=sums,edges=edges,
                         monotone=sum(min(vals)>=0 for vals in pathway),paths=pathway,
                         min_language=[min(np.array(sums[str(i)])[4:]-np.array(sums["0"])[4:]).item()
                                       for i in range(8)])
        offset += len(x)
    check(all(offset==len(z) for z in acts.values()))
    return out


def guarantees(rows):
    # Normalize each panel to the same number of new-language requests before combining.
    count = lcm(*(d["fresh_size"] for d in rows.values()))
    allv = {}
    result = {}
    for name,row in rows.items():
        s = row["scores"]
        v = [sum(s[str(i)][4:])-sum(s["0"][4:]) for i in range(8)]
        allv[name] = [x*(count//row["fresh_size"]) for x in v]
        result[name] = alloc.assess(v)
    floor = [min(vals) for vals in zip(*allv.values())]
    outside = [max(0,max(vals)) for vals in zip(*allv.values())]
    levels = []
    for j,t in enumerate(alloc.floors(floor)):
        budget = t[7]
        alpha,share,gap = alloc.cover(outside,budget)
        def unit(x):
            return str(Q(1000*x,count))
        check(all(alloc.amount(share,i)>=alpha*max(0,v[i])
                  for v in allv.values() for i in range(1,7)))
        check(all(sum(share)<=max(0,v[i]) for v in allv.values() for i in range(8) if (7^i).bit_count()<=j))
        levels.append(dict(budget_per_thousand=unit(budget),fraction=str(alpha),
                           shortfall_per_thousand=unit(gap),share_per_thousand=[unit(u) for u in share]))
    return dict(by_panel=result,common_units=count,low=floor,high=outside,common=levels)


def report(base,supp,more,seal):
    data = p.r.t.inputs(base,supp)
    feat,masks,_,y,_ = p.r.panel(data)
    _,_,old,prior,tests = p.setup(base,supp,more)
    frozen = c.cache(old)
    old_scores = old@(2*prior)
    q = np.vstack([x for x,_,_ in tests.values()])
    actions,sizes = {},{}
    max_score_error = max_old_error = 0.
    for i in range(8):
        active = [j for bit,j in zip(alloc.BITS,(1,2,0)) if i&bit]
        fit = np.flatnonzero(masks[active,1].any(axis=0))
        sizes[str(i)] = len(fit)
        if not active:
            actions[i] = m.top(q@(2*prior))
            continue
        scores = {}
        for k in ("dense","factor"):
            model = c.build(feat["e"][fit],y[fit],prior,frozen,k,"solve")
            kept = c.scores(old,model,k)
            max_old_error = max(max_old_error,float(abs(kept-old_scores).max()))
            check(np.array_equal(m.top(kept),m.top(old_scores)))
            scores[k] = c.scores(q,model,k)
        check(np.array_equal(m.top(scores["factor"]),m.top(scores["dense"])))
        max_score_error = max(max_score_error,float(abs(scores["factor"]-scores["dense"]).max()))
        actions[i] = m.top(scores["factor"])
    check(max(max_score_error,max_old_error)<1e-8)
    encoded = {str(i):v.tolist() for i,v in actions.items()}
    with seal.open("xb") as f:
        f.write(m.encode(encoded))
        f.flush()
        os.fsync(f.fileno())
    prior = json.loads((m.HOME/"protected.json").read_bytes())
    rows = accuracy(actions,prior,tests)
    return dict(rows=rows,cost=guarantees(rows),sizes=sizes,digest=m.digest(encoded),
                max_error=max_score_error,max_drift=max_old_error,production=False,settlement=False)


if __name__=="__main__":
    print(m.encode(report(*map(Path,sys.argv[1:]))).decode())
