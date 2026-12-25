"""Retrospective policy replay on immutable all_open scores and paid path outcomes."""
from hashlib import sha256
from itertools import product
import json
from pathlib import Path
import sys

import numpy as np

from guard import decide
from native import build

MANIFEST = "e6aac12e0ef8afef95ed52dba046281960d365ed1b812d7c1e74b4a08a45187c"
INITIAL, CAP, QUERY = 10368, 25184, 1260
COST = (3504, 3504, 3600, 5328)
KAPPA = .01 / 18336
PATHS = [()] + [(i,) for i in range(4)] + list(product(range(4), repeat=2))
MAC = np.array([INITIAL + sum(COST[i] for i in p) for p in PATHS])
GROUP = [np.array([i for i, p in enumerate(PATHS) if p and p[0] == m])
         for m in range(4)]


def read(root, pins, label):
    name = f"evidence_{label}.npz"
    path = root / name
    if sha256(path.read_bytes()).hexdigest() != pins[name]:
        raise ValueError(f"wrong frozen evidence {name}")
    with np.load(path, allow_pickle=False) as data:
        scores = data["all_open__scores"].astype(float)
        utility = data["path_utility"].astype(float)
        quality = np.exp(-data["path_losses"].astype(float))
        np.testing.assert_allclose(utility, .55*quality.mean(2) + .45*quality.prod(2),
                                   rtol=0, atol=3e-6)
        np.testing.assert_array_equal(data["path_mac"], MAC)
        np.testing.assert_array_equal(scores.argmax(1), data["all_open__path_id"])
        if (scores.shape != (1024, 21) or not np.isfinite(scores).all()
                or not np.isfinite(utility).all() or np.any(scores[:, 0] != 0)
                or MAC.max() + QUERY > CAP):
            raise ValueError("invalid score panel or ledger")
        net = utility - KAPPA*MAC
        return scores, net - net[:, :1], data["fixed__path_id"]


def candidates(scores):
    """Precommitted second action. No payoff or future observation is used."""
    plans = np.stack([g[scores[:, g].argmax(1)] for g in GROUP], axis=1)
    return plans, np.take_along_axis(scores, plans, axis=1)


def radius(scores, gains):
    # Simultaneous one-sided bound across all 20 nonempty plans per request.
    errors = (scores[:, 1:] - 1000*gains[:, 1:]).max(1)
    rank = (95*(len(errors) + 1) + 99)//100
    return max(0., float(np.sort(errors)[rank - 1]))


def policy(call, scores, margin, compare_unpaid):
    plans, values = candidates(scores)
    selected = []
    for row, ids in zip(values, plans):
        def critic(live):
            if live != 15:
                raise ValueError("incomplete plan set for V2 replay")
            stop = 1000*KAPPA*QUERY if compare_unpaid else 0.
            return [stop, *row.tolist()], [0., margin, margin, margin, margin]

        # The charge here is the first step. A second committed step is
        # charged below. This experiment can afford even the longest plan.
        d = decide(call, CAP - INITIAL, 0, QUERY, 15, COST, critic)
        idx = int(ids[d.action - 1]) if d.action else 0
        path = PATHS[idx]
        suffix = sum(COST[i] for i in path[1:])
        if (not d.queried or d.remaining < suffix
                or CAP - d.remaining + suffix != MAC[idx] + QUERY):
            raise ValueError("invalid action accounting")
        selected.append(idx)
    return np.asarray(selected, dtype=np.int64)


def evaluate(call, data, margin):
    scores, gains, fixed = data
    plain = policy(call, scores, 0., False)
    guarded = policy(call, scores, margin, True)
    index = np.arange(len(gains))
    plain_net = gains[index, plain] - KAPPA*QUERY
    guarded_net = gains[index, guarded] - KAPPA*QUERY
    errors = (scores[:, 1:] - 1000*gains[:, 1:]).max(1)
    if np.any((guarded != 0) & (guarded_net < -1e-12) & (errors <= margin)):
        raise AssertionError("loss with simultaneous coverage")
    return dict(requests=len(gains), fixed_gain=float(gains[index, fixed].mean()),
                plain_gain=float(plain_net.mean()),
                plain_rerouted=int((plain != scores.argmax(1)).sum()),
                guarded_gain=float(guarded_net.mean()),
                guarded_mean_mac=float((MAC[guarded] + QUERY).mean()),
                guarded_accepted=int((guarded != 0).sum()),
                guarded_accepted_losses=int(((guarded != 0) & (guarded_net < 0)).sum()),
                simultaneous_misses=int((errors > margin).sum()),
                first=np.bincount([0 if i == 0 else PATHS[i][0]+1 for i in guarded],
                                  minlength=5).tolist(),
                guarded_path_sha256=sha256(guarded.astype("u1").tobytes()).hexdigest())


def aggregate(records, split):
    rows = [r[split] for r in records]
    return {**{k: sum(z[k] for z in rows) for k in ("requests", "plain_rerouted",
                "guarded_accepted", "guarded_accepted_losses", "simultaneous_misses")},
            **{k: float(np.mean([z[k] for z in rows])) for k in
               ("fixed_gain", "plain_gain", "guarded_gain", "guarded_mean_mac", "screened_gain")},
            "first": np.sum([z["first"] for z in rows], axis=0).tolist()}


def run(root, call):
    manifest = (root / "artifact-manifest.json").read_bytes()
    if sha256(manifest).hexdigest() != MANIFEST:
        raise ValueError("wrong control_v2 manifest")
    pins = {row["path"]: row["sha256"] for row in json.loads(manifest)["files"]}
    records = []
    for seed, mode, arm in product((11, 23, 37), ("hepta", "ordinary"), ("latest", "initial_only")):
        label = f"{seed}_{mode}_{arm}"
        r = radius(*read(root, pins, label + "_gate")[:2])
        record = dict(model=label, radius_x1000=r)
        for split in ("select", "test", "ood"):
            result = evaluate(call, read(root, pins, label + "_" + split), r)
            if split == "select":
                record["enable_before_query"] = result["guarded_gain"] > 0
            result["screened_gain"] = result["guarded_gain"] if record["enable_before_query"] else 0.
            record[split] = result
        records.append(record)
    summary = {k: aggregate(records, k) for k in ("select", "test", "ood")}
    return dict(manifest_sha256=MANIFEST, models_enabled=sum(
        r["enable_before_query"] for r in records), summary=summary, records=records)


if __name__ == "__main__":
    with build(sys.argv[1]) as (call, _, report):
        result = run(Path(sys.argv[2]), call)
        result["build"] = report
        print(json.dumps(result, indent=2, allow_nan=False))
