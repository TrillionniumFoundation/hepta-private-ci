"""Audit the native policy at every prefix against all 1,024 complete decision tables."""
from collections import Counter
from itertools import product
import json
from pathlib import Path
import sys

import numpy as np

from episode_fit import GROUPS
from priced_audit import solve
from priced_transfer import streams
from sense_prepare import HERE,check,digest
from tandem import BAD,B,Core,Table,index,path,use

ALL = tuple(product((0,1),repeat=10))
POSITIONS = {v:i for i,v in enumerate(ALL)}
ACTIONS = np.array(ALL,dtype=np.int64).T.copy()


def boundaries(hw):
    count = 0
    for v in product((-B,-1,0,1,B),repeat=4):
        direct = [v[0]+v[2]+v[3]+max(0,v[1]),max(0,v[3])]
        check(hw.margin(*(z+B for z in v))==4*B+direct[0]-direct[1],"margin bound")
        for u in (0,1):
            final = hw.final(u,v[1]+B,v[3]+B)
            check(final==(int(v[1]>=0) if u else int(v[3]>0)),"second")
        count += 1
    for i,j in product((0,4*B-1,4*B,4*B+1,8*B),repeat=2):
        check(hw.initial(i,j)==int(i+j>8*B),"first")
    trials = [hw.margin(B,B,B,2*B+1),hw.margin(B,B,BAD,B),hw.initial(8*B+1,B),hw.initial(B,BAD),
              hw.final(2,B,B),hw.final(0,2*B+1,B),hw.final(1,0,BAD)]
    check(all(v==BAD for v in trials),"invalid")
    return dict(margins=count,initial=25,final=2*count,invalid=len(trials))


def online(core,episodes):
    sums = Counter()
    learner = Table(core)
    board = np.zeros(len(ALL),dtype=np.int64)
    for g in episodes:
        # Commit to all contingent actions before reading this episode.
        policies = learner.freeze()
        val = int(board.max())
        best = policies["joint"]
        check(board[POSITIONS[best]]==val==learner.score(best),"best at prefix")
        a,b,c,m,d,e = path(g)
        j = 2+index(a,b,c)
        u = ACTIONS[a]*b
        v = np.maximum(u,ACTIONS[j]) if d>0 else np.minimum(u,ACTIONS[j]) if d<0 else u
        utility = u*m+v*e
        sums.update(n=1,ceiling=int(utility.max()),free=max(0,m)+max(0,e),skip=0,
                    first_oracle=b*max(0,m),always=m+e,reverse=b*m+use(b,1-b,d)*e)
        for key,policy in policies.items():
            parent = policy[a]*b
            final = use(parent,policy[j],d)
            score = parent*m+final*e
            check(score==utility[POSITIONS[policy]],"realized")
            sums[key] += score
            sums[key+"_first"] += parent*m
            sums[key+"_changes"] += parent+(final!=parent)
            sums[key+"_adopt"] += parent
            sums[key+"_both"] += parent*(final!=parent)
        sums["different_offers"] += best[a]!=policies["greedy"][a]
        sums["different_first"] += b*(best[a]!=policies["greedy"][a])
        common = m*a*b
        orig = solve(g[:3]+g[-2:])
        check(orig["recovered"][0]==a*b,"controlled first")
        sums["priced"] += common+e*orig["recovered"][1]
        sums["priced_first"] += common
        sums["fixed_first_ceiling"] += common+max(e*use(a*b,q,d) for q in (0,1))
        sums["binary"] += common+e*use(a*b,int(a and (b or c)),1 if d>0 else -1)
        board += utility
        gap = int(board.max())-val-int(utility[POSITIONS[best]])
        check(gap>=0,"prefix maximum")
        sums["moves"] += gap>0
        sums["regret"] += gap
        learner.observe(g)
    fitted = learner.freeze()["joint"]
    score = np.fromiter((learner.score(v) for v in ALL),dtype=np.int64)
    check(np.array_equal(score,board),"all counterfactual totals")
    sums["best_fixed"] = int(board.max())
    check(sums["joint"]+sums["regret"]==sums["best_fixed"]==learner.score(fitted),"regret")
    check(sums["free"]>=sums["ceiling"]>=max(sums["best_fixed"],sums["fixed_first_ceiling"]),"ceiling")
    return sums


def study(core,repo):
    old = json.loads((HERE/"priced_transfer.json").read_bytes())["domains"]
    total = Counter()
    groups = {}
    for k in GROUPS:
        by_file = {}
        group = Counter()
        for oid,v in streams(k,repo):
            result = online(core,v)
            group.update(result)
            by_file[oid] = result
        past = old[k]["counts"]
        check(group["binary"]-group["priced_first"]==past["k0_old"],"binary")
        check(group["priced"]-group["priced_first"]==past["k0_new"],"priced")
        check(group["n"]==past["k0_n"],"length")
        total.update(group)
        groups[k] = dict(total=group,files=by_file)
    return dict(groups=groups,total=total,checks=boundaries(core),
                code={k:digest(HERE/k) for k in ("tandem_study.py","tandem_kernel.json","tandem.py",
                                                "priced_transfer.json","priced_transfer.py")})


if __name__=="__main__":
    core = Core(Path(sys.argv[1]))
    try:
        print(json.dumps(study(core,Path(sys.argv[2])),sort_keys=True,indent=2))
    finally:
        core.close()
