"""Reconstruct the training-only choices in a new process, then open the other eight records."""
from pathlib import Path
from statistics import mean
import json
import math
import sys
import time

import numpy as np
import torch
from join_eval import ce, mass
from join_hard import graph
from tower import (ROOT, TRAIN, TEST, check, output, value, tree, RADII, file_hash, fingerprint, peak)
from tower_step import ARMS, Update


@torch.no_grad()
def outcome(s, x, i):
    y = s.ctx.targets(i)
    _, logits, r, _ = tree(s.head, x, y)
    soft = value(logits, r, "fixed").item()
    neutral = value(logits, r, "neutral").item()
    q = mass(torch.stack(logits).softmax(1).numpy())
    check(abs(float(r.numpy() @ q)-neutral) < 1.e-10 and abs(-math.log(float(np.exp(-r.numpy()) @ q))-soft)
          < 1.e-10, "value replay")
    hard, _ = graph(s.head, x, y, True)
    return dict(soft=soft, soft_direct=r[0].item(), hard=hard["policy"], hard_direct=hard["immediate"],
                expected_soft=neutral, expected_hard=hard["gross"]-hard["fee"], fee=hard["fee"],
                stop=hard["stop"], oracle=hard["oracle"], components=hard["policy_components"])


def summary(rows):
    return {k: (np.mean([r[k] for r in rows], axis=0).tolist() if k == "components" else
               dict(ce=ce([r[k] for r in rows]), mean=mean(r[k] for r in rows)) if
               k in ("soft", "soft_direct", "hard", "hard_direct", "oracle") else mean(r[k] for r in rows))
            for k in rows[0]}


def paired(a, b, old, ref):
    out = {}
    for k in ("soft", "soft_direct", "hard", "hard_direct"):
        x = np.array([z[k] for z in a])
        y = np.array([z[k] for z in b])
        v = x-y
        kept = [ce(np.delete(x, i))-ce(np.delete(y, i)) for i in range(len(v))]
        d = np.exp(-x)-np.exp(-y)
        out[k] = dict(change=old[k]["ce"]-ref[k]["ce"], wins=int((v > 1.e-12).sum()),
                      losses=int((v < -1.e-12).sum()), average=float(v.mean()),
                      worst=float(v.min()), best=float(v.max()), omission=[min(kept), max(kept)],
                      robust=float((511*d.mean()+d.max())/512.))
    return out


@torch.no_grad()
def assess(t, decisions, ids):
    s = t.study
    start = time.monotonic()
    raw = {}
    for name, item in decisions.items():
        arm = "tail" if name == "base" else name
        step = t.set(arm, item["radius"])
        check(all(item[k] == v for k, v in step.items()), "identical update")
        results = []
        for i in ids:
            if name in ("base", "tail"):
                a = s.ctx.features(s.live, i)
                if ids == TEST:
                    check(torch.equal(a, s.feature(i)), "full embedding")
            else:
                a = s.feature(i)
            results.append(outcome(s, a, i))
            print("score", ids == TEST, name, len(results), round(time.monotonic()-start, 2), flush=True)
        raw[name] = results
        check(fingerprint(s.all) == item["weights"], "no validation update")
    results = {k: summary(r) for k, r in raw.items()}
    contrast = {}
    for arm, ref in [(x, "base") for x in ARMS]+[("full", "tail"), ("full", "prefix")]:
        contrast[arm+"-"+ref] = paired(raw[arm], raw[ref], results[arm], results[ref])
    return dict(n=len(ids), scores=results, pairs=contrast, seconds=time.monotonic()-start)


def run(store, source, model, dst, grad, result, frozen, out):
    begin = time.monotonic()
    seal = file_hash(frozen)
    r = json.loads(frozen.read_bytes())
    check(not out.exists() and r["restored"] and all(file_hash(ROOT/k) == v for k, v in r["sources"].items()),
          "frozen training")
    t = Update(store, source, model, dst, grad, result)
    choices = {"base": r["arms"]["tail"]["points"][0]}
    for k in ARMS:
        z = r["arms"][k]
        check([q["radius"] for q in z["points"]] == [0., *RADII] and
              max(z["points"], key=lambda q: (q["ce"], -q["radius"])) == z["best"], "choice")
        choices[k] = z["best"]
    # Training was already scored continuously. Independently reprice the decision on both sets.
    evidence = {}
    for key, ids in (("evaluation", TEST), ("train", TRAIN)):
        group = assess(t, choices, ids)
        old = json.loads((store/"join-hard.json").read_bytes())[key]["both"]["arms"]["fixed_update"]
        ref = group["scores"]["base"]
        for a, b in (("hard", "policy"), ("hard_direct", "immediate")):
            check(abs(ref[a]["ce"]-old[b]) < 1.e-12, "old integer replay")
        baseline = json.loads((store/"join-replay.json").read_bytes())["utility"][key]
        check(abs(ref["soft"]["ce"]-baseline) < 1.e-12, "original soft")
        if key == "train":
            check(all(abs(group["scores"][a]["soft"]["ce"]-b["ce"]) < 1.e-12 for a, b in choices.items()),
                  "training decisions")
        evidence[key] = group
    t.close()
    check(file_hash(frozen) == seal, "unchanged decision")
    names = ("tower_eval.py", "tower_step.py", "tower.py", "tower-aggregate.json", "tower-search.json",
             "join-hard.json", "join-replay.json", "join_eval.py", "join_hard.py")
    output(out, dict(seconds=time.monotonic()-begin, peak_kib=peak(), restored=True,
                     sources={k: file_hash(ROOT/k) for k in names}, **evidence))


if __name__ == "__main__":
    run(*(Path(k) for k in sys.argv[1:]))
