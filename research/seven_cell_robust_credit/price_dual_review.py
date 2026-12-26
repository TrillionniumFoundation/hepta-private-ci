"""Exact sweep of all action cells. Only needs the repository and standard library."""
from collections import Counter,defaultdict
from fractions import Fraction
import json
from math import gcd

from price_memory_review import FIXED,check,load,pin,records,total

LABELS = ("retention","coverage")


def scans(label):
    ref = records(label)
    best = min(FIXED,key=lambda k:(total(ref,k,0),-total(ref,k,1),k))
    counters = Counter()
    state = []
    deltas = defaultdict(list)
    anchors = {k:[] for k in ("zero","one","hits")}
    for w in range(3):
        report = load(f"price_dual_{label}{w}.json")
        check(report["kernel"]==pin("price_dual_kernel.json") and report["code"]==pin("price_dual.py"))
        check(report["label"]==label and report["wave"]==w and len(report["groups"])==10 and
              report["domain"]==31104)
        for g,row in enumerate(report["groups"]):
            j = w*10+g
            c = row["counts"]
            check(c["active"]+c["fixed"]==185 and c["keys"]==28*(c["probes"]+3*c["active"]))
            check(c["switch"]>=len(row["events"]) and c["probes"]%2==0)
            check(row["reads"]==ref[j]["G"][2] and len(row["trace"])==len(row["model"])==64)
            counters.update(c)
            for name in anchors:
                anchors[name].append(tuple(row["totals"][name]))
            state.append(anchors["zero"][-1])
            last = (Fraction(0),0)
            for m,n,s,dl,dh in row["events"]:
                check(n>0 and m>=0 and gcd(m,n)==1 and s in (0,1) and dh%2==0)
                key = Fraction(m,n),s
                check(key>last)
                deltas[key].append((j,dl,dh))
                last = key
    return dict(ref=ref,best=best,counts=counters,state=state,deltas=deltas,anchors=anchors)


def score(case,policy):
    ref = case["ref"]
    best = case["best"]
    result = [sum(col) for col in zip(*policy,strict=True)]
    check(len(policy)==30 and len(result)==2)
    wins = sum(k[0]<r["G"][0] for k,r in zip(policy,ref,strict=True))
    phase = [[sum(policy[j][c]-ref[j]["G"][c] for j in range(b,b+10)) for c in (0,1)]
             for b in (0,10,20)]
    require_hits = max(total(ref,"G",1),total(ref,best,1))
    loss_limit = total(ref,best,0)
    return dict(total=result,wins=wins,period_loss_hits=phase,passed=wins>=24 and
                all(v[0]<0 for v in phase) and result[0]<loss_limit and result[1]>=require_hits)


def sections(cases):
    edges = {Fraction(0),Fraction(1)}
    for item in cases.values():
        edges.update(k[0] for k in item["deltas"])
    for x in sorted(edges):
        for side in (0,1):
            for case in cases.values():
                policy = case["state"]
                for j,dl,dh in case["deltas"].get((x,side),()):
                    a,b = policy[j]
                    policy[j] = a+dl,b+dh
                    check(0<=a+dl<=185*10**6 and 0<=b+dh<=185*28)
                if not side and x in (0,1):
                    check(policy==case["anchors"]["one" if x else "zero"])
            yield "open" if side else "point",{k:v["state"] for k,v in cases.items()}
    yield "slope",{k:v["anchors"]["hits"] for k,v in cases.items()}


def review():
    cases = {k:scans(k) for k in LABELS}
    rows = {k:[] for k in cases}
    count = Counter()
    common = Counter()
    for kind,policies in sections(cases):
        count[kind] += 1
        for label,case in cases.items():
            rows[label].append((kind,score(case,policies[label])))
        common[kind] += int(all(v[-1][1]["passed"] for v in rows.values()))
    out = dict(cells=count,common_pass=common,
               max_common_wins=max(min(r[1]["wins"] for r in pair) for pair in zip(*rows.values(),strict=True)))
    for k,c in cases.items():
        values = [r for _,r in rows[k]]
        check(all(len(v)==30 for v in c["anchors"].values()))
        out[k] = dict(counts=c["counts"],events=sum(map(len,c["deltas"].values())),
                      best=c["best"],G=[total(c["ref"],"G",j) for j in (0,1)],
                      fixed=[total(c["ref"],c["best"],j) for j in (0,1)],
                      anchors={name:score(c,policy) for name,policy in c["anchors"].items()},
                      passed={kind:sum(r["passed"] for t,r in rows[k] if t==kind) for kind in count},
                      max_wins=max(v["wins"] for v in values),
                      min_loss=min(v["total"][0] for v in values),
                      max_hits=max(v["total"][1] for v in values))
    return out


if __name__=="__main__":
    print(json.dumps(review(),sort_keys=True,indent=2))
