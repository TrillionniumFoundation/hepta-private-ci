"""Recompute locally. Keep predictions, labels and group membership in memory only."""
import json
from pathlib import Path

import numpy as np

from prefix import root
from transfer_domain.dialogue import events
from transfer_domain.methods.model import DEV, SCHEMA
from neuro_joint.relay.corpus import load
from neuro_joint.relay.fit import SEEDS
from neuro_joint.relay.native_edit.native import Native
from neuro_joint.relay.online_feedback.lock import bind
from neuro_joint.relay.online_feedback.scoring import stream
from neuro_joint.relay.online_feedback.transport import Cluster
from neuro_joint.relay.reduction.edit.adapt import assignment
from neuro_joint.relay.reduction.fit import extract
from neuro_joint.relay.source_credit.panels import additional, read_blob, service_group
from .accounting import ARMS, UPSTREAM, check, read

NAMES = ("baseline", *ARMS)


def roster(repo, split, excluded=None):
    known = {row["service_name"] for row in json.loads(read_blob(repo, SCHEMA["train"]))}
    if split == "dev":
        files = events.git(repo, "ls-tree", DEV).decode().splitlines()
        batches = (json.loads(read_blob(repo, oid)) for _, _, oid, name in map(str.split, files)
                   if name != "schema.json")
    else:
        batches = (items for _, _, items in events.data(repo, split))
    names, types = [], []
    seen = set()
    for records in batches:
        for row in records:
            history = root([events.tokens(t["utterance"]) for t in row["turns"] if t["speaker"] == "USER"])
            if excluded is not None and (history in excluded or history in seen):
                continue
            seen.add(history)
            services = row["services"]
            names.append(services[0].split("_")[0] if len(services) == 1 else "multi")
            types.append(service_group(row, known))
    return np.array(names), np.array(types), root(sorted(seen))


def task_groups(services, types=None, include=None):
    active = np.ones(len(services), bool) if include is None else include
    single = (services != "multi") & active
    groups = {"single": single, "multi": active & ~single}
    small = np.zeros(len(services), dtype=bool)
    for name in np.unique(services[single]):
        rows = active & (services == name)
        if rows.sum() >= 50:
            groups["single/" + name] = rows
        else:
            small |= rows
    if small.any():
        groups["single/pooled_small"] = small
    if types is not None:
        for name in np.unique(types):
            groups["schema/" + name] = types == name
    return {k: v for k, v in groups.items() if v.any()}


def brier(y, ids, series):
    _, labels, sizes = np.unique(ids, return_inverse=True, return_counts=True)
    return {k: float(np.mean(np.bincount(labels, weights=((v-y)**2).mean(axis=0)) / sizes))
            for k, v in series.items()}


def compare(actual, expected):
    error = max(abs(actual[k] - expected[k]) for k in NAMES)
    check(error < 1e-12, "drift in Brier")
    return error


def models(saved, constants):
    for seed in SEEDS:
        p = {k: np.ascontiguousarray(v, float) for k, v in extract(saved, seed, "mlp").items()}
        yield str(seed), p, constants[str(seed) + "_limits"]


def online(data, groups, saved, constants, archive, fixed):
    scores = {k: np.zeros((len(SEEDS), len(data.y))) for k in NAMES}
    labels = np.full(len(data.half), -1)
    with Cluster() as cluster:
        for i, (s, p, hi) in enumerate(models(saved, constants)):
            cluster.load(int(s), p, hi)
            for arm in ARMS:
                series, snaps, cost, _ = stream(cluster, data, groups, arm, False)
                check(cost == fixed["seeds"][s][arm]["complete"], "session costs")
                for j, stage in ((3, "half"), (7, "complete")):
                    check(np.array_equal(snaps[j], archive[f"{s}_{arm}_{stage}"]), "coefficient")
                for j, g in enumerate(groups):
                    labels[data.ids[g]] = j
                    scores[arm][i, g] = series[j][:, 0]
                    if arm == "mixed":
                        scores["baseline"][i, g] = series[j][:, 1]
                    else:
                        check(np.array_equal(scores["baseline"][i, g], series[j][:, 1]), "Q8")
    drift = []
    for j, g in enumerate(groups):
        sub = {k: v[:, g] for k, v in scores.items()}
        if j == 0:
            check(all(np.array_equal(sub[a], sub["baseline"]) for a in ARMS), "first")
        drift.append(compare(brier(data.y[g], data.ids[g], sub), fixed["scores"]["sources"][j]))
    keep = labels[data.ids] > 0
    pred = {k: v[:, keep] for k, v in scores.items()}
    return labels, keep, pred, max(drift)


def frozen(core, data, saved, constants, archive):
    predictions = {k: [] for k in NAMES}
    for s, p, hi in models(saved, constants):
        z, q = core.features(data.x, p, hi)
        predictions["baseline"].append(q)
        for arm in ARMS:
            predictions[arm].append(np.clip(q + z @ archive[f"{s}_{arm}_complete"], 0, 1))
    return {k: np.stack(v) for k, v in predictions.items()}


def evaluate(repo, folder, analyze):
    w = Path(folder)
    lock, base, saved, constants, archive = bind(w, w/"reduction", w/"compact", w/"native")
    check(lock == json.loads((UPSTREAM/"frozen.json").read_text()), "online lock")
    fixed = read("results.json")
    prior = json.loads((UPSTREAM.parent/"native_edit/results.json").read_text())
    data = load(repo, "train")
    check(data.meta == base["inputs"] == fixed["corpus"] and
          np.array_equal(saved["histories"], data.histories), "train")
    groups = assignment(data)
    names, _, digest = roster(repo, "train")
    check(digest == data.meta["history_digest"] and len(names) == len(data.half), "train roster")
    labels, keep, scores, drift = online(data, groups, saved, constants, archive, fixed)
    strata = task_groups(names, include=labels > 0)
    strata.update({f"source/{j}": labels == j for j in range(1, 8)})
    post = analyze(data.y[keep], data.ids[keep], scores, strata)
    drift = max(drift, compare(post["brier"], fixed["scores"]["post"]))
    train = set(data.histories)
    del data, scores
    core = Native()
    test = load(repo, "test")
    check(test.meta == prior["corpus"] and train.isdisjoint(test.histories), "test")
    names, types, digest = roster(repo, "test")
    check(digest == test.meta["history_digest"] and len(names) == len(test.half), "test roster")
    scores = frozen(core, test, saved, constants, archive)
    test_rows = analyze(test.y, test.ids, scores, task_groups(names, types))
    expected = {k: v["brier"] for k, v in prior["summary"]["complete"].items()}
    test_error = compare(test_rows["brier"], expected)
    seen = set(test.histories)
    del test, scores
    dev, strata, metadata = additional(repo, train, seen)
    names, types, digest = roster(repo, "dev", train | seen)
    check(np.array_equal(types, strata) and digest == metadata["histories"], "dev roster")
    scores = frozen(core, dev, saved, constants, archive)
    dev_rows = analyze(dev.y, dev.ids, scores, task_groups(names, types))
    return dict(online=post, test=test_rows, dev=dev_rows, dev_coverage=metadata,
                checks=dict(online_brier_error=drift, test_brier_error=test_error,
                            snapshots_equal=True, first_equal=True, full_bytes_equal=True))
