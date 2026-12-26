"""Evaluation starts only after the complete account-level model sequence has been verified."""
from fractions import Fraction as F
from hashlib import sha256
import json
from pathlib import Path
import sys

import numpy as np

from . import train as t

v, l, check = t.v,t.l,t.check
MAIN = "partial/own"


def paired(a,b,draws):
    keys = sorted(a)
    check(len(keys)==23 and set(keys)==set(b))
    delta = [a[k]-b[k] for k in keys]
    mean = sum(delta)/len(delta)
    ci = np.quantile(np.array(delta,float)[draws].mean(1),[.025,.975])
    return dict(exact=str(mean),delta=float(mean),ci=ci.tolist(),
                wins=sum(x>0 for x in delta),losses=sum(x<0 for x in delta))


def path(items):
    values = [F(x["exact"]) for x in items]
    return dict(length=len(values),net=list(map(float,values)),
                hits=[x["hit"] for x in items],extra=[x["extra"] for x in items],
                missing=[x["missing"] for x in items],
                falls=sum(x>y for x,y in zip(values,values[1:])),
                rises=sum(x<y for x,y in zip(values,values[1:])),
                low=str(min(values)),high=str(max(values)))


def run(repo):
    lock,(streams,episodes,test) = t.build(repo)
    check(lock==json.loads((t.HERE/"lock.json").read_bytes()))
    old = json.loads((l.prior.HERE/"results.json").read_bytes())
    owners = {task:c.owner for task,c in test.items()}
    data = v.response(episodes,owners)
    ids = sorted(set(owners.values()))
    check(len(ids)==23 and len(owners)==33)
    finals, histories, individual = {},{},{}
    cache = {}
    for mode,history in streams.items():
        for arm in v.ROUTES:
            key = mode+"/"+arm
            steps = []
            for model in history:
                marker = (l.summary(model),arm)
                if marker not in cache:
                    cache[marker] = v.collect(data,ids,[model]*len(ids),arm)
                summary,by_owner = cache[marker]
                steps.append(summary)
            finals[key],individual[key] = steps[-1],by_owner
            histories[key] = path(steps)
    for arm in v.ROUTES:
        start = "partial/"+arm
        for tag in ("reverse","duplicates","delayed"):
            check(finals[start]==finals[tag+"/"+arm])
        check(not any(histories["none/"+arm]["net"]))
    for arm in ("own","pooled"):
        full = finals["all/"+arm]
        check(full["exact"]==old["overall"]["scores"][arm]["exact"])
        for name,values in full["by_teacher"].items():
            prior = old["panels"][name]["scores"][arm]
            check(values["exact"]==prior["exact"])
            check(all(prior["all"][k]==values[k] for k in v.FIELDS))
    draws = np.random.default_rng(24122600).integers(0,len(ids),size=(4000,len(ids)))
    comparison = {k:paired(individual[MAIN],scores,draws) for k,scores in individual.items()}
    checks = dict(gain_vs_pool=comparison["partial/pooled"]["ci"][0]>0,
                  gain_vs_none=comparison["none/own"]["ci"][0]>0,
                  no_decrease=histories[MAIN]["falls"]==0,
                  recovered=True,revocation=lock["streams"]["partial"]["withdrawal"]["empty_restored"])
    return dict(accounts=len(ids),tasks=len(owners),final=finals,paths=histories,comparison=comparison,
                checks=checks,main=MAIN,distinct_scores=len(cache),
                sources={k:sha256((t.HERE/k).read_bytes()).hexdigest() for k in ("live.py","lock.json")})


if __name__ == "__main__":
    print(json.dumps(run(Path(sys.argv[1])),sort_keys=True,indent=2,allow_nan=False))
