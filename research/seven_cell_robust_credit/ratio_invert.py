"""Normalize the original betting score at a fixed mean and invert at all registered looks."""
from copy import deepcopy
from fractions import Fraction as F
import json
from pathlib import Path

from scale_audit import check
from strong_effect import PLANS,UNIT,OUT

HERE = Path(__file__).resolve().parent
TRIALS = (
    ("plain","pairlog_result","population-1",6,[8192,32768,65536,131072],8),
    ("matched","strong_receipt","matched-terminal-1",11,[32768,65536,131072,262144],8),
    ("eighth","one_eighth_receipt","terminal-one-eighth-1",12,[32768,65536,131072,262144],12))
LAWS = ("learned","independent")


def read(name):
    return json.loads((HERE/(name+".json")).read_bytes())


def effect(m,n,k,d):
    x = (F(m,UNIT)-k)/n
    check(x>=0)
    a = t = F(1)
    for j in range(1,11):
        t *= x/j
        a += t
    # Rational upper and lower round to the same (downwards) tick.
    check(x<12)
    b = a+t*x/11/(1-x/12)
    u = d*(a-1)*OUT//1
    check(u==d*(b-1)*OUT//1)
    return u


def replay(raw,trial):
    key,_,ns,k,sizes,pmfs = trial
    check(raw["namespace"]=="hepta-seven-f6484b50/"+ns)
    ok = False
    minima = []
    for row,n in zip(raw["prefixes"],sizes):
        check(not ok and n==row["pairs"] and row["counts"]["complete_conditional_PMFs"]==n*pmfs)
        check(set(row["cert"])==set(LAWS))
        scores = []
        for law in LAWS:
            part = row["cert"][law]
            check(part["native_calls"]==9*n and part["pairs"]==n and set(part["groups"])==set(PLANS))
            for name,(a,cap,d,_) in PLANS.items():
                g = part["groups"][name]
                check(g["child"]==a and -UNIT<=g["worst_parent"]<=cap)
                m = g["log_lower"]
                check(len(m)==3 and all(type(t) is int for t in m))
                check((min(m)>=k*UNIT)==g["passed"])
                scores.extend(m)
            check(all(g["passed"] for g in part["groups"].values())==part["passed"])
        minima.append(min(scores))
        ok = minima[-1]>=k*UNIT
        check(row["passed"]==ok)
    check(ok and len(minima)==len(raw["prefixes"]))
    groups = {}
    for law in LAWS:
        for name,(a,cap,d,_) in PLANS.items():
            m = row["cert"][law]["groups"][name]["log_lower"]
            mean,calls,risk = [effect(u,n,k,D) for u,D in zip(m,(5,8,d),strict=True)]
            j = mean+risk//4+calls//100
            span = 1+F(cap,UNIT)
            vals = [mean,risk,calls,j]
            sensitivity = [2*span,40*span,12,12*span+F(12,100)]
            tv = [v//s for v,s in zip(vals,sensitivity,strict=True)]
            groups[name+"/"+law] = dict(floors=vals,tv=tv)
    vals = list(groups.values())
    return dict(pairs=n,k=k,minima=minima,groups=groups,
                minimum=[min(v["floors"][j] for v in vals) for j in range(4)],
                all_component_tv=min(min(v["tv"][:3]) for v in vals),
                all_utility_tv=min(v["tv"][3] for v in vals))


def audit():
    prior = read("strong_bound")
    rows = {}
    improved = bad = 0
    for trial in TRIALS:
        name,source = trial[:2]
        raw = read(source)
        rows[name] = replay(raw,trial)
        if name in ("plain","matched"):
            for key,row in rows[name]["groups"].items():
                for x,y in zip(row["floors"],prior[name]["groups"][key]["floors"],strict=True):
                    check(x>y)
                    improved += 1
        for edit in (lambda v:v.update(namespace="x"),
                     lambda v:v["prefixes"][-1].update(passed=False),
                     lambda v:v["prefixes"][0]["counts"].update(complete_conditional_PMFs=0),
                     lambda v:v["prefixes"].pop(),
                     lambda v:v["prefixes"].append(v["prefixes"][-1]),
                     lambda v:v["prefixes"][-1]["cert"]["independent"]["groups"]["ood"].update(child=0)):
            copy = deepcopy(raw)
            edit(copy)
            try:
                replay(copy,trial)
            except ValueError:
                bad += 1
            else:
                raise ValueError("missed negative")
    check(improved==48 and bad==18)
    return dict(**rows,scale=OUT,log_unit=UNIT,improved=improved,negatives=bad,labels=prior["labels"])


if __name__=="__main__":
    print(json.dumps(audit(),indent=2,sort_keys=True))
