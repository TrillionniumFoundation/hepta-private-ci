"""Compare constrained and unconstrained action choice without using future rewards."""

from hashlib import sha256
import json
from pathlib import Path
import sys

import numpy as np

from prefix import DOMAINS, HERE, TEACHERS, load, require
from routes import ALL, all_edges, key, predict
from score import LOCK, counts, metrics
from transfer import TARGETS, TOPICS, identity, panels, protected


def describe(data, desc, archive):
    with np.load(archive, allow_pickle=False) as models:
        w = {k: models[k] for k in models.files}
    require({n:sha256(value.tobytes()).hexdigest() for n,value in w.items()} ==
            desc["models"], "unknown model")
    edge = tuple(desc["selected"])

    def read(e):
        return predict(data.x,e,w[key(e)])

    p,s = read(()), read(edge)
    veto, swap = protected(p,s)
    require(np.all((veto > 0) == ((p > 0) & (s > 0))) and
            np.array_equal(swap == 0, p == 0), "routing")
    arms = {"shared":[p], "chosen":[s], "veto":[veto], "swap":[swap], "all":[read(ALL)],
            "single":[predict(data.x, (), w[desc["best_single"]])],
            "reply":[np.zeros_like(p)], "uniform":[read(e) for e in all_edges(len(edge))]}
    report = {}
    for name, predictions in arms.items():
        raw = counts(data,predictions)
        report[name] = {"rate": metrics(raw),
                        "false_calls_sum": sum(a-c for a,b,c,d,m in raw),
                        "misses_sum": sum(m for a,b,c,d,m in raw),
                        "tools_right_sum": sum(d for a,b,c,d,m in raw),
                        "alternatives": len(predictions)}
    return {"arms": report, "n": len(p), "groups": len(set(data.group)),
            "parent_calls": int(sum(p > 0)), "both_call": int(sum((p > 0) & (s > 0))),
            "swaps": int(sum(swap != p)), "newly_correct": int(sum((swap != p) & (swap == data.y))),
            "newly_wrong": int(sum((swap != p) & (p == data.y))),
            "unavailable_labels": int(sum(data.y >= data.actions))}


def report_legacy(root, legacy):
    lock = (HERE/"model_lock.json").read_bytes()
    require(sha256(lock).hexdigest() == LOCK, "legacy lock")
    plan = json.loads(lock)
    summaries = {}
    for d in DOMAINS:
        test = load(root,d,("score",))
        for j,name in enumerate(TEACHERS):
            k = d+"_"+name
            summaries[k] = describe(test.subset(test.source == j), plan["folds"][k],
                                    Path(legacy)/(k+".npz"))
    return summaries


def run(root, legacy, weights, output):
    plan = json.loads((HERE/"tele_lock.json").read_bytes())
    require(identity() == plan["code"], "changed input")
    result = {"retrospective": report_legacy(root,legacy)}
    for wf in (False, True):
        test, topics, task_digest = panels(root, workflow=wf, score=True)
        require(task_digest == plan["tasks"], "changed cohort")
        outcomes = {}
        for s in TARGETS:
            name = TEACHERS[s]
            section = test.subset(test.source == s)
            out = {}
            for topic in (*TOPICS,"pooled"):
                subset = section if topic == "pooled" else section.subset(
                    np.asarray(topics)[section.group] == topic)
                out[topic] = describe(subset, plan["folds"][name], Path(weights)/(name+".npz"))
            outcomes[name] = out
        result["workflow" if wf else "ordinary"] = outcomes
    result["passed"] = {}
    for s in TARGETS:
        teacher = TEACHERS[s]
        a = result["workflow"][teacher]["pooled"]["arms"]
        b = result["ordinary"][teacher]["pooled"]["arms"]
        candidate, parent = a["swap"]["rate"], a["shared"]["rate"]
        result["passed"][teacher] = (candidate[0] > parent[0] and candidate[1] > parent[1]
            and candidate[2] == parent[2] and b["swap"]["rate"][0] >= b["shared"]["rate"][0])
        print(teacher, result["passed"][teacher], "swap/shared",
              [round(float(x)*100,3) for x in (*candidate,*parent)])
    with open(output,"x") as f:
        json.dump(result,f,sort_keys=True,default=str,separators=(",",":"))
        f.write("\n")


if __name__ == "__main__":
    run(*sys.argv[1:])
