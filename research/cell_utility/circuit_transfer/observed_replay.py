"""Independent public replay, with the full masks held outside the selected-edge learner."""
from collections import defaultdict
from fractions import Fraction as Q
from hashlib import sha256
import json
from pathlib import Path
import sys

import numpy as np
import observed as o
from observed import require
import swap_data as data

HERE = Path(__file__).resolve().parent


def public_batch(episodes):
    count = np.zeros((4,4),np.int64)
    reward = np.zeros((4,9,4),np.int64)
    for i,episode in enumerate(episodes):
        for v in episode:
            state = v&3
            count[state,i] += 1
            reward[state,:,i] += [o.base.hit(v,i,j) for j in o.G[:,i].tolist()]
    return count,reward


def send(table,selected):
    count,reward = table
    return o.observed(reward[np.arange(4)[:,None],selected,:],count)


def numbers(x):
    return dict(mean=round(float(x.mean()),10),se=round(float(x.std(ddof=1)/np.sqrt(len(x))),10),
                low=round(float(np.quantile(x,.05)),10),high=round(float(np.quantile(x,.95)),10))


def simulate(method,tables,tickets):
    agent = o.Selected(method,tickets.shape[-1])
    total = np.zeros(agent.n)
    digest = sha256()
    for step,(data_row,ticket) in enumerate(zip(tables,tickets,strict=True)):
        indices = agent.choose(ticket)
        wire = send(data_row,indices)
        total += agent.learn(step,wire)
        digest.update(indices.astype(np.uint8).tobytes())
        digest.update(wire)
    scores = total/agent.round
    info = dict(**numbers(scores),mean_norm=round(float(agent.norm.mean()/agent.round),10),
                perfect=int(agent.full.sum()),trace=digest.hexdigest())
    return scores,info


def load(cache):
    scores = json.loads((HERE/"swap_score.json").read_bytes())["test"]
    ref = json.loads((HERE/"adapt_graph.json").read_bytes())["panels"]
    for k in sorted(scores):
        eps = data.tape.read(cache/("block2"+k))
        require(data.digest(eps)==scores[k]["source"])
        tables = [public_batch(eps[i:i+4]) for i in range(0,len(eps),4)]
        base = {s:float(Q(ref[k]["base"][s])) for s in ("start","swap","full")}
        base["feedback"] = float(Q(ref[k]["models"]["fast"]["mean"]))
        base["oracle"] = float(Q(ref[k]["oracle"]))
        mean = np.stack([(a/c.sum(0)).mean(-1) for c,a in tables]).mean(0)
        require(abs(mean.max(-1).sum()-base["oracle"])<1e-12
                and abs(mean.mean(-1).sum()-base["start"])<1e-12)
        yield k,tables,base


def run(cache,repeats=1024):
    rng = np.random.Generator(np.random.PCG64(o.SEED))
    values = defaultdict(list)
    panels = {}
    rows = messages = largest = 0
    for key,tables,base in load(cache):
        tickets = rng.random((len(tables),4,repeats))
        largest = max(largest,max(int(c.sum(0).max()) for c,_ in tables))
        rows += sum(int(c.sum()) for c,_ in tables)
        messages += len(tables)*32
        one = dict(t=len(tables),reference=base)
        for name in o.NAMES:
            sample,info = simulate(name,tables,tickets)
            values[name].append(sample)
            one[name] = info
        for name,x in base.items():
            values[name].append(np.full(repeats,x))
        panels[key] = one
    stack = {name:np.stack(v).reshape(6,4,repeats).mean(1) for name,v in values.items()}
    totals = {name:a.mean(0) for name,a in stack.items()}
    gaps = {name:numbers(totals["history"]-a) for name,a in totals.items() if name!="history"}
    groups = [{name:numbers(a[fold]) for name,a in stack.items()} for fold in range(6)]
    passed = [v["history"]["mean"]>max(v["swap"]["mean"],v["start"]["mean"]) for v in groups]
    halfway = totals["history"]-.5*(totals["start"]+totals["feedback"])
    return dict(steps=rows,extra=0,bytes=messages,n=repeats,longest=largest,
                panels=panels,groups=groups,gaps=gaps,scenario=passed,halfway=numbers(halfway),
                totals={name:numbers(v) for name,v in totals.items()},
                passed=bool(all(passed) and halfway.mean()>=0),production=False)


if __name__=="__main__":
    print(json.dumps(run(Path(sys.argv[1])),separators=(",",":"),sort_keys=True))
