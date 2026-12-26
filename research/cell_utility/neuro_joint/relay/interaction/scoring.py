"""Report the intervention floor separately from natural next-action prediction."""
import json
from pathlib import Path
import resource
import sys
from time import perf_counter

import numpy as np

from ..corpus import load
from ..fit import stamp
from ..model import check
from ..scoring import metrics
from ..selection.scoring import rho
from .contrasts import REACH,pair_probe,summarize
from .fit import HERE,checkpoints,signatures
from .probes import predict


BASELINES = ("additive","numeric","worst","random","all")


def compare(rows):
    diff = np.stack([rows["selected"]-rows[name] for name in BASELINES],axis=1)
    n = len(diff)
    rng = np.random.default_rng(2412842)
    boot = np.empty((4000,len(BASELINES),2))
    for j in range(0,len(boot),32):
        sample = rng.integers(0,n,(32,n))
        counts = np.stack([np.bincount(v,minlength=n) for v in sample])
        boot[j:j+32] = (counts @ diff.reshape(n,-1)).reshape(32,len(BASELINES),2)/n
    return {name:{k:[float(diff[:,j,i].mean()),*np.quantile(boot[:,j,i],[.025,.975]).tolist()]
                  for i,k in enumerate(("brier","hit"))} for j,name in enumerate(BASELINES)}


def natural(data,weights):
    rows,result = {},{}
    for name,q in predict(data.x,weights).items():
        rows[name],result[name] = metrics(data,q)
    group = [k for k in rows if k.startswith("random_")]
    check(len(group)==12,"random reference size")
    rows["random"] = np.mean([rows[k] for k in group],axis=0)
    result["random"] = {tag:float(np.mean([result[k][tag] for k in group]))
                        for tag in ("brier","hit","balanced","ties")}
    result["random"]["halves"] = np.mean([result[k]["halves"] for k in group],axis=0).tolist()
    return dict(scores=result,paired=compare(rows))


def bounds_transfer(report,training,chosen):
    q = summarize(report,chosen)
    x = (~REACH) @ np.array(training["energy"])
    y = (~REACH) @ np.array(report["energy"])
    q.update(spearman=rho(x,y),pearson=float(np.corrcoef(x,y)[0,1]))
    return q


def claims(task,panels):
    a = panels["aligned"]["bounds"]
    value = a["rings"]["selected"]["missed"]
    tests = {k:task["paired"][k]["brier"][0]<=-.001 for k in BASELINES if k!="all"}
    tests.update(energy_numeric=value<a["rings"]["numeric"]["missed"],
                 energy_mean=value<a["uniform_missed"])
    return tests


def evaluate(repo,relay,folder):
    frozen = json.loads((HERE/"frozen.json").read_text())
    old,histories,models = checkpoints(relay)
    check(old["archive"]==frozen["previous"] and signatures()==frozen["program"],
          "changed fitting program")
    folder = Path(folder)
    with np.load(folder/"heads.npz",allow_pickle=False) as f:
        heads = {k:f[k] for k in f.files}
    check(stamp(heads)==frozen["stamp"],"probe fit changed")
    t = perf_counter()
    data = load(repo,"test")
    check(not np.intersect1d(histories,data.histories).size,"dialog reuse")
    times = dict(read=perf_counter()-t)
    t = perf_counter()
    # Natural evaluation happens on the original rows, before creating
    # any hybrid input. Interventions never enter the task score.
    task = natural(data,heads)
    times["natural"] = perf_counter()-t
    t = perf_counter()
    panels = pair_probe(data,np.ones_like(data.half,dtype=bool),1,models)
    for k,q in panels.items():
        q["bounds"] = bounds_transfer(q,frozen["conditions"][k],frozen["chosen"])
    tests = claims(task,panels)
    times["interventions"] = perf_counter()-t
    times["peak_KiB"] = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    (folder/"test.json").write_text(json.dumps(times,sort_keys=True,indent=1))
    return dict(corpus=data.meta,stamp=frozen["stamp"],interventions=panels,natural=task,
                tests=tests,passed=all(tests.values()))


if __name__=="__main__":
    print(json.dumps(evaluate(*sys.argv[1:]),sort_keys=True,indent=1,allow_nan=False))
