"""No choices using targets. Keep costs and unavailable configurations explicit."""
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


def summary(panels,training,name):
    baseline = "a"+str(METHODS[name][0]) if name in METHODS else name
    keys = [k for k in panels if name in panels[k]]
    errors = [abs(panels[k][name]["brier"]-panels[k]["center"]["brier"]) for k in keys]
    smaller = [k for k in keys if name in METHODS and
               training[k]["variants"][name]["loss"]<training[k]["anchors"][baseline[1:]]["loss"]]
    return dict(count=len(panels),feasible=len(keys),within=sum(v<=.001 for v in errors),
                worst=max(errors,default=None),mean=float(np.mean(errors)) if errors else None,
                wins=sum(panels[k][name]["brier"]<panels[k]["average"]["brier"] for k in keys),
                training=len(smaller),transfer=sum(panels[k][name]["brier"]<panels[k][baseline]["brier"]
                                                   for k in smaller),
                flips=sum(panels[k][name]["flips"] for k in keys),
                exact=sum(panels[k][name]["flips"]==0 for k in keys),
                maximum=max((panels[k][name]["absolute"] for k in keys),default=None))


def score(archive,relay,reduction,compact,teacher,stack,direct,pcg,folder):
    source,prior,old,costs = bind(relay,reduction,compact,teacher,stack,direct,pcg)
    frozen = json.loads((HERE/"frozen.json").read_text())
    check(source==frozen["source"]==json.loads((HERE/"source.json").read_text()),"binding")
    folder = Path(folder)
    with np.load(folder/"line.npz",allow_pickle=False) as f:
        models = {k:f[k] for k in f.files}
    check(stamp(models)==frozen["stamp"],"coefficients")
    start = perf_counter_ns()
    previous = json.loads((HERE/"../direct_shards/results.json").read_text())["panels"]
    panels = {}
    for domain in DOMAINS:
        rows,roster,_ = inventory(archive,domain,False)
        check(roster==prior["inventory"][domain]["roster"],"roster")
        for target in TEACHERS:
            x,y,ids,_,_ = target_rows(rows[target],set())
            a = np.c_[np.ones(len(x)),x]
            for arm in ARMS:
                key = f"{domain}_{target}_{arm}"
                ref = previous[key]["scores"]
                row = frozen["panels"][key]
                check(row["cap"]==costs["panels"][key]["cap"],"cap")
                center = np.clip(a@old[key+"_center"],0.,1.)
                average = np.clip(a@old[key+"_average"],0.,1.)
                check(metrics(center,y,ids)==ref["center"] and
                      metrics(average,y,ids)==ref["average"],"prior scores")
                record = dict(center=ref["center"],average=dict(**ref["average"],**compare(average,center)),
                              rows=len(y),tasks=len(np.unique(ids)))
                for name in ("a8","a4",*METHODS):
                    if name in METHODS:
                        variant = row["variants"][name]
                        if not variant["plan"]["rounds"]:
                            continue
                    elif name[1:] not in row["anchors"]:
                        continue
                    p = np.clip(a@models[key+"_"+name].astype(float),0.,1.)
                    record[name] = dict(**metrics(p,y,ids),**compare(p,center))
                panels[key] = record
    pairs = {k:v for k,v in panels.items() if k.endswith("_pair")}
    def table(data):
        return {name:summary(data,frozen["panels"],name) for name in ("a8","a4",*METHODS)}
    result = dict(stamp=frozen["stamp"],primary=PRIMARY,panels=panels,
                  all_arms=table(panels),mixtures=table(pairs))
    log = dict(score=perf_counter_ns()-start,fit=json.loads((folder/"fit.json").read_text()))
    (folder/"timing.json").write_text(json.dumps(log,sort_keys=True,separators=(",",":")))
    return result


if __name__=="__main__":
    print(json.dumps(score(*sys.argv[1:]),sort_keys=True,indent=1,allow_nan=False))
