"""Counterfactual, integer-only audit, independent of the delayed score supervisor."""
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
import sys

from agentd_hia import PIN
from priced_cases import batch
from sense_prepare import HERE,check,digest


def solve(z):
    a,b,c,*rest,d,e = z
    k = len(rest)
    q = int(a>0)
    u = q*int(b>0)
    r = a+q*b+u*c+sum(rest)
    s = a+(2-q)*b+(1-u)*c+sum(rest)
    change = r*(4-q-u+k)+s*(1+q+u+k)
    offer = int(change>0)
    approve = int((offer-u)*d>0)
    v = offer if approve else u
    if u and not k:
        check(change==5*(a+b)+2*c,"counterexample condition")
    sequence = [1,0,q,0,u]+[1,0]*k+[offer,u,v]
    gains = [a,a,b,b,c]+[x for value in rest for x in (value,value)]+[d,d,e]
    raw = [((2048+g if j else 2048-g)<<20) for j,g in zip(sequence,gains,strict=True)]
    visits = k+5
    calls = 8+2*k
    counts = dict(acknowledged=calls,scored=calls,predict=2+2*u+approve,commit=visits,evaluate=2,reopened=1)
    if u+approve:
        counts["recover"] = u+approve
    return dict(actions=sequence,scores=raw,adopted=[u,approve],recovered=[u,v],counts=counts,
                rounds=[[q,0,raw[2],raw[3],u,u,raw[4]],[offer,u,raw[-3],raw[-2],approve,v,raw[-1]]])


def verify(key,rows,data):
    result = json.loads(data)
    check(result["package"]==PIN,"code")
    counts,flags = Counter(),Counter()
    cost,won,proposals = 0,0,0
    gains = []
    for z,item in zip(rows,result["records"],strict=True):
        check(item==solve(z),"signed path or recovery")
        f,s = item["adopted"]
        flags[str(f)+str(s)] += 1
        counts.update(item["counts"])
        final = item["recovered"][1]
        proposals += item["rounds"][1][0]
        won += int((z[-1]>0)==final)
        cost += (len(z)-5)*64
        gains.append(z[-1]*final-(len(z)-5)*64)
    return dict(n=len(rows),events=counts,history=flags,net=sum(gains),won=won,extra=cost,offers=proposals,
                receipts=sha256(data).hexdigest(),gains=gains if key=="known" else None)


def run(keys):
    bins,totals = {},Counter()
    for key,rows in batch():
        if keys and key not in keys:
            continue
        name = "smoke" if key=="steps" else key
        data = (HERE/f"priced_{name}.json").read_bytes()
        val = verify(key,rows,data)
        totals.update(val["events"])
        bins[key] = val
        if key=="known":
            baseline = json.loads((HERE/"cause_value_known.json").read_bytes())
            val["groups"] = []
            for k,z in enumerate(baseline["results"]):
                pay = val["gains"][7*k:7*k+7]
                gap = [p-b for p,b in zip(pay,z["values"],strict=True)]
                val["groups"].append(dict(k=k,net=sum(pay),binary=z["net"],change=gap))
    return dict(batches=bins,totals=totals,code={k:digest(HERE/k) for k in ("priced_cases.py",
                "priced_supervise.py","priced_audit.py","priced_bind.py","priced_trial.rs")})


if __name__=="__main__":
    print(json.dumps(run(sys.argv[1:]),sort_keys=True,indent=2))
