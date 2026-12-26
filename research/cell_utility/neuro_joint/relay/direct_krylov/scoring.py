"""Task-equal external contrasts and paired training-loss changes."""
import json
from pathlib import Path
import sys
from time import perf_counter_ns

import numpy as np

from prefix import DOMAINS
from ..direct_shards.scoring import compare,metrics
from ..fit import stamp
from ..model import check
from ..teacher_transfer.streams import ARMS,TEACHERS,inventory,target_rows
from .lock import HERE,bind
from .solver import METHODS,PRIMARY


def report(panels):
    result = {}
    for method in ("diagonal","history","full_half","permuted","history_count",
                   "history_cap","diagonal_count","diagonal_cap","span","average"):
        keys = [k for k,v in panels.items() if method in v["scores"]]
        errors = [abs(panels[k]["scores"][method]["brier"]-panels[k]["center"]["brier"]) for k in keys]
        scores = [panels[k]["scores"][method] for k in keys]
        result[method] = dict(count=len(keys),attempted=len(panels),
                              exact=sum(v["flips"]==0 for v in scores),
                              flips=sum(v["flips"] for v in scores),
                              maximum=max((v["absolute"] for v in scores),default=None),
                              within=sum(v<=.001 for v in errors),
                              worst=max(errors,default=None),
                              mean=float(np.mean(errors)) if errors else None)
    comparison = {}
    for other in result:
        if other==PRIMARY:
            continue
        rows = [v for v in panels.values() if PRIMARY in v["scores"] and other in v["scores"]]
        better = [v for v in rows if v["gaps"][PRIMARY]<v["gaps"][other]]
        def wins(v):
            return v["scores"][PRIMARY]["brier"]<v["scores"][other]["brier"]
        comparison[other] = dict(count=len(rows),wins=sum(map(wins,rows)),lower=len(better),
                                 both=sum(map(wins,better)),no_transfer=sum(not wins(v) for v in better))
    return dict(summary=result,comparison=comparison)


def score(archive,relay,reduction,compact,teacher,stack,direct,pcg,line,roots,folder):
    source,prior,central,_,_,_,_ = bind(relay,reduction,compact,teacher,stack,direct,pcg,line,roots)
    frozen = json.loads((HERE/"frozen.json").read_text())
    check(source==frozen["source"]==json.loads((HERE/"source.json").read_text()),"binding")
    folder = Path(folder)
    with np.load(folder/"krylov.npz",allow_pickle=False) as f:
        models = {k:f[k] for k in f.files}
    check(stamp(models)==frozen["stamp"],"coefficients")
    start = perf_counter_ns()
    span = json.loads((HERE/"../direct_span/results.json").read_text())["panels"]
    fitted = json.loads((HERE/"../direct_span/frozen.json").read_text())["panels"]
    previous = json.loads((HERE/"../direct_line/frozen.json").read_text())["panels"]
    panels = {}
    for domain in DOMAINS:
        rows,roster,_ = inventory(archive,domain,False)
        check(roster==prior["inventory"][domain]["roster"],"roster")
        for target in TEACHERS:
            x,y,ids,_,_ = target_rows(rows[target],set())
            a = np.c_[np.ones(len(x)),x]
            for arm in ARMS:
                k = f"{domain}_{target}_{arm}"
                center = np.clip(a@central[k+"_center"],0.,1.)
                ref = span[k]
                check(metrics(center,y,ids)==ref["center"],"center")
                row = frozen["panels"][k]
                scores = dict(span=ref["variants"]["history_26"],average=ref["average"])
                gaps = dict(span=fitted[k]["variants"]["history_26"]["gap"],average=previous[k]["average"]["gap"])
                for method in (*METHODS,*row["scalar"]):
                    if method in METHODS:
                        v = row["variants"][method]
                        if not v["plan"]["rounds"]:
                            continue
                        gaps[method] = v["steps"][-1][-2]
                    else:
                        gaps[method] = row["scalar"][method]["gap"]
                    p = np.clip(a@models[k+"_"+method].astype(float),0.,1.)
                    scores[method] = dict(**metrics(p,y,ids),**compare(p,center))
                    if method=="diagonal_cap":
                        check(scores[method]==ref["line"],"scalar")
                panels[k] = dict(center=ref["center"],scores=scores,gaps=gaps)
    pairs = {k:v for k,v in panels.items() if k.endswith("_pair")}
    result = dict(stamp=frozen["stamp"],primary=PRIMARY,panels=panels,
                  all_arms=report(panels),mixtures=report(pairs))
    log = dict(score=perf_counter_ns()-start,fit=json.loads((folder/"fit.json").read_text()))
    (folder/"timing.json").write_text(json.dumps(log,sort_keys=True,separators=(",",":")))
    return result


if __name__=="__main__":
    print(json.dumps(score(*sys.argv[1:]),sort_keys=True,separators=(",",":"),allow_nan=False))
