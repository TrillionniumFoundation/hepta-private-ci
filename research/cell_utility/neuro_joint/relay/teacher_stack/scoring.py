"""Re-evaluate all task-level controls without any fitting on target episodes."""
import json
from pathlib import Path
import sys
from time import perf_counter_ns

import numpy as np

from prefix import DOMAINS
from ..fit import SEEDS,stamp
from ..model import check
from ..native_edit.native import Native
from ..teacher_transfer.fit import params
from ..teacher_transfer.streams import ARMS,TEACHERS,donors,inventory,target_rows
from ..teacher_transfer.scoring import group
from .lock import HERE,freeze
from .select import HEADS,predict


def compare(scores,seed):
    base = scores["pair"]["stack"]
    targets = dict(first=scores["first"]["stack"],second=scores["second"]["stack"],
                   residual=scores["pair"]["residual"])
    n = len(base)
    diff = np.column_stack([base-v for v in targets.values()])
    draws = np.random.default_rng(seed).integers(0,n,(10000,n))
    sample = diff[draws].mean(axis=1)
    ci = np.quantile(sample,[.025/18,1-.025/18],axis=0)
    return {key:dict(delta=float(v.mean()),interval=bounds.tolist(),wins=int((v<0.).sum()))
            for key,v,bounds in zip(targets,diff.T,ci.T,strict=True)}


def gates(panels):
    effects = [v["effects"] for v in panels.values()]
    return dict(teachers=sum(all(v[k]["delta"]<0. for k in ("first","second")) for v in effects),
                reference=sum(v["residual"]["delta"]<0. for v in effects),
                simultaneous=sum(all(d["delta"]<0. for d in v.values()) for v in effects),
                intervals=sum(all(d["interval"][1]<0. for d in v.values()) for v in effects),
                comparisons=sum(d["interval"][1]<0. for v in effects for d in v.values()))


def score(archive,relay,reduction,compact,teacher,folder):
    source,saved,constants,prior,old = freeze(relay,reduction,compact,teacher)
    folder = Path(folder)
    frozen = json.loads((HERE/"frozen.json").read_text())
    check(source==frozen["source"]==json.loads((HERE/"source.json").read_text()),"source")
    with np.load(folder/"stack.npz",allow_pickle=False) as f:
        models = {k:f[k] for k in f.files}
    check(stamp(models)==frozen["stamp"],"models")
    previous = json.loads((HERE/"../teacher_transfer/results.json").read_text())
    start = perf_counter_ns()
    core = Native()
    clocks,panels = dict(runs={},projection={}),{}
    drift = 0.
    for domain in DOMAINS:
        tick = perf_counter_ns()
        rows,roster,audit = inventory(archive,domain,False)
        check(roster==prior["inventory"][domain]["roster"],"roster")
        clocks["projection"][domain] = perf_counter_ns()-tick
        for target in TEACHERS:
            panel = domain+"_"+target
            previous_panel = previous["panels"][panel]
            histories = set()
            for teacher_id in donors(target):
                histories.update(old[domain+"_"+teacher_id+"_history"])
            x,y,ids,_,meta = target_rows(rows[target],histories)
            check(meta==previous_panel["target"] and audit[target]==previous_panel["audit"],"events")
            raw,metrics = {},{}
            for arm in ARMS:
                trials = []
                for seed in SEEDS:
                    p,hi = params(saved,constants,seed)
                    key = f"{panel}_{seed}_{arm}"
                    state = {k:models[key+"_"+k] for k in (*HEADS,"rate","alpha","index")}
                    tick = perf_counter_ns()
                    trials.append(predict(core,x,p,hi,state))
                    clocks["runs"][key] = perf_counter_ns()-tick
                raw[arm],metrics[arm] = {},{}
                for k in trials[0]:
                    pred = np.stack([v[k] for v in trials])
                    loss = group(np.mean((pred-y)**2,axis=0),ids)
                    hit = group(np.mean((pred>.5)==y,axis=0),ids)
                    raw[arm][k] = loss
                    metrics[arm][k] = dict(brier=float(loss.mean()),hit=float(hit.mean()))
                before = previous_panel["primary"]["metrics"]
                drift = max(drift,max(abs(metrics[arm][k][s]-before[ref][s]) for s in ("hit","brier")
                                      for k,ref in (("residual",arm),("constant",arm+"_constant"))))
            check(drift<1e-10,"baseline drift")
            panels[panel] = dict(tasks=meta["eligible_tasks"],rows=meta["rows"],metrics=metrics,
                                 effects=compare(raw,2412917+len(panels)))
    clocks["total"] = perf_counter_ns()-start
    clocks["fit"] = json.loads((folder/"train.json").read_text())
    (folder/"timing.json").write_text(json.dumps(clocks,sort_keys=True,indent=1,allow_nan=False))
    return dict(stamp=frozen["stamp"],panels=panels,drift=drift,gates=gates(panels),draws=10000)


if __name__=="__main__":
    print(json.dumps(score(*sys.argv[1:]),sort_keys=True,indent=1,allow_nan=False))
