"""Independent numerical audit on the pinned public projection. No native code, controller or SDK."""
from fractions import Fraction
import json
import math
from pathlib import Path
import sys

import numpy as np

from prefix import ACTIONS, DOMAINS, Q, root
from stream_owner import heads, require
from ..depth import features
from ..reader import catalog
from .models import MODELS, TARGETS, TEACHERS, load


def probability(rows):
    no, yes = map(int, rows)
    return math.floor(Fraction(Q*(yes+1), no+yes+2)+Fraction(1, 2))


def plain(domain, target, saved, archive):
    alias = ACTIONS[domain].index(next(iter(catalog(domain).values())))
    counts = np.zeros((5,2), dtype=np.int64)
    stats = np.zeros((2,65,65+len(ACTIONS[domain])), dtype=np.int64)
    for source in TEACHERS:
        if source != target:
            _, _, groups = load(archive, domain, source, "train")
            for (windows,) in groups:
                for batches in windows:
                    for depth, state, x, y in features(batches, alias):
                        m = stats[int(depth > 0)]
                        m[:, :65] += np.outer(x, x)
                        m[:, 65+alias*y] += x
                        counts[state, y] += 1
    require(counts.tolist() == saved["train"], "training matrix")
    weights = heads(stats)
    frozen = saved["cal"]
    solo = np.zeros((5,2), dtype=np.int64)
    _, _, groups = load(archive, domain, target, "calibrate")
    for trials in groups:
        for windows in trials:
            for batches in windows:
                for _, state, _, y in features(batches, alias):
                    solo[state, y] += 1
    require(solo.tolist() == frozen["counts"], "calibration matrix")

    _, _, groups = load(archive, domain, target, "test")
    for trials in groups:
        task = []
        for windows in trials:
            for batches in windows:
                for depth, state, x, y in features(batches, alias):
                    scores = np.asarray(weights["after_tool" if depth else "after_user"])@x
                    z = int(scores[alias]-scores[0])/Q
                    p = probability(counts[state])
                    c = 2*p/Q-1
                    values = dict(host=min(Q, max(0, math.floor((1+z)*Q/2+.5))),
                                  cell=p, pool=probability(counts.sum(axis=0)),
                                  two=probability(counts[1:].sum(axis=0) if depth else counts[0]),
                                  cal_count=probability(solo[state]))
                    for k, row in (("joint",[1,z,c]), ("host_cal",[1,z]), ("cell_cal",[1,c])):
                        coeff = frozen["beta"][k]
                        logit = math.fsum(v*w for v,w in zip(row, coeff, strict=True))
                        values[k] = math.floor(Q/(1+math.exp(-logit))+.5)
                    task.append((values, y, state))
        yield task


def verify(panel, pairs):
    errors, segments = [], 0
    require(len(pairs) == panel["decisions"], "coverage")
    for name in MODELS:
        table = panel["segments"][name]
        predicted = [v[name] for (v, _, _), _ in pairs]
        require([r[0] for r in table] == sorted(set(predicted) | {0,Q}), "threshold inventory")
        brier = math.fsum(m*(v[name]/Q-y)**2 for (v,y,_), m in pairs)
        errors.append(abs(panel["brier"][name]-brier))
        for q, fp, fn in table:
            segments += 1
            pos = math.fsum(m for (v,y,_), m in pairs if v[name] > q and y == 0)
            neg = math.fsum(m for (v,y,_), m in pairs if v[name] <= q and y == 1)
            errors.extend([abs(pos-fp), abs(neg-fn)])
    require(max(errors) < 1e-11, "predictions do not reproduce")
    return segments, max(errors)


def audit(archive, locked, outputs):
    require(root(locked) == outputs["locked"], "wrong development lock")
    checked = []
    buckets = {"seen":[], "empty":[]}
    together, parallel = [], []
    for d in DOMAINS:
        for t in TARGETS:
            tasks = list(plain(d, t, locked[d][t], archive))
            pairs = [(r, 1/(len(tasks)*len(task))) for task in tasks for r in task]
            checked.append(verify(outputs["by_group"][d][t], pairs))
            together.extend((r, w/(len(DOMAINS)*len(TARGETS))) for r,w in pairs)
            parallel.extend(r for r,_ in pairs if r[-1] in (2,4))
            for (v, y, state), mass in pairs:
                bucket = "seen" if sum(locked[d][t]["train"][state]) else "empty"
                gain = ((v["host_cal"]/Q-y)**2-(v["joint"]/Q-y)**2)/2
                buckets[bucket].append((mass/(len(DOMAINS)*len(TARGETS)), gain, state))
    checked.append(verify(outputs["primary"], together))
    if parallel:
        checked.append(verify(outputs["after_parallel"], [(r, 1/len(parallel)) for r in parallel]))
    decomposition = {k:dict(n=len(group), mass=math.fsum(m for m,_,_ in group),
                            contribution=math.fsum(m*g for m,g,_ in group),
                            parallel=sum(s in (2,4) for _,_,s in group)) for k, group in buckets.items()}
    require(abs(sum(row["contribution"] for row in decomposition.values())-
                outputs["primary"]["integrated"]) < 1e-11, "support partition")
    return dict(support=decomposition, decisions=len(together), after_parallel=len(parallel),
                breakpoints=sum(s for s,_ in checked), max_delta=max(e for _,e in checked))


if __name__ == "__main__":
    folder = Path(__file__).parent
    locked, result = [json.loads((folder/f).read_bytes()) for f in ("development.json","result.json")]
    print(json.dumps(audit(sys.argv[1], locked, result), sort_keys=True))
