"""Counterfactual ceilings conditional on the registered training support."""
from collections import Counter,defaultdict
from fractions import Fraction as F
from hashlib import sha256
import json
from pathlib import Path
import sys

from ..student_teacher_crossaccounts import solve as fair
from . import train as src

check,h,HERE = src.check,src.h,src.HERE
Z = F(0)


def histories(repo,d):
    traces,meter = src.t.s.replay(repo,d,False,src.identifiers)
    steps = Counter()
    previous = [{} for name in src.LEVELS]
    bins = [defaultdict(Counter) for name in src.LEVELS]
    for _,owner,runs in traces:
        for session in runs:
            for event in session:
                steps[owner] += 1
                before = None
                for j,key in enumerate(event.prediction):
                    check(previous[j].setdefault(key,before)==before)
                    bins[j][key][owner,event.truth>=2] += 1
                    before = key
    check(sum(steps.values())==meter["steps"])
    return steps,bins,meter


def matrix(groups,steps):
    keys = sorted(groups)
    counts = [sum(groups[k].values()) for k in keys]
    signed = []
    covered = []
    for owner,n in steps.items():
        amounts = [groups[k][owner,True] for k in keys]
        others = [groups[k][owner,False] for k in keys]
        signed.append([F(4*a-b,n) for a,b in zip(amounts,others,strict=True)])
        covered.append([F(a+b,n) for a,b in zip(amounts,others,strict=True)])
    weights = [sum(x,Z)/len(steps) for x in zip(*covered,strict=True)]
    check(sum(weights)==1)
    return keys,counts,weights,sorted(signed)


def solve(signed,rates):
    selected = [i for i,r in enumerate(rates) if r]
    columns = [[row[i]*rates[i] for i in selected] for row in signed]
    signature = fair.fingerprint([rates,columns])
    result = dict(proof=signature,matched=len(selected))
    if not selected:
        return dict(**result,gross=Z,fair=Z,primal=[],dual=[],beneficiaries=0)
    claim = fair.lp.audit(columns,fair.weights(len(signed)),False)
    return dict(**result,gross=claim["unrestricted"],fair=claim["mean"],
                primal=claim["primal"],dual=claim["dual"],beneficiaries=claim["benefiting"])


def sample(d,table,models,size):
    keys,counts,weights,rows = table
    outputs = {}
    for mode,idx in zip(src.MODES,(0,1,2,3+src.DOMAINS.index(d)),strict=True):
        rates = [F(models.get(k,[0]*5)[idx],size) for k in keys]
        terms = solve(rows,rates)
        outputs[mode] = dict(**terms,
              buckets=sum(rates,Z)/len(keys),
              pooled=fair.lp.dot(rates,counts)/sum(counts),
              account=fair.lp.dot(rates,weights))
    check(all(outputs[a]["fair"]>=outputs[b]["fair"] and
              outputs[a]["gross"]>=outputs[b]["gross"]
              for a,b in (("seen","positive"),("positive","distinct"),("positive","local"))))
    return outputs


def domain(repo,d,models,sizes,control):
    start = h.now()
    steps,layers,meter = histories(repo,d)
    reading = h.elapsed(start)
    tick = h.now()
    levels = {}
    for i,depth in enumerate(src.LEVELS):
        table = matrix(layers[i],steps)
        keys,_,_,rows = table
        unrestricted = solve(rows,[F(1)]*len(keys))
        if depth in ("H","R"):
            old = control["bounds"][depth]
            check(unrestricted["fair"]==F(old["mean"]) and unrestricted["gross"]==F(old["unrestricted"]))
            check(fair.fingerprint(rows)==old["coefficients"])
        samples = {}
        for k in range(4):
            cohort = k if d=="airline" else 3-k
            reports = sample(d,table,models[cohort][i],sizes[cohort])
            for mode,rep in reports.items():
                check(rep["fair"]<=unrestricted["fair"] and rep["gross"]<=unrestricted["gross"])
                if i:
                    prev = levels[src.LEVELS[i-1]]["profiles"][str(k)][mode]
                    check(prev["account"]>=rep["account"] and prev["pooled"]>=rep["pooled"])
            samples[str(k)] = reports
        levels[depth] = dict(entries=len(keys),all=unrestricted,profiles=samples)
    return dict(owners=len(steps),raw=meter,levels=levels),dict(reading=reading,lp=h.elapsed(tick))


def run(repo):
    files = {k:sha256((HERE/k).read_bytes()).hexdigest() for k in ("score.py","support.json")}
    prior = (fair.HERE/"results.json").read_bytes()
    files["accounts"] = sha256(prior).hexdigest()
    training,clock,models,sizes = src.run(repo)
    check(training==json.loads((HERE/"support.json").read_bytes()))
    times = dict(training=clock)
    output = {}
    for d in src.DOMAINS:
        output[d],times[d] = domain(repo,d,models,sizes,json.loads(prior)["domains"][d])
    return dict(files=files,domains=output),times


if __name__=="__main__":
    check(len(sys.argv)==3)
    result,times = run(Path(sys.argv[2]))
    with Path(sys.argv[1]).open("x") as f:
        print(json.dumps(times,sort_keys=True,indent=2),file=f)
    print(json.dumps(result,sort_keys=True,default=str,separators=(",",":")))
