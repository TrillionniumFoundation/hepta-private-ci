"""Held-task mechanism check for two fixed dispatch rules on public prefixes."""
from hashlib import sha256
import json
from pathlib import Path
import sys

import numpy as np

from dispatch_fit import ROUTES, branch
from evaluate_compact import locked
from head_fit import panel
from head_profile import Q
from prefix import DOMAINS, HERE, require

PIN = "4184a013dfd37f29203333d6a509dd95d42a077a764700498a3b914f2751868f"


def prepare(root, folder, d):
    raw = (HERE / "dispatch_lock.json").read_bytes()
    require(sha256(raw).hexdigest() == PIN, "dispatch registration")
    report = json.loads(raw)
    for name, h in report["code"].items():
        require(sha256((HERE / name).read_bytes()).hexdigest() == h, "source")
    record = report[d]
    meta = locked()[d]
    require(record["encoder"] == meta["manifest"], "encoder")
    with np.load(folder / (d + ".npz"), allow_pickle=False) as archive:
        weights = {name: archive[name] for name in archive.files}
    heads = {k: branch(k, record["encoder"], w) for k, w in weights.items()}
    require({k: h.key.hex() for k, h in heads.items()} == record["heads"], "head digest")
    p, x = panel(root, d, meta["columns"], "score")
    scores = {k: x.astype(np.int64) @ w.T for k, w in weights.items()}
    for k, s in scores.items():
        require(np.abs(s).max() <= 8*Q and np.all((s[:, -2:] >= 0) & (s[:, -2:] <= Q)),
                "head arithmetic")
        require(heads[k].actions == (len(ROUTES[k]) if k in ROUTES else p.actions),
                "action width")
    return record, p, x, heads, scores


def outcomes(p, prediction, baseline):
    y = p.y
    hit = prediction == y
    old = baseline == y
    tools = y != 0
    idx = np.stack([p.group, p.source, p.trial], axis=1)
    _, inv = np.unique(idx, return_inverse=True, axis=0)
    total = np.bincount(inv)
    errors = np.bincount(inv, weights=~hit)
    successes = np.bincount(inv, weights=p.success)
    require(((successes == 0) | (successes == total)).all(), "trial labels")
    task = []
    for g in np.unique(p.group):
        group = p.group == g
        task.append([int(group.sum()), int(hit[group].sum()), int(old[group].sum())])
    missed = tools & (prediction == 0)
    false = (~tools) & (prediction != 0)
    bad = tools & (prediction != 0) & ~hit
    require(np.array_equal(~hit, missed | false | bad), "partition")
    return dict(rows=len(y), correct=int(hit.sum()), accuracy=float(hit.mean()),
                gained=int((hit & ~old).sum()), lost=int((old & ~hit).sum()),
                false_call=int(false.sum()), missed=int(missed.sum()), wrong_tool=int(bad.sum()),
                tools=int(tools.sum()), tool_correct=int((hit & tools).sum()),
                task_equal=float(np.mean([a/n for n, a, _ in task])), task_counts=task,
                trials=len(total), exact=int((errors == 0).sum()),
                successful=int((successes > 0).sum()),
                exact_successful=int(((errors == 0) & (successes > 0)).sum()))


def assess(p, s, best):
    z = {k: v[:, :-2] for k, v in s.items()}
    actions = {k: v.argmax(axis=1) for k, v in z.items()}
    ref = actions["pool"]
    require((actions["tool"] != 0).all() and (actions["reply"] == 0).all(), "branch role")
    def stats(pred):
        return outcomes(p, pred, ref)

    fixed = {k: stats(actions[k]) for k in ROUTES["source"]}
    base = fixed["pool"]
    result = dict(fixed=fixed, dev_best=best, single_mac=64*(p.actions+2))
    for rule, names in ROUTES.items():
        matrix = np.stack([actions[k] for k in names], axis=1)
        choice = actions[rule]
        got = matrix[np.arange(len(choice)), choice]
        metrics = stats(got)
        possible = np.any(matrix == p.y[:, None], axis=1)
        metrics.update(oracle_correct=int(possible.sum()),
                       routing_loss=int(possible.sum())-metrics["correct"],
                       expected_uniform_correct_numerator=int((matrix == p.y[:, None]).sum()),
                       uniform_denominator=len(names),
                       branch_sizes=np.bincount(choice, minlength=len(names)).tolist(),
                       mac=64*(len(names)+2)+result["single_mac"])
        metrics["pass"] = bool(metrics["correct"] > max(base["correct"], fixed[best]["correct"])
                               and metrics["false_call"] <= base["false_call"]
                               and metrics["missed"] <= base["missed"])
        result[rule] = metrics
    result["average"] = stats(sum(z[k] for k in ROUTES["source"]).argmax(axis=1))
    result["average"]["mac"] = 4*result["single_mac"]
    return result


def main(root, folder):
    report = dict(lock=PIN, code=sha256((HERE / "dispatch_eval.py").read_bytes()).hexdigest())
    accepted = {k: True for k in ROUTES}
    for d in DOMAINS:
        record, p, _, _, scores = prepare(root, folder, d)
        report[d] = {}
        for tag, mask in (("all", np.ones(len(p.y), bool)), ("o4", p.source == 3)):
            result = assess(p.subset(mask), {k: v[mask] for k, v in scores.items()}, record["best"])
            report[d][tag] = result
            for k in ROUTES:
                accepted[k] &= result[k]["pass"]
    report["pass"] = accepted
    print(json.dumps(report, sort_keys=True, separators=(",", ":")))


if __name__ == "__main__":
    main(*(Path(arg) for arg in sys.argv[1:]))
