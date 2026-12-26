"""Score fixed models on new closed-loop episodes and the complete controlled input cube."""
from hashlib import sha256
import json
from pathlib import Path
import sys

import numpy as np

from grow_routes import classify
from growth_fit import CASES, FULL, METHODS, SIZES, signature
from growth_world import Laboratory
from prefix import HERE, require
from workflow_world import rollout


def parts(models,mode):
    groups = []
    for c in range(6):
        prefix = f"{mode}/{c}/"
        groups.append({k[len(prefix):]:v for k,v in models.items() if k.startswith(prefix)})
    return groups


def audit_support(world,models,cube):
    by = {2:[],3:[]}
    for c,m in enumerate(models):
        arity = int(world.arity[c])
        correct = set(m["ids"])==set(world.locations[c,:arity])
        compiled = "origin" in m
        row = [int(correct),int(compiled),int(np.sum(m["tab"]==-1))]
        if cube is not None:
            truth = world.response(c)(cube)
            wrong = int(np.sum(classify(m,"compiled",cube)!=truth))
            row.append(wrong)
        by[arity].append(row)
    return [np.array(by[k]).sum(axis=0).tolist() for k in (2,3)]


def score(world,model,cube):
    bank = world.fresh()
    panel = {}
    for mode in SIZES:
        heads = parts(model,mode)
        profile = audit_support(world,heads,cube if mode in FULL else None)
        methods = METHODS if mode in FULL else METHODS[:3]
        record = []
        for forced in (False,True):
            summary = []
            for name in methods:
                def policy(c,x):
                    return classify(heads[c],name,x)
                r = rollout(world,bank,policy,forced)
                summary.append([r[k] for k in ("completed","steps","recovery","incorrect")])
            record.append(summary)
        panel[mode] = [profile,*record]
    return panel


def summarize(panels):
    out = {}
    for mode in SIZES:
        out[mode] = [np.sum([p[mode][j] for p in panels],axis=0).tolist() for j in range(3)]
    return out


def contrast(panel):
    diffs = [[r["p43"][j][2][0]-r["p43"][j][1][0] for j in (1,2)] for r in panel]
    wins = sum(min(row)>0 for row in diffs)
    gains = list(map(sum,zip(*diffs,strict=True)))
    return {"sum":gains,"worlds_strictly_better_on_both":wins,
            "pass":min(gains)>0 and wins>=12}


def run(folder,lock):
    raw = lock.read_bytes()
    meta = json.loads(raw)
    for k,v in meta["code"].items():
        require(sha256((HERE/k).read_bytes()).hexdigest()==v,"source")
    cube = np.indices((4,)*8,dtype=np.int16).reshape(8,-1).T
    result = {"registry":sha256(raw).hexdigest(),"order":METHODS}
    for changed in (False,True):
        rows = []
        for j in range(CASES):
            key = f"{j}_{int(changed)}"
            with np.load(folder/(key+".npz"),allow_pickle=False) as f:
                m = {k:f[k] for k in f.files}
            require(signature(m)==meta[key],"model mismatch")
            r = score(Laboratory(j,changed),m,cube)
            rows.append(r)
        stats = summarize(rows)
        which = "counterexample" if changed else "composable"
        result[which] = {"summary":stats,"passive":contrast(rows),
                         "controlled_exact":stats["probe"][0][0][-1]==0 and
                         stats["probe"][0][1][-1]==(48*27*1024 if changed else 0),
                         "panels":rows}
    print(json.dumps(result,sort_keys=True,separators=(",",":")))


if __name__=="__main__":
    run(*(Path(p) for p in sys.argv[1:]))
