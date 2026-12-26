"""Exact finite arrival policies computed only from previous development scores."""
from itertools import permutations
from math import factorial
import json
from pathlib import Path
import sys

import numpy as np

from argument_model import pick,all_true
from argument_stage import load
from field_message import message,extend
from field_planes import Native,edit,PLANES,CELLS
from field_wire import verify,project,doc
from method_data import sha
from method_stage import sources
from prefix import require

MASK = 15
LOCK = ("arrival.py","ARRIVAL_PLAN.md","field_wire.py","field_receipts.json","field_fit1.json",
        "field_parts.json","field_message.py","field_planes.py","field_planes.cc","argument_stage.py")
POLICIES = ("expect","guard","greedy","fixed","all","reselect")


def panel(path,folder,lib,trial):
    d = load(path,"dev")
    require(len(d.call)==7666 and int(d.group.max())+1==2482,"previous observations")
    parts,_ = verify(folder,trial)
    idx,y = project(parts)
    native = Native(lib)
    codes = native.keys(extend(d,message(d.x,d.bound),"both").x)
    ref = doc("field_fit1")["models"]["both"]["selected"]
    size = [int(12*len(v)) for v in parts]
    num = 1+int(d.group.max())
    result = {}
    for mask in reversed(range(16)) if trial else range(16):
        stats = np.zeros((PLANES,CELLS,2),np.int64)
        if mask:
            stats.reshape(-1,2)[idx] = sum(y[j] for j in range(4) if mask>>j&1)
            w = edit(stats,ref["point"])
            p,ties = pick(native.score(codes,w),d.bound)
        else:
            p,ties = d.default,0
        correct = p==d.target
        hit = all_true(correct,d.field_end)&(d.extra==0)
        ok = np.bincount(d.group[d.call[~hit]],minlength=num)==0
        result[mask] = dict(requests=int(hit.sum()),fields=int(correct.sum()),perfect=int(ok.sum()),ties=ties,
                           bytes=sum(size[j] for j in range(4) if mask>>j&1),
                           decisions=sha((p-d.bound[:-1]).astype("<i4")))
    require((result[15]["requests"],result[15]["fields"],result[15]["ties"])==
            (ref["objects"],ref["correct"],ref["ties"]),"dev")
    return result


def submasks(seen):
    return [k for k in range(16) if k&seen==k]


def table(scores,weights,policy):
    """First utility, then negative ingress bytes. Unnormalized over all permutations under expect."""
    require(policy in ("expect","guard"),"policy")
    val,choice = {},{}
    for seen in range(15,-1,-1):
        remaining = [i for i in range(4) if seen>>i&1==0]
        for owned in submasks(seen):
            if seen==MASK:
                val[seen,owned] = (0,0)
                continue
            count = factorial(len(remaining)-1) if policy=="expect" else 1
            options = []
            for i in remaining:
                nxt = seen|1<<i
                def payoff(q):
                    a,b = val[nxt,q]
                    return a+count*scores[q],b-count*(weights[i] if q!=owned else 0)
                add = owned|1<<i
                take = payoff(add)>payoff(owned)
                q = add if take else owned
                choice[seen,owned,i] = q
                options.append(payoff(q))
            val[seen,owned] = tuple(map(sum,zip(*options))) if policy=="expect" else min(options)
    return val,choice


def best_subset(seen,scores,cost):
    return max(submasks(seen),key=lambda q:(scores[q],-cost[q],-q))


def plan(rows):
    quality = [rows[i]["requests"] for i in range(16)]
    cost = [rows[i]["bytes"] for i in range(16)]
    weights = [cost[1<<i] for i in range(4)]
    fixed = best_subset(MASK,quality,cost)
    t = {a:table(quality,weights,a) for a in POLICIES[:2]}
    visits = {}
    for policy in POLICIES:
        allroutes = []
        for order in permutations(range(4)):
            seen,owned = 0,0
            seq = []
            for i in order:
                new = seen|1<<i
                if policy in t:
                    q = t[policy][1][seen,owned,i]
                elif policy=="greedy":
                    add = owned|1<<i
                    q = add if quality[add]>quality[owned] else owned
                elif policy=="all":
                    q = new
                elif policy=="fixed":
                    q = new&fixed
                else:
                    q = best_subset(new,quality,cost)
                require(policy=="reselect" or q in (owned,owned|1<<i),"irreversible")
                seen,owned = new,q
                seq.append(q)
            allroutes.append(seq)
        visits[policy] = allroutes
    result = dict(fixed=fixed,observations=rows,visits=visits,dp={})
    for k,(v,m) in t.items():
        a = [(sum(quality[i] for i in seq),-cost[seq[-1]]) for seq in visits[k]]
        baseline = tuple(map(sum,zip(*a))) if k=="expect" else min(a)
        require(v[0,0]==baseline and len(v)==81 and len(m)==108,"all states")
        result["dp"][k] = dict(initial=v[0,0],values=[[*p,*v[p]] for p in sorted(v)],
                               choices=[[*p,m[p]] for p in sorted(m)])
    return result


if __name__=="__main__":
    rows = panel(*(Path(p) for p in sys.argv[1:4]),int(sys.argv[4]))
    print(json.dumps(dict(code=sources(LOCK),**plan(rows)),sort_keys=True,separators=(",",":")))
