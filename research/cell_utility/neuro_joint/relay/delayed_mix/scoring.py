"""Restore the independently frozen expert coefficients and run all schedules."""
import json
from pathlib import Path
import sys
from time import perf_counter_ns

import numpy as np

from prefix import DOMAINS
from ..fit import SEEDS
from ..model import check
from ..reduction.range.codecs import contract
from ..task_mix.scoring import ORDERS,TOL,trial
from ..teacher_transfer.fit import params
from ..teacher_transfer.streams import TEACHERS,inventory,target_rows
from ..native_edit.native import Native
from .lock import HERE,MIX,freeze
from .replay import METHODS,MODES,counterexample,evaluate


def summarize(runs):
    same = {k:runs[0][k] for k in ("tasks","rows")}
    check(all(all(r[k]==v for k,v in same.items()) for r in runs),"roster")
    means = {k:float(np.mean([r[k] for r in runs])) for k in ("balance","settled","open")}
    counts = {k:sum(r[k] for r in runs) for k in ("clipped","changed","rows")}
    scores = {}
    for method in METHODS:
        vals = [r["scores"][method] for r in runs]
        metrics = {k:float(np.mean([v[k] for v in vals])) for k in ("brier","hit","final")}
        scores[method] = dict(**metrics,max_prefix=max(v["max_prefix"] for v in vals),
                              seeds_over=sum(int(v["over"]) for v in vals))
    return dict(tasks=same["tasks"],counts=counts,**means,scores=scores)


def gates(panels):
    result = {}
    for order in ORDERS:
        result[order] = {}
        for mode in MODES:
            scores = [r[order][mode]["scores"] for r in panels.values()]
            result[order][mode] = dict(
                zero=all(v["zero"]==v["reference"] for v in scores),
                guarded_wins=sum(v["guard"]["brier"]<v["reference"]["brier"] for v in scores),
                over={m:sum(v[m]["seeds_over"] for v in scores) for m in METHODS})
    return result


def score(archive,relay,reduction,compact,teacher,mix,clock_path):
    frozen,saved,constants,prior,data,states = freeze(relay,reduction,compact,teacher,mix)
    check(frozen==json.loads((HERE/"frozen.json").read_text()),"binding")
    start = perf_counter_ns()
    old = json.loads((MIX/"results.json").read_text())
    core = Native()
    panels,clocks = {},{}
    max_drift = 0.
    for domain in DOMAINS:
        rows,roster,_ = inventory(archive,domain,False)
        check(roster==prior["inventory"][domain]["roster"],"roster")
        for target in TEACHERS:
            key = domain+"_"+target
            x,y,ids,_,_ = target_rows(rows[target],set())
            contract(x)
            experts = {}
            for seed in SEEDS:
                tag = f"{key}_{seed}"
                experts[seed],_,clocks[tag] = trial(core,states,data,tag,x,*params(saved,constants,seed))
            result = {}
            for order in ORDERS:
                record = {}
                for mode in MODES:
                    runs = []
                    for seed in SEEDS:
                        tag = f"{key}_{seed}"
                        run,clocks[tag][order+"_"+mode] = evaluate(experts[seed],y,ids,order,mode)
                        runs.append(run)
                    record[mode] = summarize(runs)
                previous = old["panels"][key][order]["metrics"]
                control = record["immediate"]["scores"]
                drift = max(abs(control[k][s]-previous[j][s])
                            for k,j in (("reference","pooled"),("plain","substitution"))
                            for s in ("hit","brier"))
                check(drift<TOL,"prior replay")
                max_drift = max(max_drift,drift)
                result[order] = record
            panels[key] = result
    log = dict(total=perf_counter_ns()-start,panels=clocks)
    Path(clock_path).write_text(json.dumps(log,sort_keys=True,indent=1))
    return dict(stamp=frozen["stamp"],panels=panels,gates=gates(panels),
                drift=max_drift,missing_counterexample=counterexample())


if __name__=="__main__":
    print(json.dumps(score(*sys.argv[1:]),sort_keys=True,indent=1,allow_nan=False))
