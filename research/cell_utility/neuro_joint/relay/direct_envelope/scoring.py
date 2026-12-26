"""One score for every distinct arithmetic endpoint. Do not pool reused rotations as new tasks."""
import json
from pathlib import Path
import sys
from time import perf_counter_ns

import numpy as np

from prefix import DOMAINS,root
from ..direct_roots.metric import METHODS,PRIMARY
from ..direct_shards.scoring import compare,metrics
from ..fit import stamp
from ..model import check
from ..teacher_transfer.streams import ARMS,TEACHERS,inventory,target_rows
from .lock import HERE,bind


SCORES = ("brier","hit","absolute","flips")
SCHEDULES = ("prior","observed","offer")


def estimates(key,rows,models,prior,x,y,ids,center):
    result = []
    for i,r in enumerate(rows):
        methods = {}
        for name,checkpoints in r["methods"].items():
            methods[name] = {}
            for n,fields in checkpoints.items():
                tag = f"{key}_{i}_{name}_{n}"
                p = np.clip(x@models[tag].astype(float),0.,1.)
                values = dict(**metrics(p,y,ids),**compare(p,center))
                if int(n)==r["plan"]["prior"]["rounds"] and fields[-1]:
                    check(values==prior["roots"][i][name],"matched scores")
                methods[name][n] = [values[k] for k in SCORES]
        result.append(methods)
    return result


def summarize(entries):
    def worst(field):
        entry = max(entries,key=lambda z:z[field])
        return [entry["key"],entry["owner"],entry[field]]
    return dict(count=len(entries),added=sum(v["more"] for v in entries),
                wins=sum(v["delta"]<0. for v in entries),ties=sum(v["delta"]==0. for v in entries),
                within=sum(v["error"]<=.001 for v in entries),flips=sum(v["flips"] for v in entries),
                exact=sum(v["flips"]==0 for v in entries),worst_growth=worst("delta"),
                worst_error=worst("error"),worst_step=worst("absolute"))


def tables(training,panels,prior):
    result = {}
    for name in METHODS:
        result[name] = {}
        for mode in SCHEDULES:
            entries = []
            for k,items in panels.items():
                for i,values in enumerate(items):
                    plan = training[k][i]["plan"]
                    n = plan[mode]["rounds"]
                    brier,_,absolute,flips = values[name][str(n)]
                    old = prior[k]["roots"][i][name]
                    entries.append(dict(key=k,owner=i,delta=brier-old["brier"],flips=flips,
                                        absolute=absolute,error=abs(brier-prior[k]["center"]["brier"]),
                                        more=n>plan["prior"]["rounds"]))
            result[name][mode] = dict(all_arms=summarize(entries),
                                      mixtures=summarize([v for v in entries if v["key"].endswith("_pair")]),
                                      arms={k:summarize([v for v in entries if v["key"]==k]) for k in panels})
    return result


def score(archive,relay,reduction,compact,teacher,stack,direct,pcg,line,roots,folder):
    source,prior,central,_,_,_,_ = bind(relay,reduction,compact,teacher,stack,direct,pcg,line,roots)
    frozen = json.loads((HERE/"frozen.json").read_text())
    check(source==frozen["source"]==json.loads((HERE/"source.json").read_text()),"binding")
    folder = Path(folder)
    with np.load(folder/"envelope.npz",allow_pickle=False) as f:
        models = {k:f[k] for k in f.files}
    check(stamp(models)==frozen["stamp"],"coefficients")
    check(root(json.loads((folder/"trace.json").read_text()))==frozen["trace"],"steps")
    start = perf_counter_ns()
    previous = json.loads((HERE/"../direct_roots/results.json").read_text())["panels"]
    panels = {}
    for domain in DOMAINS:
        rows,roster,_ = inventory(archive,domain,False)
        check(roster==prior["inventory"][domain]["roster"],"roster")
        for target in TEACHERS:
            x,y,ids,_,_ = target_rows(rows[target],set())
            a = np.c_[np.ones(len(x)),x]
            for arm in ARMS:
                k = domain+"_"+target+"_"+arm
                center = np.clip(a@central[k+"_center"],0.,1.)
                check(metrics(center,y,ids)==previous[k]["center"],"prior")
                panels[k] = estimates(k,frozen["panels"][k],models,previous[k],a,y,ids,center)
    result = dict(stamp=frozen["stamp"],primary=PRIMARY,panels=panels,fields=SCORES,
                  comparisons=tables(frozen["panels"],panels,previous))
    log = dict(score=perf_counter_ns()-start,fit=json.loads((folder/"fit.json").read_text()))
    (folder/"timing.json").write_text(json.dumps(log,sort_keys=True,separators=(",",":")))
    return result


if __name__=="__main__":
    print(json.dumps(score(*sys.argv[1:]),sort_keys=True,separators=(",",":"),allow_nan=False))
