"""Train or evaluate the two registered gates. Held proportions are never selected."""
import json
from fractions import Fraction as F
from pathlib import Path
import sys

import numpy as np

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0,str(ROOT))
from routes import Weights, routing, partition, infer, locate, combine, area, diagonal, choose
from study import build, representations, check, write, verified, sha, digest, pool, path
from intervals import summarize, at, choose as scalar_choice

SPLITS = ("old","early")


def values(seq, scale):
    return [str(F(x,scale)) for x in seq]


def assess(panel, halves, weights, a, b, left, point, successful):
    x,y = [locate(seq,t) for seq,t in zip(halves,point,strict=True)]
    p = infer(a,b,left,point)
    old = a.argmax(axis=1)
    delta = (p==panel.y).astype(np.int64) - (old==panel.y).astype(np.int64)
    tasks,v = weights.gains(delta)
    check(v==combine(x,y) and tasks==tuple(i+j for i,j in zip(x.tasks,y.tasks,strict=True)),
          "independent action check")
    d = weights.deleted(x,y)
    report = dict(point=list(map(str,point)), gains=values(v,weights.scale),
                  delete_one=values(d,weights.scale), changes=int(np.sum(p!=old)),
                  prediction=digest(p.astype("<i8")))
    if successful is None:
        return report
    c,g,m,o = v
    report.update(passed=min(c+g,o)>=0 and m>0, strict=min(c,g,o)>=0 and m>0,
                  stable=min(d)>=0 and d[2]>0,
                  prefixes=pool(path(panel.y,p,s) for s in successful),
                  losses=[sum(u<0 for u in tasks[s]) for s in weights.blocks])
    return report


def analyze(panel, models, ref, lock=None, successful=None):
    training = lock is None
    check(training==(successful is None), "phase")
    weights = Weights(panel.teacher,panel.group)
    output = {}
    for arm,(m,w) in models.items():
        z = representations(panel,m.u,m.memory).astype(np.int64)
        a,b = z@m.old,z@w
        base = ref[arm]
        output[arm] = {}
        for kind in SPLITS:
            left = routing(a,panel.step,kind)
            halves, hashes = partition(a,b,left,panel,weights)
            grid = diagonal(halves,weights)
            check(len(grid)==base["cells"] and list(map(str,at(grid,F(base["chosen"]))))==base["gains"],
                  "scalar diagonal")
            record = dict(left=int(left.sum()), total=len(left), proof=hashes, sizes=list(map(len,halves)))
            if training:
                check(str(scalar_choice(grid))==base["chosen"] and summarize(grid,"dev")==base["valid"],
                      "original candidate")
                options = choose(halves,weights)
                record["feasible"] = {name:n for name,(p,n) in options.items()}
                points = {name:p for name,(p,n) in options.items()}
            else:
                check(summarize(grid,"held")==base["possible"], "original feasible set")
                record["feasible"] = area(halves)
                check(not base["possible"]["any"] or record["feasible"]["any"], "diagonal inclusion")
                points = {name:tuple(map(F,item["point"])) for name,item in lock[arm][kind]["models"].items()}
            record["models"] = {name:assess(panel,halves,weights,a,b,left,p,successful)
                                for name,p in points.items()}
            output[arm][kind] = record
    return output


def main(mode, root):
    ref = verified(root)
    from prefix import DOMAINS, load
    from compact import batch
    before = json.loads((ROOT/"mixture.json").read_bytes())
    check(all(sha(ROOT/p)==v for p,v in before["sources"].items()), "source drift")
    files = ("PLAN.md","routes.py","experiment.py","../mixture.json","../mixture_eval.json")
    report = {"sources":{p:sha(HERE/p) for p in files}}
    setups = {}
    for dom in DOMAINS:
        cols,dev,models = build(root,dom,ref[dom])
        setups[dom] = cols,models
        report[dom] = analyze(dev,models,before[dom])
        print("trained",dom,flush=True)
    if mode == "train":
        write(root/"split.json",report)
        return
    check(mode=="evaluate" and report==json.loads((HERE/"split.json").read_bytes()), "selection")
    target = {"selection":sha(HERE/"split.json")}
    past = json.loads((ROOT/"mixture_eval.json").read_bytes())
    for dom,(cols,models) in setups.items():
        record = load(root/"taudata",dom,("score",))
        q = batch(record,cols)
        finished = {(t,g,n):bool(y) for t,g,n,y in
                    zip(record.source,record.group,record.trial,record.success,strict=True)}
        cases = [s for s in q.blocks() if finished[q.teacher[s.start],q.group[s.start],q.trial[s.start]]]
        target[dom] = analyze(q,models,past[dom],report[dom],cases)
        print("scored",dom,flush=True)
    write(root/"split_eval.json",target)


if __name__ == "__main__":
    main(sys.argv[1], Path(sys.argv[2]).resolve())
