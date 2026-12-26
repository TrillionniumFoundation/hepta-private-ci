"""A fixed-model test and a separate cold-start adaptation replay."""
import json
from pathlib import Path
from statistics import mean
import sys

import numpy as np

from ..direct_moments.replay import delta,tick
from ..direct_plane.replay import replay as baseline
from ..direct_residual.replay import panel
from ..direct_shards.scoring import metrics
from ..model import check
from ..teacher_transfer.scoring import group
from ..teacher_transfer.streams import target_rows
from .freeze import ARMS,CONTROLS,PRIMARY,freeze,read
from .targets import align,archive,waves


SEED = 24123117
DRAWS = 20000


def contrast(losses):
    check(len(losses)>0,"no paths")
    records = {}
    diffs = {k:np.stack([case[PRIMARY]-case[k] for case in losses]) for k in CONTROLS}
    n = diffs["plain"].shape[1]
    rng = np.random.default_rng(SEED)
    # Reuse task draws across the contrasts and, for aligned rosters, teachers.
    draw = rng.integers(0,n,(DRAWS,n))
    for name,matrix in diffs.items():
        tasks = matrix.mean(axis=0)
        paths = matrix.mean(axis=1)
        changes = tasks[draw].mean(axis=1)
        interval = np.quantile(changes,[.025/6,1-.025/6])
        records[name] = dict(delta=float(tasks.mean()),interval=interval.tolist(),
                             path_wins=int((paths<0).sum()),path_losses=int((paths>0).sum()),
                             task_wins=int((tasks<0).sum()),task_losses=int((tasks>0).sum()),
                             best=float(paths.min()),worst=float(paths.max()))
    return records


def estimate(target,models,seen):
    x,y,ids,_,description = target_rows(target,set())
    design = np.c_[np.ones(len(x)),x]
    by_path,losses = {},[]
    for path,arms in models.items():
        xx,yy,ii,keep,sample = target_rows(target,seen[path])
        check(np.array_equal(xx,x) and np.array_equal(yy,y) and np.array_equal(ii,ids),"same labels")
        row,loss = {},{}
        for arm in ARMS:
            p = np.clip(design@arms[arm],0.,1.)
            loss[arm] = group((p-y)**2,ids)
            row[arm] = dict(**metrics(p,y,ids),calls=float(group(p>.5,ids).mean()),
                            filtered=metrics(p[keep],y[keep],ids[keep]) if keep.any() else None)
        by_path[path] = dict(metrics=row,overlap={k:v for k,v in sample.items() if k.startswith("ignored")})
        losses.append(loss)
    overall = {a:{k:mean(v["metrics"][a][k] for v in by_path.values()) for k in ("brier","hit","calls")}
               for a in ARMS}
    return dict(description=description,rate=float(group(y,ids).mean()),
                constant=metrics(np.full(len(y),.5),y,ids),paths=by_path,overall=overall,contrasts=contrast(losses))


def adapt(records):
    timeline = waves(records)
    saved,times = {},{}
    for label,order in (("forward",timeline),("reverse",timeline[::-1])):
        data,clocks = panel(order)
        data["plain"],clocks["plain"] = baseline(order,"plain")
        for i,a in enumerate(data["plain"]["waves"]):
            for k in ARMS[1:]:
                b = data[k]["waves"][i]
                check(a["nominal"]==b["nominal"] and a["credit"]==b["credit"],"same budget")
                if not b["train"]:
                    check(a["model"]==b["model"],"fallback")
        saved[label],times[label] = data,clocks
    return saved,times


def score(repo,source,*args):
    folder = Path(args[-1])
    folder.mkdir(parents=True,exist_ok=True)
    t = [tick()]
    proof,models,seen = freeze(source,*args[:-1])
    check(proof==read("frozen.json"),"terminal binding")
    t.append(tick())
    data,meta = archive(repo)
    t.append(tick())
    fixed = {k:estimate(v,models,seen) for k,v in data.items()}
    success = all(v["interval"][1]<0 and v["delta"]<0 for p in fixed.values() for v in p["contrasts"].values())
    t.append(tick())
    updated,timing = {},{}
    try:
        batches,match = align(data["gpt"],data["o4"])
    except ValueError as exc:
        batches,match = {},dict(failure=str(exc))
    for key,records in batches.items():
        try:
            updated[key],timing[key] = adapt(records)
        except ValueError as exc:
            updated[key] = dict(failure=str(exc))
    t.append(tick())
    pairs = list(zip(t[:-1],t[1:],strict=True))
    clocks = {k:delta(a,b) for k,(a,b) in zip(("rebuild","extract","fixed","train"),pairs,strict=True)}
    clocks.update(total=delta(t[0],t[-1]),details=timing)
    (folder/"timing.json").write_text(json.dumps(clocks,sort_keys=True,separators=(",",":")))
    return dict(metadata=meta,fixed=fixed,success=success,updated=updated,match=match,
                frozen=proof,seed=SEED,resamples=DRAWS)


if __name__=="__main__":
    print(json.dumps(score(*sys.argv[1:]),sort_keys=True,allow_nan=False,separators=(",",":")))
