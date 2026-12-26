"""No selection of the best root. Every worst observed contrast remains visible."""
import json
from pathlib import Path
import sys
from time import perf_counter_ns

import numpy as np

from prefix import DOMAINS,root
from ..direct_line.solver import PRIMARY as LINE
from ..direct_shards.scoring import compare,metrics
from ..fit import stamp
from ..model import check
from ..teacher_transfer.streams import ARMS,TEACHERS,inventory,target_rows
from .lock import HERE,bind
from .metric import METHODS,PRIMARY
from .search import FIELDS


def evaluate(k,x,y,ids,row,models,ref,center):
    rotations = []
    for i,fit in enumerate(row["roots"]):
        if fit["failed"]:
            rotations.append(None)
            continue
        scores = {}
        for name in ("anchor",*METHODS):
            beta = models[f"{k}_{i}_{name}"]
            p = np.clip(x@beta.astype(float),0.,1.)
            scores[name] = dict(**metrics(p,y,ids),**compare(p,center))
        if i==0:
            check(scores["anchor"]==ref["a8"] and scores["diagonal"]==ref[LINE],"prior")
        rotations.append(scores)
    return dict(center=ref["center"],average=ref["average"],roots=rotations)


def contrasts(data,training,name):
    out = []
    for key,v in data.items():
        for i,score in enumerate(v["roots"]):
            if score is None:
                continue
            m = score[name]
            trained = training[key]["roots"][i]["variants"]
            gap = FIELDS.index("gap")
            out.append(dict(key=key,owner=i,delta=m["brier"]-score["diagonal"]["brier"],
                            absolute=abs(m["brier"]-v["center"]["brier"]),flips=m["flips"],
                            maximum=m["absolute"],anchor=m["brier"]<score["anchor"]["brier"],
                            average=m["brier"]<v["average"]["brier"],
                            better=trained[name][gap]<trained["diagonal"][gap]))
    return out


def summary(rows,arms):
    def peak(field):
        if not rows:
            return None
        v = max(rows,key=lambda x:x[field])
        return [v["key"],v["owner"],v[field]]
    return dict(attempted=len(arms)*8,feasible=len(rows),arms=len(arms),
                wins=sum(v["delta"]<0 for v in rows),
                improved=sum(v["better"] for v in rows),
                both=sum(v["better"] and v["delta"]<0 for v in rows),
                lost_transfer=sum(v["better"] and v["delta"]>=0 for v in rows),
                anchor=sum(v["anchor"] for v in rows),average=sum(v["average"] for v in rows),
                within=sum(v["absolute"]<=.001 for v in rows),
                flips=sum(v["flips"] for v in rows),exact=sum(v["flips"]==0 for v in rows),
                worst_delta=peak("delta"),worst_drift=peak("absolute"),worst_step=peak("maximum"),
                all_wins=sum(sum(v["key"]==k and v["delta"]<0 for v in rows)==8 for k in arms),
                all_within=sum(sum(v["key"]==k and v["absolute"]<=.001 for v in rows)==8 for k in arms))


def reports(panels,training):
    groups = dict(all_arms=list(panels),mixtures=[k for k in panels if k.endswith("_pair")])
    groups.update({d:[k for k in panels if k.startswith(d+"_")] for d in DOMAINS})
    tables = {name:{} for name in groups}
    worst = {}
    for name in METHODS:
        entries = contrasts(panels,training,name)
        for label,keys in groups.items():
            tables[label][name] = summary([v for v in entries if v["key"] in keys],keys)
        worst[name] = {k:summary([v for v in entries if v["key"]==k],[k]) for k in panels}
    return dict(groups=tables,by_arm=worst)


def score(archive,relay,reduction,compact,teacher,stack,direct,pcg,line,folder):
    source,prior,central,_,_,_ = bind(relay,reduction,compact,teacher,stack,direct,pcg,line)
    frozen = json.loads((HERE/"frozen.json").read_text())
    check(source==frozen["source"]==json.loads((HERE/"source.json").read_text()),"binding")
    folder = Path(folder)
    with np.load(folder/"roots.npz",allow_pickle=False) as f:
        models = {k:f[k] for k in f.files}
    check(stamp(models)==frozen["stamp"],"coefficients")
    check(root(json.loads((folder/"trace.json").read_text()))==frozen["trace"],"steps")
    start = perf_counter_ns()
    reference = json.loads((HERE/"../direct_line/results.json").read_text())["panels"]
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
                check(metrics(center,y,ids)==reference[k]["center"],"central")
                panels[k] = evaluate(k,a,y,ids,frozen["panels"][k],models,reference[k],center)
    result = dict(stamp=frozen["stamp"],primary=PRIMARY,panels=panels,**reports(panels,frozen["panels"]))
    log = dict(score=perf_counter_ns()-start,fit=json.loads((folder/"fit.json").read_text()))
    (folder/"timing.json").write_text(json.dumps(log,sort_keys=True,separators=(",",":")))
    return result


if __name__=="__main__":
    print(json.dumps(score(*sys.argv[1:]),sort_keys=True,separators=(",",":"),allow_nan=False))
