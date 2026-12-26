"""Counterfactual calculator kept separate from the observation-only learner."""
from collections import defaultdict
from fractions import Fraction as Q
from hashlib import sha256
import json
from pathlib import Path
import sys

import numpy as np

import shadow as s
import observed_replay as source
from observed import require,G
from observed_replay import numbers,HERE

STATE = np.arange(4)[:,None,None]
I = np.arange(4)


def table(episodes):
    n = np.array([len(ep) for ep in episodes],np.int64)
    require(n.shape==(4,) and n.min()>0 and n.max()<=127)
    bins = np.zeros((4,4,4,8),np.int64)
    for i,ep in enumerate(episodes):
        for t,x in enumerate(ep):
            for j in source.o.base.OTHER[i]:
                bins[x&3,i,j,t%8] += source.o.base.hit(x,i,j)
    scopes = {d:np.stack([bins[:,:,:,k::d].sum(-1) for k in range(d)],axis=-1)
              for d in (1,2,4,8)}
    return n,bins.sum(-1),scopes


def serve(item,main,shadow,phase,d):
    n,all_scores,scopes = item
    require(phase.shape==(len(main[0]),4) and phase.dtype.kind in "iu"
            and phase.min()>=0 and phase.max()<=7)
    fixed = np.broadcast_to(n,phase.shape)
    home = G[main]
    actual = all_scores[STATE,I,home].sum(0)
    u = phase%d
    chosen = scopes[d][STATE,I,home,u]
    alt = scopes[d][STATE,I,shadow,u]
    queries = ((fixed+d-1-u)//d).sum(1)
    return s.encode(fixed,alt-chosen,d),(actual/fixed).mean(1),actual.sum(1),queries,(actual==fixed).sum(1)


def sample(records,tickets,phases,coins,d,rate):
    agent = s.Observer(tickets.shape[-1],d,rate)
    total = np.zeros((4,agent.n))
    trace = sha256()
    for step,(item,tic,u,coin) in enumerate(zip(records,tickets,phases,coins,strict=True)):
        g,extra = agent.choose(tic,coin)
        message,*stats = serve(item,g,extra,u,d)
        total += np.asarray(stats)
        trace.update(g.astype(np.uint8).tobytes())
        trace.update(message)
        agent.learn(step,message)
    total[0] /= len(records)
    info = dict(mean=round(float(total[0].mean()),10),hits=int(total[1].sum()),
                shadow=int(total[2].sum()),perfect=int(total[3].sum()),
                norm=round(float(agent.norm.mean()/agent.step),10),trace=trace.hexdigest())
    return total,info


def inputs(cache):
    old = json.loads((HERE/"swap_score.json").read_bytes())["test"]
    for k in sorted(old):
        eps = source.data.tape.read(cache/("block2"+k))
        require(source.data.digest(eps)==old[k]["source"] and len(eps)%4==0)
        records = [table(eps[t:t+4]) for t in range(0,len(eps),4)]
        yield k,records


def run(cache,n=1024):
    primary = np.random.Generator(np.random.PCG64(source.o.SEED))
    extra = np.random.Generator(np.random.PCG64(s.SEED))
    baseline = json.loads((HERE/"observed.json").read_bytes())
    full = json.loads((HERE/"adapt_graph.json").read_bytes())["panels"]
    stage = json.loads((HERE/"swap_score.json").read_bytes())["test"]
    by_key,rows = defaultdict(list),{}
    for k,items in inputs(cache):
        steps = len(items)
        tic = primary.random((steps,4,n))
        u = extra.integers(8,size=(steps,n,4))
        coins = extra.integers(2,size=(steps,4,n,4))
        row = {}
        for method,d,rate in s.SPECS:
            total,row[method] = sample(items,tic,u,coins,d,rate)
            by_key[method].append(total)
        # Reconstruct the paired one-read control on the very same random path.
        eps = source.data.tape.read(cache/("block2"+k))
        past = [source.public_batch(eps[j:j+4]) for j in range(0,len(eps),4)]
        ctrl,info = source.simulate("history",past,tic)
        require(info==baseline["panels"][k]["history"])
        by_key["observed"].append([ctrl])
        for method in ("start","swap","full","feedback"):
            by_key[method].append([np.full(n,baseline["panels"][k]["reference"][method])])
        rows[k] = row
    values = {k:np.stack(v)[:,0].reshape(6,4,n).mean(1) for k,v in by_key.items()}
    averages = {k:x.mean(0) for k,x in values.items()}
    groups = [{k:round(float(x[i].mean()),10) for k,x in values.items()} for i in range(6)]
    conditions = [g["quarter"]>max(g["start"],g["swap"]) for g in groups]
    margin = averages["quarter"]-(averages["start"]+averages["feedback"])/2
    ref = sum(Q(p["values"]["start"][1],9) for p in stage.values())
    all_hits = sum(Q(p["models"]["fast"]["hits"]) for p in full.values())
    events = sum(p["events"] for p in full.values())
    costs = {}
    for method,d,rate in s.SPECS:
        count = np.stack(by_key[method]).sum(0)
        cost = (count[1].mean()-float(ref))/count[2].mean()
        extra_cost = (float(all_hits)-count[1].mean())/(2*events-count[2].mean())
        costs[method] = dict(hits=numbers(count[1]),queries=numbers(count[2]),
                             perfect=int(count[3].sum()),break_even=round(float(cost),10),
                             parity=round(float(extra_cost),10))
    return dict(n=n,events=events,bytes=sum(p["tasks"]*20 for p in full.values()),panels=rows,
                costs=costs,groups=groups,scenario=conditions,means={k:numbers(v) for k,v in averages.items()},
                differences={k:numbers(averages["quarter"]-v) for k,v in averages.items() if k!="quarter"},
                halfway=numbers(margin),passed=bool(all(conditions) and margin.mean()>=0),production=False)


if __name__=="__main__":
    print(json.dumps(run(Path(sys.argv[1])),sort_keys=True,separators=(",",":")))
