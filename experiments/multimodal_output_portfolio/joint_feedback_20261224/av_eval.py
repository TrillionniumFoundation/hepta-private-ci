"""Frozen evaluation. All scores are computed from unrounded decisions unless marked Q24."""
import json
import os
from pathlib import Path

import numpy as np
from scipy.stats import binomtest

from av_data import counts, digest, dump, heldout, weights
from av_opt import cases, Portfolio, Tree, ETA
from debit import UNIT, PRICES
from resource_opt import aggregate, require

FOCUS = "hx_feedback_forward"
GROUP = ("train", "valid", "test", "transfer")


def summarize(table, data, d, x):
    v, _, q, _, _, net, cost = table.value(x)
    w = data["w"]
    require((table.A @ x - table.B).max() <= 1.e-11 and (x <= table.upper).all()
            and x.min() >= 0. and cost.max() <= 15.+1.e-11, "budget")
    y = q.sum(1)/8+q.min(1)/2 - (1.+cost/16.)/256.
    require(abs(y-net).max() < 1.e-12, "net")
    a, b = x[table.index].transpose(2, 0, 1)
    direct = np.stack([a, b, np.ones_like(a)], -1)
    loss = d*np.einsum("nki,nkij,nkj->nk", direct, data["q"], direct)
    require(abs(1.-loss/d-q).max() < 1.e-10, "independent score")
    ce = aggregate(net, w, ETA)[0]
    row = dict(value=v, ce=ce, forward=table.events.value(net, "forward")[0],
               mean=w @ net, loss=(w @ loss).tolist(), worst=w @ q.min(1),
               max_resource=1.+cost.max(), mean_resource=1.+w @ cost,
               first=(w @ a).tolist(), last=(w @ b).tolist())
    if table.mode == "early":
        row["ce_without_observation_fee"] = ce + 1./256
    return row, net, loss


def compare(a, b, people):
    w = weights(people)
    delta = lambda idx, p: (aggregate(a[0][idx], p, ETA)[0] - aggregate(b[0][idx], p, ETA)[0])
    whole = delta(np.ones(len(people), bool), w)
    delete, personal, joint = [], [], []
    for owner in np.unique(people):
        z = people == owner
        delete.append(delta(~z, weights(people[~z])))
        personal.append(delta(z, weights(people[z])))
        joint.append(personal[-1] > 0. and ((a[1][z]-b[1][z]).mean(0) <= 0.).all())
    pos = sum(int(v > 1.e-12) for v in personal)
    neg = sum(int(v < -1.e-12) for v in personal)
    sign = binomtest(pos, pos+neg).pvalue if pos+neg else 1.
    return dict(delta=whole, deletion=[min(delete), max(delete)], win=pos, loss=neg,
                ties=len(personal)-pos-neg, all_four_and_ce=int(sum(joint)),
                mean_actor_delta=float(np.mean(personal)), two_sided_sign_p=sign,
                loss_change=(w @ (a[1]-b[1])).tolist())


def baselines(data, d):
    q = data["q"]
    w = data["w"]
    out = {}
    for name, z in (("prior", [0., 0., 1.]), ("early", [1., 0., 1.]),
                    ("late", [0., 1., 1.])):
        err = np.einsum("i,nkij,j->nk", z, q, z)
        gross = 1. - err.sum(1)/8 - err.max(1)/2
        out[name] = dict(loss=(d*(w @ err)).tolist(), gross_ce=aggregate(gross, w, ETA)[0],
                         raw_resource=dict(prior=0, early=36, late=37)[name])
    return out


def q24(p, x, net):
    u = np.floor(x*UNIT).astype(np.int64)
    a, b = u[p.index].transpose(2, 0, 1)
    left = UNIT*15 - (a+b) @ PRICES
    require((a+b).max() <= UNIT and left.min() >= 0, "Q24")
    paths = np.column_stack((np.ones((len(net), 2), int), a, b, left)).astype("<u4")
    fitted = p.value(u/UNIT)[5]
    return paths, float(abs(fitted-net).max())


def panel(root, lock, freeze, group):
    data, check = heldout(root, group, lock)
    people, d = data["people"], np.asarray(lock["scale"])
    policies, sample, traces = {}, {}, []
    require(set(dict(cases())) == set(freeze["policies"]), "registry")
    for name, spec in cases():
        p = Portfolio(data, *spec)
        dest = root / "tables" / (name + ".npy")
        require(digest(dest) == freeze["policies"][name]["table"], "table")
        x = np.load(dest, allow_pickle=False)
        summary, net, loss = summarize(p, data, d, x)
        trace, summary["max_q24_utility_error"] = q24(p, x, net)
        sample[name] = (net, loss)
        policies[name] = summary
        traces.append(trace)
    pairs = [(FOCUS, name) for name in policies if name != FOCUS]
    for risk in ("neutral", "fixed", "forward"):
        for k in ("raw", "phase", "hx"):
            m = f"{k}_feedback_{risk}"
            for other in (f"single_{risk}", f"{k}_preset_{risk}", f"distance_{risk}"):
                if m != FOCUS:
                    pairs.append((m, other))
    comparisons = {a+"__"+b: compare(sample[a], sample[b], people) for a, b in pairs}
    for k in ("single_forward", "raw_feedback_forward"):
        r = comparisons[FOCUS+"__"+k]
        r["primary_adjusted_p"] = min(1., r["two_sided_sign_p"]*2) if group == 3 else None
    return dict(rows=len(people), actors=len(np.unique(people)), groups=counts(data),
                check=check, references=baselines(data, d), policies=policies,
                contrasts=comparisons), np.concatenate(traces)


def evaluate(root):
    lock = json.loads(Path("av-training.json").read_bytes())
    freeze = json.loads(Path("av-freeze.json").read_bytes())
    require(digest("av-training.json") == freeze["inputs"] and
            all(digest(k) == v for k, v in freeze["locked"].items()), "training frozen")
    results, traces = {}, []
    for group in (1, 2, 3):
        results[GROUP[group]], t = panel(root, lock, freeze, group)
        traces.append(t)
    path = root / "av-private.dat"
    paths = np.concatenate(traces)
    paths.tofile(path)
    return dict(groups=results, freeze=digest("av-freeze.json"), code=digest(__file__),
                trace=digest(path), execution=dict(first=len(paths), buy=len(paths), stop=0))


if __name__ == "__main__":
    os.umask(0o077)
    result = evaluate(Path(os.environ["AV_CACHE"]))
    dump(Path("av-results.json"), result)
    print(result["execution"])
