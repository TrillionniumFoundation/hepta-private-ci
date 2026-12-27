"""Independent content and audience evaluation at every deliverable prefix."""
import json
import os
from pathlib import Path
import numpy as np
import torch

from audience_allocate import tables, tasks as allocation
from audience_bank import load, environment
from audience_fit import sources
from audience_network import batch, network, tasks, evaluate as neural
from audience_utility import deliver, evaluate, classify
from av_data import digest, dump, weights
from av_opt import ETA
from bank_eval import sign_p
from bank_policy import index
from dates_opt import Process
from joint_dates import SEEDS
from resource_opt import require, aggregate
from roll_bank import pinned

PAIRS = (("local_forward", "leak_forward"), ("local_forward", "roll_forward"),
         ("local_forward", "local_fixed"))


def lock():
    info = json.loads(Path("audience-freeze.json").read_bytes())
    require(info["sources"] == sources() and info["pinned"] == pinned(), "neural lock")
    return info


def restore(root, info, key, spec, scale, schedule):
    path = root/"audience"/(key+".pt")
    require(digest(path) == info["models"][key]["weights"], "weights")
    net = network(spec, scale, schedule)
    net.load_state_dict(torch.load(path, map_location="cpu", weights_only=True), strict=True)
    return net.eval()


def actions(root, data, fitted, lookup):
    prior = np.broadcast_to(data["lookup"][:, 4:], (len(data["ids"]), 4, 378))
    yield "hold", prior, np.zeros((len(prior), 4, 4)), None
    for key, (source, _, mode) in allocation():
        a = lookup[key][index(data["dist"], mode)]
        yield key, deliver(data[source], a), a, None
    args = batch(data)
    for key, spec in tasks():
        net = restore(root, fitted, key, spec, data["scale"], lookup["lookup_neutral_single"])
        for active in (True, False):
            y, out, a, *_ = neural(net, args, adjust=active)
            yield key if active else "gate_"+key, out, a, y


def ce(y, w):
    return float(aggregate(y.ravel(), np.repeat(w/4., 4), ETA)[0])


def person_scores(net, ids):
    return np.array([ce(net[ids == j], weights(ids[ids == j])) for j in np.unique(ids)])


def comparisons(person, records):
    results = {}
    for a, b in PAIRS:
        left = [f"{a}_{s}" for s in SEEDS]
        right = [f"{b}_{s}" for s in SEEDS]
        diff = np.stack([person[u]-person[v] for u, v in zip(left, right, strict=True)])
        aggregate_delta = [records[u]["ce"]-records[v]["ce"] for u, v in zip(left, right, strict=True)]
        average = diff.mean(0)
        wins = int((average > 1.e-12).sum())
        losses = int((average < -1.e-12).sum())
        results[a+"__"+b] = dict(seeds=aggregate_delta, delta=float(np.mean(aggregate_delta)),
            wins=wins, losses=losses, floor=float(average.min()), best=float(average.max()),
            actor=float(average.mean()), p=sign_p(wins, losses))
    order = sorted(results, key=lambda key: results[key]["p"])
    running = 0.
    for i, key in enumerate(order):
        r = results[key]
        running = max(running, min(1., (len(order)-i)*r["p"]))
        r["holm"] = running
    return results


def metrics(values, w):
    return {k: (w @ v.mean(1)).tolist() for k, v in values.items()}


def summary(data, law, net, loss, cost, scores):
    w = law.w
    row = dict(**metrics(scores, w), ce=ce(net, w), forward=law.value(net, "forward")[0],
               weak=w @ (1.-loss.max(2)).mean(1), losses=(w @ loss.mean(1)).tolist(),
               stages=[aggregate(t, w, ETA)[0] for t in net.T], expense=(w @ cost).tolist(),
               peak=float(cost.max()), ordered=(w @ scores["exact"]).tolist(),
               position=(w @ scores["characters"]).tolist())
    for key, hit in (("matched", data["matched"][:, -1]), ("unmatched", ~data["matched"][:, -1])):
        if hit.any():
            w0 = weights(data["ids"][hit])
            row[key] = dict(ce=ce(net[hit], w0), **metrics({k: s[hit] for k, s in scores.items()}, w0))
    return row


def panel(root, stage, fitted, rules):
    data = load(root, stage)
    ids = data["ids"]
    law = Process(environment(data))
    person, rows = {}, {}
    direct = {}
    for source in ("lookup", "ridge"):
        loss, scores = classify(data[source][:, :4], data["y"], data["scale"])
        direct[source] = dict(**metrics(scores, law.w), losses=(law.w @ loss.mean(1)).tolist(),
                              by_date=(law.w @ scores["exact"]).tolist())
    for key, out, a, score in actions(root, data, fitted, rules):
        z, loss, cost, scores = evaluate(data["y"], out, a, data["scale"])
        error = float(abs(z-score).max()) if score is not None else 0.
        require(error < 1.e-10, "independent terminal score")
        row = summary(data, law, z, loss, cost, scores)
        person[key] = person_scores(z, ids)
        file = root/"audience"/(stage+"-"+key+".npz")
        np.savez(file, a=a, out=out)
        rows[key] = dict(**row, error=error, trace=digest(file))
    return dict(models=rows, direct=direct, comparisons=comparisons(person, rows),
                people=len(np.unique(ids)), rows=len(ids), matched=int(data["matched"][:, -1].sum()))


def run(root):
    torch.set_num_threads(1)
    torch.use_deterministic_algorithms(True)
    fitted, rules = lock(), tables(root)
    panels = {k: panel(root, k, fitted, rules) for k in ("cal", "outer")}
    return dict(panels=panels, sources={k: digest(k) for k in (
        "audience_eval.py", "audience-freeze.json", "audience-cal-bank.json",
        "audience-outer-bank.json", "bank_policy.py", "bank_eval.py")})


if __name__ == "__main__":
    os.umask(0o077)
    result = run(Path(os.environ["AV_CACHE"]))
    dump(Path("audience-results.json"), result)
    for key, row in result["panels"]["outer"]["comparisons"].items():
        print(key, row, flush=True)
