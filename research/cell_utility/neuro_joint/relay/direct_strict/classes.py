from collections import Counter,defaultdict

from stream_owner import require
from ..direct_matching.bounds import task
from ..direct_moments.replay import tick,delta


OBJECTIVES = ("strict_low","strict_high","partial_low","partial_high")


def aggregate(data):
    weights = defaultdict(Counter)
    complete = 0
    for w,keys,left,right,y,z in data:
        require(len(keys)==len(left)==len(right)==len(y)==len(z)==4 and w>0,"four trials")
        require(all(x is None or a is not None for x,a in zip(keys,left,strict=True)),"missing request")
        groups = defaultdict(list)
        for i,token in enumerate(left):
            groups[token].append(i)
        if None not in left and Counter(left)==Counter(right):
            complete += 1
        for token,indices in groups.items():
            key = keys[indices[0]]
            require(all(keys[j]==key for j in indices),"ambiguous class")
            if key is None:
                continue
            n = len(indices)
            s = sum(v for a,v in zip(right,z,strict=True) if a==token)
            m = right.count(token)
            r = min(n,m)
            cost = 10*sum(y[j] for j in indices)+n
            low = 10*max(0,r+s-m)-cost
            high = 10*(min(r,s)+n-r)-cost
            weights[key].update(n=n,missing=n-r,low=w*low,high=w*high)
    return dict(weights),complete


def witness(data,selected):
    possible = True
    matched = total = low = high = failures = 0
    for w,keys,left,right,y,z in data:
        g = [int(x in selected) for x in keys]
        checked = task(left,right,g,y,z)
        possible &= checked["feasible"]
        matched += checked["maximum"]
        total += sum(g)
        low += w*checked["partial"][0]
        high += w*checked["partial"][1]
        failures += int(not checked["feasible"])
    return dict(admissible=possible,maximum=matched,switches=total,low=low,high=high,
                impossible=failures,selected=len(selected))


def solve(data,trained=None):
    start = tick()
    weights,complete = aggregate(data)
    n = sum(a["n"] for a in weights.values())
    eligible = {k for k,v in weights.items() if not v["missing"]}
    denom = 40*sum(w for w,*_ in data)
    input_summary = dict(classes=len(weights),eligible=len(eligible),barred=len(weights)-len(eligible),
                         tasks=len(data),complete=complete,rows=4*len(data),available=n,
                         eligible_rows=sum(weights[k]["n"] for k in eligible),denominator=denom)
    selected,values = {},{}
    for name in OBJECTIVES:
        rule,tail = name.split("_")
        selected[name] = {k for k,v in weights.items()
                          if (rule=="partial" or k in eligible) and v[tail]>0}
        values[name] = sum(weights[k][tail] for k in selected[name])
    planned = tick()
    checked = {}
    for name,choice in selected.items():
        audit = witness(data,choice)
        rule,tail = name.split("_")
        require(audit[tail]==values[name] and (rule=="partial" or audit["admissible"]),"objective")
        checked[name] = dict(audit,units=values[name],gain=values[name]/denom)
    if trained is not None:
        chosen = set(weights)&trained
        actual = witness(data,chosen)
        require(actual["admissible"]==(chosen<=eligible),"training feasibility")
        for label in ("low","high"):
            require(actual[label]<=values["partial_"+label],"partial upper")
            if actual["admissible"]:
                require(actual[label]<=values["strict_"+label],"strict upper")
        checked["trained"] = actual
    data_out = dict(summary=input_summary,results=checked)
    return data_out,dict(optimize=delta(start,planned),verify=delta(planned,tick()))
