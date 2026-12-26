"""Hindsight upper bounds for the fixed two-bit state and local user index."""
from collections import Counter
from fractions import Fraction as Q
from functools import lru_cache
import json
from pathlib import Path
import sys

import swap_fit as sw
from swap_fit import GRAPHS,V,check,data
from swap_data import HERE,tape

TERMS = ("free","degree","no_harm","sequence","deterministic","deployed","start")


def lives(pay,initial):
    return [g for g in GRAPHS if all(pay[i][g[i]]>=pay[i][initial[i]] for i in V)]


def evaluate(pay,replay):
    welfare = {g:sw.total(pay,g)/4 for g in GRAPHS}

    @lru_cache(None)
    def reachable(g):
        return max([welfare[g]]+[reachable(k) for k in sw.possible(pay,g)])

    tallies = Counter()
    out = Counter()
    for j,g in enumerate(GRAPHS):
        last = GRAPHS[replay[j][-1]]
        path = sw.converge(pay,g)
        row = [sw.total(pay,sw.greedy(pay))/4,max(welfare.values()),
               max(welfare[b] for b in lives(pay,g)),reachable(g),
               welfare[path[-1]],welfare[last],welfare[g]]
        check(row[:5]==sorted(row[:5],reverse=True) and row[4]>=row[-1] and row[1]>=row[5],"order")
        for k,n in zip(TERMS,row,strict=True):
            out[k] += n/9
        for i in V:
            if last[i]!=g[i]:
                d = pay[i][last[i]]-pay[i][g[i]]
                tallies["better" if d>0 else "worse" if d<0 else "equal"] += 1
        for a,b in zip(replay[j],replay[j][1:]):
            h,t = GRAPHS[a],GRAPHS[b]
            deltas = [pay[i][t[i]]-pay[i][h[i]] for i in V if t[i]!=h[i]]
            check(len(deltas)==2,"exchange")
            tallies["swaps"] += 1
            if min(deltas)<0:
                tallies["harm"] += 1
            if sum(deltas)<0:
                tallies["negative"] += 1
            if min(deltas)>=0 and max(deltas)>0:
                tallies["confirmed"] += 1
    return out,tallies


def group(episodes,lock,stored):
    check(stored["source"]==data.digest(episodes),"snapshot")
    scores,_ = sw.local(episodes)
    total,changes = Counter(),Counter()
    for j,pay in enumerate(scores):
        v,c = evaluate(pay,lock["paths"][j])
        total.update(v)
        changes.update(c)
    check(total["start"]==Q(stored["values"]["start"][0]) and
          total["deployed"]==Q(stored["values"]["swap"][0]),"observed")
    return dict(levels={k:str(total[k]) for k in TERMS},changes=dict(changes))


def run(cache):
    scores = json.loads((HERE/"swap_score.json").read_bytes())
    lock = json.loads((HERE/"swap_lock.json").read_bytes())
    result = {}
    for idx,stage in enumerate(("development","test"),start=1):
        rows = {}
        for k,record in scores[stage].items():
            episodes = tape.read(cache/("block"+str(idx)+k))
            rows[k] = group(episodes,lock[int(k[0])],record)
        result[stage] = rows
    return dict(panels=result,diagnostic=True,production=False)


if __name__=="__main__":
    print(json.dumps(run(Path(sys.argv[1])),sort_keys=True,separators=(",",":")))
