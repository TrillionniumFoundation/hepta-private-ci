"""Separate first and second deletion tests and the downstream cost of their reserve paths."""
from collections import Counter
import json
from pathlib import Path
import sys

from panel_run import HERE,PHASES,check,digest,matrix,pin,tasks
from removal import Sensitivity


def column(rows):
    stats = [[0]*4 for _ in range(8)]
    influence = [Sensitivity() for _ in stats]
    balances = [4096]*8
    decisions = [Counter() for _ in balances]
    for a,b,c,d,e in rows:
        i = 4*(a>0)
        gap = 0
        cutoff = 0
        for k in (i+2,i+3):
            m,n,z,p = stats[k]
            gap += max(m+z+p,m+n+z+p)-max(0,p)
            cutoff = max(cutoff,influence[k].threshold(stats[k]))
        j = i+2*(b>0)+(c>0)
        _,n,_,p = stats[j]
        v = influence[j]
        for mode,funds in enumerate(balances):
            # Bits 0 and 1 apply each local removal test. Bit 2 applies the path reserve.
            safe = mode&4
            offer = gap>(cutoff if mode&1 else 0)
            start = offer and (not safe or funds>=2176)
            u = int(start and b>0)
            middle = funds+u*c
            ask = (n>=(-v.down if mode&2 else 0)) if u else (p>(v.up if mode&2 else 0))
            q = int(ask and (not safe or middle>=1088))
            end = min(u,q) if d<0 else max(u,q) if d>0 else u
            balances[mode] = middle+end*e
            if safe:
                check(middle>=1088*u and balances[mode]>=0,"reserve")
            x = decisions[mode]
            x["use1"] += u
            x["use2"] += end
            x["early"] += u*c
            x["late"] += end*e
            x["blocked1"] += int(offer and not start)
            x["blocked2"] += int(ask and not q)
        v.update(c,d,e)
        stats[j][0] += c
        stats[j][2+(d>0)-(d<0)] += e
    for cash,counts in zip(balances,decisions,strict=True):
        check(cash-4096==counts["early"]+counts["late"],"debits")
        counts["net"] = cash-4096
        counts["exhausted"] = int(cash<1088)
        counts["affected"] = int(bool(counts["blocked1"] or counts["blocked2"]))
    return decisions


def separate(s):
    a,b,c,d = (v["net"] for v in s)
    # Report both orders. Their average (a two-factor Shapley decomposition) may be half-integral.
    return dict(total=d-a,first_alone=b-a,first_after_second=d-c,second_alone=c-a,
                second_after_first=d-b,interaction=d+a-b-c,
                twice_first=b-a+d-c,twice_second=c-a+d-b)


def audit(repo,phase):
    ref = json.loads((HERE/f"panel_{phase}.json").read_bytes())
    groups = {}
    for name in PHASES[phase]:
        g = tasks(matrix(repo,name)[0])
        panel = ref["groups"][name]
        check(pin(g.tobytes())==panel["tasks"],"input")
        totals = [Counter() for _ in range(8)]
        for series in g.transpose(1,0,2):
            for s,v in zip(totals,column(series.tolist()),strict=True):
                s.update(v)
        for i,k in ((4,"reserve"),(7,"both")):
            for key in ("net","early","late","use1","use2","exhausted"):
                check(totals[i][key]==panel["totals"][k][key],"prior outputs")
        direct = separate(totals[:4])
        actual = separate(totals[4:])
        funding = actual["total"]-direct["total"]
        groups[name] = dict(unconstrained=direct,protected=actual,change_through_reserve=funding,
                            paths=totals)
    return dict(groups=groups,phase=phase,
                code={k:digest(HERE/k) for k in ("panel_run.py","removal.py","panel_effect.py",
                                                  f"panel_{phase}.json")})


if __name__=="__main__":
    print(json.dumps(audit(Path(sys.argv[1]),sys.argv[2]),sort_keys=True,indent=2))
