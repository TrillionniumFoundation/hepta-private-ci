"""Deployment operating points under task-contiguous arrivals and fixed representation."""
import json
from hashlib import sha256
from pathlib import Path
import resource
import sys

import numpy as np
from threadpoolctl import threadpool_limits

from . import stream as a
from ..amplitude import optimizer as opt, signals as s
from ..native_edit import engine as en

HERE = Path(__file__).parent
FILES = ("PLAN.md", "study.py", "stream.py", "extend.cpp", "../native_edit/engine.cpp",
         "../native_edit/engine.py", "../native_edit/results.json", "../profile_edit/train.py",
         "../amplitude/signals.py", "../adaptive/compare.py", "../adaptive/adaptive.rs")
METRICS = ("hit", "balanced", "macro")


def winner(edit, bp):
    if all(edit[k] < bp[k] for k in a.CLOCKS):
        return "edit"
    if all(edit[k] > bp[k] for k in a.CLOCKS):
        return "bp"
    return "mixed"


def fit(dll, x, y, ends):
    reference, records, details = {}, {}, {}
    largest = 0.
    for period in a.CADENCES:
        print("Update every", period, "arrivals", file=sys.stderr)
        timing = {name: [] for name in a.METHODS}
        for repeat in range(3):
            shift = (2*repeat+period) % len(a.METHODS)
            for name in a.METHODS[shift:]+a.METHODS[:shift]:
                models, times, metadata = a.process(dll, x, y, ends, name, period)
                if name in reference:
                    for step, trained in models.items():
                        err = float(np.max(np.abs(trained-reference[name][step])))
                        largest = max(largest, err)
                else:
                    s.check(period == 1)
                    reference[name], details[name] = models, metadata
                timing[name].append(times)
        records[period] = {name:a.collect(times) for name,times in timing.items()}
    s.check(largest < 1e-6)
    cold, gaps = a.validate(dll, x, y, ends, reference)
    comparisons = []
    for i,stop in enumerate(ends):
        edit, bp = details["edit"][i], details["bp"][i]
        s.check(abs(edit["target"]-bp["target"]) < 1e-7)
        both = edit["reached"] and bp["reached"]
        speeds = [records[1][k]["steps"][i] for k in a.GATES]
        comparisons.append(dict(tasks=15+11*i, rows=int(stop), both=both,
                                cached=winner(*speeds) if both else None,
                                rebuilt=winner(cold[i]["edit"],cold[i]["bp"]) if both else None))
    return reference, dict(timing=records, checkpoints=details, fresh=cold, largest_cadence_error=largest,
                           fresh_max_error=gaps, crossover=comparisons)


def panel(archive, binary, edges, teacher, models, ids):
    seq, y, tasks = s.target(archive, teacher)
    s.check(not set(tasks) & ids)
    x, audit = a.represent(binary, seq, edges)
    inputs = opt.Inputs(*(x[:, i] for i in range(4)))
    groups, inverse, counts = np.unique(tasks, return_inverse=True, return_counts=True)
    sampler = np.random.default_rng(24122612)
    draw = sampler.integers(0, len(groups), size=(4000,len(groups)))
    weight = np.zeros_like(draw, dtype=float)
    np.add.at(weight,(np.arange(len(draw))[:,None],draw),1.)
    weight = np.vstack((np.ones(len(groups)), weight))
    pos = weight @ np.bincount(inverse, weights=y)
    size = weight @ counts
    scores = {}
    for name in models:
        fixed = name in a.WIDTHS
        if fixed:
            z = opt.augment(inputs.previous) if name == "lag" else inputs.wide(name == "expand")
        for stage, parameters in models[name].items():
            if fixed:
                raw = z @ parameters
            else:
                gate, head = parameters[:320].reshape(64,5), parameters[320:]
                h = inputs.transform(gate)[0]
                raw = h @ head[:-1]+head[-1]
            ok = raw*(2*y-1)>0.
            correct = np.bincount(inverse, weights=ok)
            total = weight @ correct
            tp = weight @ np.bincount(inverse, weights=ok*y)
            scores[name,stage] = np.vstack((total/size, .5*(tp/pos+(total-tp)/(size-pos)),
                                            weight @ (correct/counts)/len(groups)))
    rates = {name:[[float(v) for v in scores[name,i][:,0]] for i in range(9)] for name in models}
    return scores, dict(rates=rates, groups=len(groups), **audit)


def compare(panels, records):
    results = {}
    baseline = records[1]["bp"]["total"]
    for interval, methods in records.items():
        results[interval] = {}
        for name, record in methods.items():
            matched, worst, last = [], None, {}
            for step in range(9):
                prev = step-step%interval
                margin = 1.
                for teacher, scores in panels.items():
                    paired = scores[name,prev]-scores["bp",step]
                    margin = min(margin,float(np.min(paired[:,0])))
                    for metric,diff in zip(METRICS,paired,strict=True):
                        gap = float(diff[0])
                        if worst is None or gap < worst["gap"]:
                            worst = dict(panel=teacher, metric=metric, step=step, model=prev, gap=gap,
                                         interval=np.quantile(diff[1:],[.025,.975]).tolist())
                    if step==8:
                        last[teacher] = [np.quantile(row[1:],[.025,.975]).tolist() for row in paired]
                matched.append(margin >= -.01)
            cheaper = all(record["total"][k] < baseline[k] for k in a.CLOCKS)
            result = dict(meets=sum(matched), all=all(matched), worst=worst,
                          eligible=all(matched) and cheaper, qualifies=matched)
            if interval == 1:
                result["final_intervals"] = last
            results[interval][name] = result
    return results


def run(archive, targets, binaries):
    begin = en.mark()
    x,y,ends,edges,ids,checks = a.fixtures(archive,binaries/"adaptive")
    with a.backend() as (dll, build):
        models, training = fit(dll, x, y, ends)
    del x
    evaluation, scores = {}, {}
    for teacher in ("o4", "gpt"):
        print("Independent scoring", teacher, file=sys.stderr)
        scores[teacher], evaluation[teacher] = panel(targets, binaries/"adaptive", edges, teacher, models, ids)
        s.check(evaluation[teacher]["config"] == checks[0]["config"])
    deployment = compare(scores,training["timing"])
    return dict(training=training, deployment=deployment, panels=evaluation, arrival=checks,
                edges=sum(k is not None for k in edges), scale=a.RATIO, build=build,
                total=en.duration(begin), peak_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
                child_kib=resource.getrusage(resource.RUSAGE_CHILDREN).ru_maxrss,
                sources={k:sha256((HERE/k).read_bytes()).hexdigest() for k in FILES},
                rust=sha256((binaries/"adaptive").read_bytes()).hexdigest())


if __name__ == "__main__":
    with threadpool_limits(limits=1):
        print(json.dumps(run(*map(Path,sys.argv[1:])),sort_keys=True,allow_nan=False,default=lambda x:x.item()))
