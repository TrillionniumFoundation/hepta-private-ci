"""Train each endpoint only on its partition. The router gets one observed delta per dev position."""
from hashlib import sha256
import json
from pathlib import Path
import sys

import numpy as np

from compact import D,Q,RIDGE,development,moments,q24
from learned_local import NODES,encode,need,packed,probe,verify
from prefix import DOMAINS

SEEDS = tuple(range(641,673))
HERE = Path(__file__).resolve().parent


def footprint(x):
    return sha256(x.astype("<i8").tobytes()).hexdigest()


def branches(data):
    all_stats = moments(data.x,data.y,data.actions)
    parts = [moments(data.x[data.group%4==i],data.y[data.group%4==i],data.actions) for i in NODES]
    need(np.array_equal(sum(parts),all_stats),"partitions")
    eye = RIDGE*np.eye(D)
    heads = [q24(np.linalg.solve(v[:D]+eye,v[D:].T)) for v in [*parts,all_stats]]
    return heads,[footprint(v) for v in parts]


def infer(x,groups,weights):
    scores = np.stack([x.astype("<i8")@w for w in weights],axis=1)
    ids = np.arange(len(x))
    home = groups%4
    y = scores.argmax(axis=2)
    local = y[ids,home]
    top = np.sort(scores[ids,home],axis=1)
    low = 5*(top[:,-1]-top[:,-2])<=Q
    need(np.all(x[:,33]+x[:,34]==1),"role")
    keys = 32*x[:,34].astype(int)+2*local+low
    return dict(node=home,keys=keys,own=local,choices=y[:,:4],joint=y[:,4],
                ensemble=scores[:,:4].sum(axis=1).argmax(axis=1))


def schedule(data,tag,seed):
    return np.asarray([probe(seed,tag,g%4,j,g,trial,k)
                       for j,g,trial,k in zip(data.teacher,data.group,data.trial,data.step,strict=True)])


def records(data,obs,contacts):
    packets = [[] for i in NODES]
    for p in range(len(data.y)):
        i,k = int(obs["node"][p]),int(obs["keys"][p])
        local = int(obs["own"][p]==data.y[p])
        for j in (NODES if contacts is None else (int(contacts[p]),)):
            if i!=j:
                diff = int(obs["choices"][p,j]==data.y[p])-local
                packets[i].append((int(data.group[p]),k,j,diff))
    return [encode(i,v) for i,v in enumerate(packets)]


def joined(nodes,kind):
    return "".join(p["tables"][kind] for p in nodes)


def derive(domain,train,dev):
    need(set(dev.teacher)=={0,1,2} and not set(train.group)&set(dev.group),"dev partition")
    heads,mats = branches(train)
    obs = infer(dev.x,dev.group,heads)
    all_nodes = [verify(p) for p in records(dev,obs,None)]
    versions = []
    for seed in SEEDS:
        attempted = schedule(dev,domain,seed)
        streams = records(dev,obs,attempted)
        endpoints = [verify(p) for p in streams]
        need(sum(p["rows"] for p in endpoints)==len(dev.y),"one visit")
        versions.append(joined(endpoints,"safe"))
        if seed==SEEDS[0]:
            primary,wire = endpoints,streams
    report = dict(domain=domain,seed=list(SEEDS),dev=len(dev.y),train=len(train.y),
                  dev_groups=len(np.unique(dev.group)),matrices=mats,heads=[footprint(w) for w in heads],
                  primary=primary,versions=versions,all_development=joined(all_nodes,"safe"))
    return report,wire


if __name__=="__main__":
    out = Path(sys.argv[2])
    out.mkdir(mode=0o700)
    for domain in DOMAINS:
        _,train,dev = development(Path(sys.argv[1]),domain)
        lock,wire = derive(domain,train,dev)
        (out/("learned_dev_"+domain+".json")).write_bytes(packed(lock)+b"\n")
        for i,p in enumerate(wire):
            (out/f"{domain}_{i}.packet").write_bytes(p)
