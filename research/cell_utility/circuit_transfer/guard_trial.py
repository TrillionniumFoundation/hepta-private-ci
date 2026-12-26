"""Paired decompositions on the previously frozen four-device distillation models."""
from fractions import Fraction as Q
from hashlib import sha256
import json
from pathlib import Path
import sys

import numpy as np

from probe_trial import dm, dump, average, task, plan, responses, studies
from teachers import HERE, NAMES, mean, metric, require

LOCK = "b3662b39f7fc8b57e45379ea14028ef5890dd64978b6100c7668c21323f46bdb"
SCORE = "9896140769713b595c11031b536896dd60a1c36399dc81f65b86f2b49f342582"
ARMS = ("reference", "self", "first", "second", "two")
RULES = ("direct", "keep_tools", "keep_reply")


def split(r, d):
    require(r.shape == d.shape and r.ndim == 1 and r.dtype == d.dtype == np.int64
            and (r >= 0).all() and (d >= 0).all(), "predictions")
    return dict(direct=d, keep_tools=np.where(r == 0, d, r), keep_reply=np.where(r == 0, r, d))


def measure(study, rows, y, r, pred, reads):
    require(len(y) == len(rows) == len(pred) and (pred < study.actions).all(), "action bounds")
    def count(mask):
        return int(mask.sum())
    hits = pred == y
    tools = y != 0
    right = r == y
    return dict(full=mean(metric(study, rows, pred)), tools=mean(metric(study, rows, pred, tools=True)),
                hits=count(hits), right_tool=count(tools & hits), right_reply=count(~tools & hits),
                false_tool=count(~tools & ~hits), missed_tool=count(tools & (pred == 0)),
                wrong_tool=count(tools & (pred != 0) & ~hits), lost_tool=count(tools & right & ~hits),
                gain_tool=count(tools & ~right & hits), lost_reply=count(~tools & right & ~hits),
                gain_reply=count(~tools & ~right & hits), changed=count(pred != r), reads=reads)


def verify(row, ref):
    d, t, r = (row[k] for k in RULES)
    require(t["lost_tool"] == r["lost_reply"] == 0 and t["tools"] >= ref["tools"] and
            r["right_reply"] >= ref["right_reply"], "retention")
    for k in ref:
        if k != "reads":
            require(t[k]+r[k] == ref[k]+d[k], "linear decomposition")


def evaluate(study, held, models, source):
    rows = study.collect(NAMES[held], 2)
    x = np.array([(*v.x,1) for v in rows], np.int64)
    y = np.array([v.y for v in rows])
    r = (x@models["reference"]).argmax(1).astype(np.int64)
    n = len(r)
    second = int((r == 0).sum())
    counts = dict(direct=n, keep_tools=n+second, keep_reply=2*n-second)
    table = {}
    for arm in ARMS:
        d = (x@models[arm]).argmax(1).astype(np.int64)
        table[arm] = {k: measure(study, rows, y, r, p, n if arm=="reference" else counts[k])
                      for k, p in split(r,d).items()}
        verify(table[arm], table["reference"]["direct"])
        old = table[arm]["direct"]
        require([str(old["full"]), old["hits"]] == source[arm], "published scores")
    return dict(n=n, tool_n=int((y != 0).sum()), outside=int((y >= study.actions).sum()),
                predicted_reply=second, arms=table)


def pooled(vs):
    return {a: {k: average([u[a][k] for u in vs]) for k in RULES} for a in ARMS}


def run(tau, tele, folder, target):
    lock = (HERE/"probe_lock.json").read_bytes()
    score = (HERE/"probe_score.json").read_bytes()
    require(sha256(lock).hexdigest() == LOCK and sha256(score).hexdigest() == SCORE, "input binding")
    prior, old = json.loads(lock), json.loads(score)
    for k, h in prior["files"].items():
        require(sha256((HERE/k).read_bytes()).hexdigest() == h, "code identity")
    material = studies(tau, tele)
    probes, jobs = plan(material)
    votes = responses(material, probes, jobs, None if str(folder) == "local" else folder)
    require(prior["requests"] == [dm.identifier(r) for r in jobs] and
            prior["votes"] == [dm.identifier({k:v.tolist() for k,v in row.items()}) for row in votes],
            "responses")
    bank = {}
    for key, study in material.items():
        for h in range(4):
            for i in range(4):
                if i == h:
                    continue
                tag = f"{key}_{h}_{i}"
                models, receipt = task(study, key, probes, votes, h, i)
                require(receipt == prior["traces"][tag], "model mismatch")
                bank[tag] = models
    require(set(bank) == set(prior["traces"]), "complete")
    docs, checks, summaries = {}, {}, {}
    census = dict(n=0, tool_n=0, outside=0)
    for key, study in material.items():
        data = {}
        for h in range(4):
            name = f"{key}_{h}"
            v = old["folds"][name]
            rows = {}
            for i in range(4):
                if i == h:
                    continue
                tag = f"{name}_{i}"
                rows[tag] = evaluate(study, h, bank[tag], v["by_pilot"][str(i)])
            for k in census:
                x, = {r[k] for r in rows.values()}
                census[k] += x
            pool = pooled([r["arms"] for r in rows.values()])
            summaries[name] = pool
            for arm in ARMS:
                require(all(pool[arm]["direct"][k] == Q(t) for k,t in v["means"][arm].items()),
                        "score arithmetic")
            y = pool["two"]["keep_tools"]
            checks[name] = {a: y["full"] > pool[a]["keep_tools"]["full"] and
                            y["tools"] >= pool[a]["keep_tools"]["tools"] for a in ("reference", "self")}
            data.update(rows)
        docs["guard_"+key+".json"] = dump(data)
    files = {p:sha256((HERE/p).read_bytes()).hexdigest() for p in
             ("guard_trial.py", "GUARD_PLAN.md", "../inputs.json", "../overlap.py")}
    wins = sum(all(x.values()) for x in checks.values())
    docs["guard_score.json"] = dump(dict(files=files,lock=LOCK,score=SCORE, checks=checks,
        wins=wins, passed=wins==len(checks), totals=census, means=pooled(list(summaries.values())),
        papers={k:sha256(v).hexdigest() for k,v in docs.items()}))
    target.mkdir(exist_ok=True, parents=True)
    for name, body in docs.items():
        with (target/name).open("xb") as f:
            f.write(body)


if __name__ == "__main__":
    run(*map(Path, sys.argv[1:]))
