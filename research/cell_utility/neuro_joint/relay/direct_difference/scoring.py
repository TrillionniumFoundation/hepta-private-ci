"""Score all frozen models with no choice of roots, labels or thresholds."""
import json
from pathlib import Path
import sys
from time import perf_counter_ns

import numpy as np

from prefix import DOMAINS,root
from ..direct_roots.scoring import summary
from ..direct_shards.scoring import compare,metrics
from ..fit import stamp
from ..model import check
from ..teacher_transfer.streams import ARMS,TEACHERS,inventory,target_rows
from .lock import HERE,bind
from .difference import METHODS,PRIMARY
from .search import FIELDS


def contrasts(panels,frozen,name,control):
    output = []
    for key,p in panels.items():
        for i,arm in enumerate(p["roots"]):
            row = arm[name]
            trained = frozen[key]["roots"][i]["variants"]
            j = FIELDS.index("gap")
            output.append(dict(key=key,owner=i,delta=row["brier"]-arm[control]["brier"],
                               absolute=abs(row["brier"]-p["center"]["brier"]),flips=row["flips"],
                               maximum=row["absolute"],anchor=row["brier"]<arm["anchor"]["brier"],
                               average=row["brier"]<p["average"]["brier"],
                               better=trained[name][j]<trained[control][j]))
    return output


def reports(panels,frozen):
    groups = dict(all_arms=list(panels),mixtures=[k for k in panels if k.endswith("_pair")])
    groups.update({d:[k for k in panels if k.startswith(d+"_")] for d in DOMAINS})
    for key,row in frozen.items():
        counts = {v["plan"]["rounds"]>1 for v in row["roots"]}
        check(len(counts)==1,"consistent opportunity")
    for mode,enabled in (("one",False),("multiple",True)):
        keys = [k for k,row in frozen.items() if (row["roots"][0]["plan"]["rounds"]>1)==enabled]
        groups[mode] = keys
        groups[mode+"_mixed"] = [k for k in keys if k.endswith("_pair")]
    output = {}
    for name in METHODS:
        rows = contrasts(panels,frozen,name,"secant")
        output[name] = {g:summary([v for v in rows if v["key"] in keys],keys) for g,keys in groups.items()}
    controls = {name:summary(contrasts(panels,frozen,PRIMARY,name),list(panels)) for name in METHODS}
    return dict(groups=output,primary_vs=controls)


def score(archive,relay,reduction,compact,teacher,stack,direct,pcg,line,roots,secant,folder):
    source,prior,central,*_ = bind(relay,reduction,compact,teacher,stack,direct,pcg,line,roots,secant)
    frozen = json.loads((HERE/"frozen.json").read_text())
    check(source==frozen["source"]==json.loads((HERE/"source.json").read_text()),"binding")
    folder = Path(folder)
    with np.load(folder/"difference.npz",allow_pickle=False) as f:
        models = {k:f[k] for k in f.files}
    check(stamp(models)==frozen["stamp"],"coefficients")
    check(root(json.loads((folder/"trace.json").read_text()))==frozen["trace"],"steps")
    start = perf_counter_ns()
    old = json.loads((HERE/"../direct_secant/results.json").read_text())["panels"]
    panels = {}
    for domain in DOMAINS:
        rows,roster,_ = inventory(archive,domain,False)
        check(roster==prior["inventory"][domain]["roster"],"roster")
        for target in TEACHERS:
            x,y,ids,_,_ = target_rows(rows[target],set())
            a = np.c_[np.ones(len(x)),x]
            for arm in ARMS:
                k = f"{domain}_{target}_{arm}"
                ref = old[k]
                center = np.clip(a@central[k+"_center"],0.,1.)
                check(metrics(center,y,ids)==ref["center"],"central")
                values = []
                for i,r in enumerate(ref["roots"]):
                    scores = {}
                    for name in ("anchor",*METHODS):
                        beta = models[f"{k}_{i}_{name}"]
                        p = np.clip(a@beta.astype(float),0.,1.)
                        scores[name] = dict(**metrics(p,y,ids),**compare(p,center))
                        if name in r:
                            check(scores[name]==r[name],"prior metric")
                        if name!="anchor" and frozen["panels"][k]["roots"][i]["plan"]["rounds"]==1:
                            check(scores[name]==r["secant"],"unchanged one-step score")
                    values.append(scores)
                panels[k] = dict(center=ref["center"],average=ref["average"],roots=values)
    result = dict(stamp=frozen["stamp"],primary=PRIMARY,panels=panels,**reports(panels,frozen["panels"]))
    log = dict(score=perf_counter_ns()-start,fit=json.loads((folder/"fit.json").read_text()))
    (folder/"timing.json").write_text(json.dumps(log,sort_keys=True,separators=(",",":")))
    return result


if __name__=="__main__":
    print(json.dumps(score(*sys.argv[1:]),sort_keys=True,separators=(",",":"),allow_nan=False))
