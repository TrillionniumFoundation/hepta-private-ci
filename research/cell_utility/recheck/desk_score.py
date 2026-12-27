"""Evaluate full paths after checking all three training and decision locks."""
from collections import Counter
import json
import sys
from .desk_fit import freeze,HERE,episodes,collect,INDEX
from .wide_archive import digest
from .wide_peer import need


def simulate(policy,panel):
    need(len(policy)==480 and set(policy)<=set("01234"),"policy")
    groups = [[0]*3 for _ in range(6)]
    failures = [0]*5
    totals = [0]*5
    wins = []
    for group,path in episodes(panel):
        ok = True
        calls = 0
        for j,(card,want) in enumerate(path):
            got = int(policy[card])
            calls += got!=4
            if got!=want:
                ok = False
                failures[j] += 1
                break
        wins.append(ok)
        record = [1,int(ok),calls,int(not ok and got==4),j+1]
        for i,v in enumerate(record):
            totals[i] += v
            if i<3:
                groups[group][i] += v
    return wins,dict(groups=groups,first_error=failures,totals=totals)


def evaluate(a,fixture,d):
    tables,lock = freeze(a,fixture,d)
    need(lock==json.loads((HERE/"desk_cross_lock.json").read_bytes()),"lock")
    saved = d["rank_policies"]
    reports = d["rank_counts"]
    checks = 0
    for mask,arms in saved.items():
        for arm,policy in arms.items():
            for phase in ("length","novel"):
                need(simulate(policy,phase)[1]==reports[mask][arm][phase],"upstream path and cost")
                checks += 1
    for which in ("learnt","interaction"):
        tables[which] = saved["7"][which]
    panels = {}
    for phase in ("length","novel"):
        outcomes = {k:simulate(p,phase) for k,p in tables.items()}
        results = {}
        for key,(wins,detail) in outcomes.items():
            cases,hits,calls,early,steps = detail["totals"]
            need(cases==576 and sum(wins)==hits,"size")
            gains = {}
            for ref in ("set-70","learnt","interaction","set-77"):
                past = outcomes[ref][0]
                gains[ref] = [sum(w and not p for w,p in zip(wins,past)),
                              sum(p and not w for w,p in zip(wins,past))]
            results[key] = dict(hits=hits,calls=calls,stopped=early,steps=steps,net=100*hits-calls,
                                group=[x[1] for x in detail["groups"]],first=detail["first_error"],
                                delta=gains,wins=digest(wins))
        freq = Counter(v["hits"] for k,v in results.items() if k.startswith("perm-"))
        panels[phase] = dict(results=results,permutation=sorted(freq.items()))
    return dict(panels=panels,reference_checks=checks,reference_policies=len(saved)*7,
                settlement=False,executed_sdk=False)


if __name__=="__main__":
    print(json.dumps(evaluate(*collect(*sys.argv[1:])),sort_keys=True,indent=2))
