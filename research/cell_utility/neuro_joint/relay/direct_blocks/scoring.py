"""Evaluate every eligible path. Keep infeasible paths in denominators and summaries."""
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
from .lock import HERE,PRIOR,bind
from .solver import METHODS,PRIMARY
from .wire import PATH


def summary(panels,train,name,mode,index,only_pair):
    control = name.replace("_block_","_diag_")
    keys = [k for k in panels if not only_pair or k.endswith("_pair")]
    feasible = [k for k in keys if mode in panels[k]["variants"][name]]
    common = [k for k in feasible if mode in panels[k]["variants"][control]]

    def at(key,method):
        return panels[key]["variants"][method][mode][index]

    def drift(key,method):
        return abs(at(key,method)["brier"]-panels[key]["center"][index]["brier"])

    def lower_gap(key):
        return train[key][name][mode][index][-1]<train[key][control][mode][index][-1]

    d = [drift(k,name) for k in feasible]
    return dict(attempted=len(keys),feasible=len(feasible),matched=len(common),
                no_search=sum(train[k][name][mode][index][2]==0 for k in feasible),
                within=sum(x<=.001 for x in d),maximum=max(d,default=None),
                mean_absolute=float(np.mean(d)) if d else None,
                exact=sum(at(k,name)["flips"]==0 for k in feasible),
                flips=sum(at(k,name)["flips"] for k in feasible),
                smaller_gap=sum(lower_gap(k) for k in common),
                smaller_drift=sum(drift(k,name)<drift(k,control) for k in common),
                both=sum(lower_gap(k) and drift(k,name)<drift(k,control) for k in common))


def score(archive,relay,reduction,compact,teacher,stack,direct,pcg,folder):
    source,prior,reference,old,controls = bind(relay,reduction,compact,teacher,stack,direct,pcg)
    frozen = json.loads((HERE/"frozen.json").read_text())
    check(source==frozen["source"]==json.loads((HERE/"source.json").read_text()),"binding")
    folder = Path(folder)
    with np.load(folder/"blocks.npz",allow_pickle=False) as f:
        models = {k:f[k] for k in f.files}
    check(stamp(models)==frozen["stamp"],"coefficients")
    start = perf_counter_ns()
    previous = json.loads((PRIOR/"results.json").read_text())
    panels = {}
    for domain in DOMAINS:
        rows,roster,_ = inventory(archive,domain,False)
        check(roster==prior["inventory"][domain]["roster"],"roster")
        for target in TEACHERS:
            x,y,ids,_,_ = target_rows(rows[target],set())
            a = np.c_[np.ones(len(x)),x]
            for arm in ARMS:
                key = f"{domain}_{target}_{arm}"
                center = [np.clip(a@beta,0.,1.) for beta in models[key+"_center"]]
                check(np.array_equal(old[key+"_center"],models[key+"_center"][0]),"center")
                variants = {}
                for name,(_,block,warm) in METHODS.items():
                    fit = frozen["panels"][key][name]
                    plan = fit["plan"]
                    check(plan["cap"]==reference["panels"][key]["bytes"]["raw"],"cost")
                    variants[name] = {}
                    for mode in ("fresh","strict"):
                        possible = plan[mode]>=int(warm)
                        check((mode in fit)==possible,"allocation")
                        if not possible:
                            continue
                        weights = models[f"{key}_{name}_{mode}"]
                        values = []
                        for beta,base in zip(weights,center,strict=True):
                            p = np.clip(a@beta.astype(float),0.,1.)
                            values.append(dict(**metrics(p,y,ids),**compare(p,base)))
                        variants[name][mode] = values
                        if not block and mode=="fresh":
                            check(weights[0].tobytes()==controls[key+"_"+name].tobytes() and
                                  values[0]==previous["panels"][key]["variants"][name],"diagonal")
                panels[key] = dict(rows=len(y),tasks=len(np.unique(ids)),
                                   center=[metrics(p,y,ids) for p in center],variants=variants)
    def tables(pair):
        return {name:{mode:[summary(panels,frozen["panels"],name,mode,i,pair)
                            for i in range(len(PATH))] for mode in ("fresh","strict")}
                for name in METHODS}
    result = dict(stamp=frozen["stamp"],primary=PRIMARY,penalties=PATH,panels=panels,
                  all_arms=tables(False),mixtures=tables(True))
    log = dict(score=perf_counter_ns()-start,fit=json.loads((folder/"fit.json").read_text()))
    (folder/"timing.json").write_text(json.dumps(log,sort_keys=True,separators=(",",":")))
    return result


if __name__=="__main__":
    print(json.dumps(score(*sys.argv[1:]),sort_keys=True,separators=(",",":"),allow_nan=False))
