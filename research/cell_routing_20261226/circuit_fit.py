"""Finite routing search. Fitting uses demonstrations and its own recovery episodes only."""
from hashlib import sha256
import json
from pathlib import Path
import sys

import numpy as np

from prefix import HERE,require
from workflow_world import (CHUNK, CONTEXTS, Examples, Observations, PAIRS, QUERIES, STAGES,
                            USERS, WORLDS, World, rng, rollout)


def digest(v):
    return sha256(v).hexdigest()


def hist(data,locations):
    """All candidate coordinates for each context. Each row contributes once per candidate."""
    num = locations.shape[1]
    key = np.zeros((len(data.c),num),np.int64)
    for j in range(locations.shape[2]):
        v = data.x[np.arange(len(data.c))[:,None],locations[data.c,:,j]]
        key = key*4+v
    rows = 4**locations.shape[2]
    packed = ((data.c[:,None]*num+np.arange(num))*rows+key)*4+data.y[:,None]
    shape = (CONTEXTS,num,rows,4)
    return np.bincount(packed.ravel(),minlength=np.prod(shape)).reshape(shape)


def universal(coords):
    return np.broadcast_to(coords,(CONTEXTS,*coords.shape))


def route(h):
    votes = h.max(axis=3).sum(axis=2)
    order = np.argsort(-votes,axis=1,kind="stable")
    return order[:,0],order[:,1]


def sparse(h,chosen):
    # No unselected feature is used at prediction time.
    lookup = h[np.arange(CONTEXTS),chosen].argmax(axis=2)
    links = PAIRS[chosen]
    def call(c,x):
        a,b = links[c]
        return lookup[c,4*x[:,a]+x[:,b]]
    return call


def sample_corrections(world,base):
    bank = world.draw(True)
    choose = rng(world.index,5)
    current = base.copy()
    extra = []
    total = {}
    for first in range(0,QUERIES,CHUNK):
        sl = slice(first,first+CHUNK)
        observed = Observations(bank.values[sl],bank.fault[sl])
        policy = sparse(current,route(current)[0])
        info,add = rollout(world,observed,policy,True,choose)
        for k,v in info.items():
            total[k] = total.get(k,0)+v
        extra.append(add)
        current += hist(add,universal(PAIRS))
    labels = Examples.join(extra)
    require(len(labels.c)==QUERIES and
            np.array_equal(current,base+hist(labels,universal(PAIRS))),"correction budget")
    return labels,total


def snapshot(world):
    corpus = world.demonstrations()
    per = 8*STAGES
    by = [hist(corpus.take(slice(j*per,(j+1)*per)),universal(PAIRS)) for j in range(16)]
    stored = {}
    for size in USERS:
        rows = corpus.take(slice(0,size*per))
        h = sum(by[:size])
        require(np.array_equal(h,hist(rows,universal(PAIRS))),"duplicate participant")
        stored[f"n{size}"] = rows
    initial = stored["n8"]
    corrections,episodes = sample_corrections(world,sum(by[:8]))
    for arm,extra in (("normal",world.extra(False)),("visited",corrections),
                      ("balanced",world.extra(True))):
        stored[arm] = Examples.join([initial,extra])
    # Freeze each deployable table. Known-coordinates policies are diagnostic only.
    models = {}
    for name,data in stored.items():
        h = hist(data,universal(PAIRS))
        pick,alt = route(h)
        models[name+"_pairs"] = h
        models[name+"_single"] = hist(data,universal(np.arange(8)[:,None]))
        models[name+"_privileged"] = hist(data,world.inputs[:,None,:])
        models[name+"_pick"] = pick
        models[name+"_alternative"] = alt
    models["random"] = rng(world.index,6).integers(len(PAIRS),size=CONTEXTS)
    return models,{"rollout":episodes,"asked":np.bincount(corrections.c,minlength=6).tolist()}


def hash_models(models):
    h = sha256()
    for key,m in sorted(models.items()):
        h.update((key+" "+str(m.shape)+"\n").encode())
        h.update(m.astype("<i8").tobytes())
    return h.hexdigest()


def fit(folder,dest):
    folder.mkdir(exist_ok=False)
    report = {"files":{f:digest((HERE/f).read_bytes()) for f in
                        ("CIRCUIT_PLAN.md","workflow_world.py","circuit_fit.py","circuit_eval.py")}}
    for order in (2,3):
        panel = []
        for j in range(WORLDS):
            m,r = snapshot(World(j,order))
            np.savez_compressed(folder/f"w{order}_{j}.npz",**m)
            r["id"] = hash_models(m)
            panel.append(r)
        report[str(order)] = panel
    with dest.open("x") as f:
        print(json.dumps(report,sort_keys=True,separators=(",",":")),file=f)


if __name__=="__main__":
    fit(*(Path(a) for a in sys.argv[1:]))
