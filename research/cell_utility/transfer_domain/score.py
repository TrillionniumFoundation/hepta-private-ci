"""Compare frozen policies on all public tool/reply decisions, without updating."""
import hashlib
import json
import sys
from collections import Counter
from pathlib import Path

import numpy as np

from moments import native
from prefix import Q, root, task_root
from .freeze import HERE, TARGETS, empty_audit, matrix, project


def read_target(folder, teacher, pinned=None, pattern="_telecom_default_"):
    [p] = [p for p in Path(folder).glob(teacher + "-*.json") if pattern in p.name]
    raw = p.read_bytes()
    oid = hashlib.sha1(b"blob %d\0" % len(raw)+raw).hexdigest()
    if oid != (TARGETS if pinned is None else pinned)[teacher]:
        raise ValueError("target mismatch")
    return json.loads(raw)["simulations"], hashlib.sha256(raw).hexdigest()


def extract(episodes):
    rows, tasks, seen, audit = [], [], set(), empty_audit()
    for ep in episodes:
        k = task_root("telecom", ep["task_id"])
        ident = k, ep["trial"]
        if ident in seen:
            raise ValueError("duplicate trial")
        seen.add(ident)
        batch = list(project(ep, audit))
        tasks.extend([k]*len(batch))
        rows.extend(batch)
        audit["empty_episodes"] += int(not batch)
    audit.update(episodes=len(seen), tasks=len({k for k,_ in seen}), scored_tasks=len(set(tasks)),
                 trial_histogram=dict(sorted(Counter(Counter(k for k,_ in seen).values()).items())))
    return rows, tasks, audit


def readout(binary, weights, x):
    result = np.empty((len(x), 2), dtype=np.int64)
    if len(weights) not in (1, 2):
        raise ValueError("head count")
    for role, w in enumerate(weights):
        idx = (np.arange(len(x)) if len(weights) == 1 else np.flatnonzero(x[:, 0] == role))
        for start in range(0, len(idx), 2048):
            part = idx[start:start+2048]
            z = x[part]
            out = native(binary, dict(rows=w, features=(z[:, :-1]*Q).tolist(),
                                     encoder=root(["binary-visible-actions", 1])))
            exact = z @ np.asarray(w, dtype=np.int64).T
            if not np.array_equal(out["logits"], exact):
                raise ValueError("Q24 evaluation mismatch")
            result[part] = exact
    return result


def decide(logits):
    d = logits[:, 1]-logits[:, 0]
    return np.where(d == 0, -1, (d > 0).astype(int))


def models(bin_path, frozen, x, counts):
    scores = {k: readout(bin_path, w, x) for k,w in frozen.items()}
    scores["domain_mean"] = scores["airline"] + scores["retail"]
    return dict(always_tool=np.ones(len(x), int), always_reply=np.zeros(len(x), int),
                role=decide(np.array(counts))[x[:,0]],
                opposite=np.where(x[:,1], 0, 1-x[:,2]),
                **{k: decide(v) for k,v in scores.items()})


def ratio(n, d):
    return float(n/d) if d else None


def metrics(pred, target):
    pos = (target == 1)
    good = pred == target
    tp = (good & pos).sum()
    recall = ratio(tp, pos.sum())
    specificity = ratio((good & ~pos).sum(), (~pos).sum())
    return dict(steps=len(pos), abstain=int((pred == -1).sum()), correct=int(good.sum()),
                tool_rate=ratio(pos.sum(), len(pos)), accuracy=ratio(good.sum(), len(pos)),
                tool_precision=ratio(tp, (pred == 1).sum()), tool_recall=recall,
                balanced_accuracy=None if None in (specificity, recall) else (specificity+recall)/2)


def evaluate(predictions, target, roles, tasks, reference="pooled"):
    ids, idx, counts = np.unique(tasks, return_inverse=True, return_counts=True)
    if not len(ids) or not len(target) == len(roles) == len(tasks):
        raise ValueError("target shape")
    correct = {key: np.bincount(idx, weights=(p == target)) for key,p in predictions.items()}
    samples = np.random.default_rng(24122602).integers(0, len(ids), (5000, len(ids)))
    result = {}
    for name,p in predictions.items():
        stats = metrics(p, target)
        for r,role in enumerate(("user", "tool")):
            m = roles == r
            stats["after_"+role] = metrics(p[m], target[m])
        d = (correct[name]-correct[reference])/counts
        stats.update(equal_task=float((correct[name]/counts).mean()), delta=float(d.mean()),
                     win=int((d > 0).sum()), loss=int((d < 0).sum()), tie=int((d == 0).sum()),
                     bootstrap_95=np.quantile(d[samples].mean(axis=1), [.025,.975]).tolist())
        result[name] = stats
    return result


def run(folder, model_file, binary):
    meta = json.loads((HERE / "freeze.json").read_bytes())
    frozen = json.loads(Path(model_file).read_bytes())
    if root(frozen) != meta["model"]:
        raise ValueError("model changed")
    if hashlib.sha256((HERE / "freeze.py").read_bytes()).hexdigest() != meta["source_code"]["freeze.py"]:
        raise ValueError("encoder drift")
    out = {}
    for teacher in TARGETS:
        episodes, digest = read_target(folder, teacher)
        rows, tasks, audit = extract(episodes)
        x, y = matrix(rows)
        predictions = models(binary, frozen, x, meta["role_counts"])
        out[teacher] = dict(archive=digest, exposure=root(sorted(set(tasks))), audit=audit,
                            binary_heads_checked_per_step=len(frozen),
                            results=evaluate(predictions, y[:, 1], x[:, 0], tasks))
    return out


if __name__ == "__main__":
    print(json.dumps(run(*sys.argv[1:]), sort_keys=True, indent=2, allow_nan=False))
