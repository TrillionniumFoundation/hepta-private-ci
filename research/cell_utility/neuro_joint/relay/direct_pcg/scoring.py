"""All twelve configurations stay fixed during public task-wise evaluation."""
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


def summary(panels,name,only_pair=False):
    rows = [row for key,row in panels.items() if not only_pair or key.endswith("_pair")]
    differences = [v["variants"][name]["brier"]-v["center"]["brier"] for v in rows]
    return dict(count=len(rows),wins=sum(v["variants"][name]["brier"]<v["average"]["brier"]
                                         for v in rows),
                within=sum(abs(d)<=.001 for d in differences),
                worst_abs_brier=max(map(abs,differences)),mean_brier=float(np.mean(differences)),
                max_probability=max(v["variants"][name]["absolute"] for v in rows),
                flips=sum(v["variants"][name]["flips"] for v in rows))


def score(archive,relay,reduction,compact,teacher,stack,direct,folder):
    source,prior,reference,old = bind(relay,reduction,compact,teacher,stack,direct)
    frozen = json.loads((HERE/"frozen.json").read_text())
    check(source==frozen["source"]==json.loads((HERE/"source.json").read_text()),"binding")
    folder = Path(folder)
    with np.load(folder/"pcg.npz",allow_pickle=False) as f:
        models = {k:f[k] for k in f.files}
    check(stamp(models)==frozen["stamp"],"coefficients")
    start = perf_counter_ns()
    previous = json.loads((HERE/"../direct_shards/results.json").read_text())
    panels = {}
    for domain in DOMAINS:
        rows,roster,_ = inventory(archive,domain,False)
        check(roster==prior["inventory"][domain]["roster"],"roster")
        for target in TEACHERS:
            x,y,ids,_,_ = target_rows(rows[target],set())
            a = np.c_[np.ones(len(x)),x]
            for arm in ARMS:
                key = f"{domain}_{target}_{arm}"
                center = np.clip(a@old[key+"_center"],0.,1.)
                average = np.clip(a@old[key+"_average"],0.,1.)
                previous_scores = previous["panels"][key]["scores"]
                check(metrics(center,y,ids)==previous_scores["center"] and
                      metrics(average,y,ids)==previous_scores["average"],"references")
                variants = {}
                for name in METHODS:
                    fit = frozen["panels"][key][name]
                    check(fit["spent"]<=fit["cap"]==reference["panels"][key]["bytes"]["raw"],"cost")
                    p = np.clip(a@models[key+"_"+name].astype(float),0.,1.)
                    variants[name] = dict(**metrics(p,y,ids),**compare(p,center))
                panels[key] = dict(rows=len(y),tasks=len(np.unique(ids)),center=metrics(center,y,ids),
                                   average=metrics(average,y,ids),variants=variants)
    full = {name:summary(panels,name) for name in METHODS}
    pair = {name:summary(panels,name,True) for name in METHODS}
    log = dict(score=perf_counter_ns()-start,fit=json.loads((folder/"fit.json").read_text()))
    (folder/"timing.json").write_text(json.dumps(log,sort_keys=True,indent=1))
    return dict(stamp=frozen["stamp"],primary=PRIMARY,panels=panels,all_arms=full,mixtures=pair)


if __name__=="__main__":
    print(json.dumps(score(*sys.argv[1:]),sort_keys=True,indent=1,allow_nan=False))
