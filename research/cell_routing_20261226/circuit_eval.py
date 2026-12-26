"""Read a locked learner, then draw fresh tasks. Main decisions use integer counts."""
import json
from pathlib import Path
import sys

import numpy as np

from circuit_fit import digest, hash_models, sparse
from prefix import HERE, require
from workflow_world import TASKS, PAIRS, USERS, WORLDS, World, rollout

VARIANTS = [f"n{k}" for k in USERS]+["normal","visited","balanced"]
POLICIES = ("pick","random","single","pooled","alternative","privileged")
READS = (1,1,8,28,1,1)
FIELDS = ("completed","steps","recovery","incorrect")


def combined(tables,coords):
    post = (tables+1)/(tables.sum(axis=-1,keepdims=True)+4)
    def call(c,x):
        key = np.zeros((len(x),len(coords)),int)
        for j in range(coords.shape[-1]):
            key = key*4+x[:,coords[:,j]]
        return post[c,np.arange(len(coords)),key].sum(axis=1).argmax(axis=1)
    return call


def known(h,ids):
    best = h[:,0].argmax(axis=2)
    def call(c,x):
        key = np.zeros(len(x),int)
        for i in ids[c]:
            key = 4*key+x[:,i]
        return best[c,key]
    return call


def evaluate(world,m):
    bank = world.draw(False)
    panel = {}
    for name in VARIANTS:
        h = m[name+"_pairs"]
        pick = m[name+"_pick"]
        runners = (sparse(h,pick),sparse(h,m["random"]),
                   combined(m[name+"_single"],np.arange(8)[:,None]),combined(h,PAIRS),
                   sparse(h,m[name+"_alternative"]),known(m[name+"_privileged"],world.inputs))
        exact = []
        if world.order==2:
            same = np.all(PAIRS[pick]==np.sort(world.inputs,axis=1),axis=1)
            exact = [int(same[j::2].sum()) for j in (0,1)]
        scores = []
        for fault in (False,True):
            rows = []
            for model in runners:
                r = rollout(world,bank,model,fault)
                require(r["tasks"]==TASKS and 0<=r["completed"]<=TASKS,"scoring")
                rows.append([r[f] for f in FIELDS])
            scores.append(rows)
        panel[name] = [exact,*scores]
    return panel


def decisions(panels):
    # Index 1 is ordinary, 2 fault. Position 0 within each model cell is successes.
    margins = []
    gains = []
    for p in panels:
        ordinary = [r[0] for r in p["n8"][1]]
        margins.append([ordinary[0]-v for v in ordinary[1:5]])
        gains.append(p["visited"][2][0][0]-p["normal"][2][0][0])
    columns = [sum(v) for v in zip(*margins,strict=True)]
    nwins = sum(min(d)>0 for d in margins)
    improves = sum(v>0 for v in gains)
    return {"route_sum":columns,"wins_all":nwins,"route_pass":min(columns)>0 and nwins>=28,
            "feedback_sum":sum(gains),"feedback_wins":improves,
            "feedback_pass":sum(gains)>0 and improves>=24}


def run(folder,registry,dest):
    b = registry.read_bytes()
    locked = json.loads(b)
    for f,h in locked["files"].items():
        require(digest((HERE/f).read_bytes())==h,"unregistered source")
    summary = {"registry":digest(b),"order":POLICIES,"reads":READS,"metrics":FIELDS,
               "schema":["correct normal/recovery pairs","ordinary","required recovery"]}
    dest.mkdir(exist_ok=False)
    for order in (2,3):
        panels = []
        for j in range(WORLDS):
            with np.load(folder/f"w{order}_{j}.npz",allow_pickle=False) as f:
                m = {k:f[k] for k in f.files}
            require(hash_models(m)==locked[str(order)][j]["id"],"model")
            panels.append(evaluate(World(j,order),m))
        if order==2:
            summary["primary"] = decisions(panels)
        compact = json.dumps(panels,sort_keys=True,separators=(",",":"))+"\n"
        (dest/f"order{order}.json").write_text(compact)
        summary[str(order)] = {"digest":digest(compact.encode()),"scores":{}}
        for name in VARIANTS:
            stats = np.array([p[name][1:] for p in panels]).sum(axis=0)
            exact = np.array([p[name][0] for p in panels]).sum(axis=0)
            summary[str(order)]["scores"][name] = [exact.tolist(),*stats.tolist()]
    (dest/"summary.json").write_text(json.dumps(summary,sort_keys=True,indent=2)+"\n")


if __name__=="__main__":
    run(*(Path(a) for a in sys.argv[1:]))
