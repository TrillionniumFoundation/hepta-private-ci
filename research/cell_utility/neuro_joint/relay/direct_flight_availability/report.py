"""Exact integer sums. Expected totals are returned in units of 1/256."""
import json
from .run import HERE
from .agent import RULES,FEES,FIELDS,weight,paths
from ..direct_flight_deadline.retire import KEYS


def expectations(observed,fee):
    out = []
    cases = [list(paths(k,fee)) for k in observed]
    for p in range(5):
        totals = {r:[0]*len(FIELDS) for r in RULES}
        fixed = hindsight = 0
        for group in cases:
            for availability,policies,a,b in group:
                mass = weight(availability,p)
                fixed += mass*a
                hindsight += mass*b
                for rule,(values,trace) in policies.items():
                    for j,v in enumerate(values):
                        totals[rule][j] += mass*v
        out.append(dict(p=p,totals=totals,fixed=fixed,hindsight=hindsight))
    return out


def sensitivity(observed,fee):
    bounds = {rule:[0,0,0,0] for rule in RULES}
    for trial in observed:
        cases = list(paths(trial,fee))
        for k in range(len(trial)+1):
            choices = [g for z,g,_,_ in cases if sum(z)==k]
            for rule in RULES:
                small = min(a[rule][0][0] for a in choices)
                large = max(a[rule][0][0] for a in choices)
                pair = bounds[rule]
                pair[0] += small<large
                pair[1] = max(pair[1],large-small)
                if k==len(trial)//2:
                    pair[2] += small
                    pair[3] += large
    return bounds


def report():
    data = json.loads((HERE/"results.json").read_bytes())
    for role in ("original","exchanged"):
        panels = data[role]["observed"]["panels"]
        for key in KEYS:
            for group in (panels[:1],panels[1:]):
                rows = [v["methods"][key]["rows"] for v in group]
                print(role,key,len(group),list(map(len,rows)),sum(1<<len(x) for x in rows))
                for fee in FEES:
                    print(fee,sensitivity(rows,fee))
                    for entry in expectations(rows,fee):
                        print(entry)


if __name__=="__main__":
    report()
