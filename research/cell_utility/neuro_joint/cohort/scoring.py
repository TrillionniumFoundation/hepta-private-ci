"""Only the locked heads and graphs can be scored on the held-out receiver dialogues."""
import json
from pathlib import Path
import sys
from time import perf_counter

import numpy as np

from .fit import HERE, program, stamp
from .links import ARMS
from .samples import EVAL, POOLS, ROUNDS, SEED, SOURCES, check, materialize, roster

DRAWS = 10000


def score_heads(data, held, weights):
    shape = weights.shape[:-1]
    brier, hit = np.empty(shape), np.empty(shape)
    for i, rows in enumerate(held):
        x = np.vstack([data[j][0] for j in rows])
        y = np.concatenate([data[j][1] for j in rows])
        w = np.concatenate([np.full(len(data[j][1]), 1 / len(data[j][1])) for j in rows])
        beta = weights[..., i, :].reshape(-1, 321)
        p = np.clip(beta @ x.T, 0, 1)
        brier[..., i] = (((p-y)**2 @ w) / len(rows)).reshape(shape[:-1])
        hit[..., i] = ((((p >= .5) == y) @ w) / len(rows)).reshape(shape[:-1])
    check(np.isfinite(brier).all() and np.isfinite(hit).all(), "scores")
    return brier, hit


def turnover(a, b):
    """Average fraction of fresh addresses in the two selected positions."""
    retained = (a[..., :, None] == b[..., None, :]).any(axis=-1)
    return float(1. - retained.mean())


def topology(split, graph, level, arm):
    if arm in ("all", "local"):
        return None
    graph = graph[:, :, ARMS.index(arm)]
    addresses = graph[:, level].astype(int)
    k = POOLS[level]
    if arm == "copies":
        physical = addresses % SOURCES
    else:
        physical = addresses
    same = split.providers[physical] == split.targets[None, :, None]
    def effective(ids):
        counts = np.array([np.bincount(v.ravel(), minlength=k) for v in ids])
        return float(np.mean((2*SOURCES)**2 / (counts**2).sum(axis=1)))
    return dict(same_edge=float(same.mean()), any_same_receivers=float(same.any(axis=2).sum(axis=1).mean()),
                both_same_receivers=float(same.all(axis=2).sum(axis=1).mean()),
                effective_addresses=effective(addresses), effective_distinct=effective(physical),
                two_distinct=float((physical[:, :, 0] != physical[:, :, 1]).mean()),
                resample_turnover=turnover(addresses[:-1], addresses[1:]),
                growth_turnover=turnover(graph[:, level-1], addresses) if level else None)


def comparison(candidate, other, counts):
    # Keep all 32 supply re-draws paired in each source, then bootstrap sources.
    paired = other - candidate
    by_source = paired.mean(axis=0)
    by_draw = paired.mean(axis=1)
    bootstrap = (counts @ by_source) / SOURCES
    bounds = np.quantile(bootstrap, [.01, .025, .975]).tolist()
    gain = float(by_source.mean())
    helped = int((by_source > 0).sum())
    return dict(gain=gain, source_gains=by_source.tolist(), lower_01=bounds[0],
                interval_95=bounds[1:], wins=helped, ties=int((by_source == 0).sum()),
                losses=int((by_source < 0).sum()), worst=float(by_source.min()),
                worst_receiver=int(by_source.argmin()),
                drop_one_min=float((by_source.sum() - by_source.max()) / (SOURCES-1)),
                rounds_better=int((by_draw > 0).sum()),
                rounds_range=[float(by_draw.min()), float(by_draw.max())],
                passed=gain >= .001 and helped >= 14 and bounds[0] > 0.)


def summarize(split, graph, brier, hit):
    records = {}
    for level, k in enumerate(POOLS):
        table = {}
        for j, arm in enumerate(ARMS):
            b = brier[:, level, j]
            h = hit[:, level, j]
            per_round = b.mean(axis=1)
            table[arm] = dict(brier=float(b.mean()), hit=float(h.mean()),
                              worst_receiver_brier=float(b.mean(axis=0).max()),
                              round_range=[float(per_round.min()), float(per_round.max())],
                              topology=topology(split, graph, level, arm))
        records[str(k)] = table
    index = ARMS.index("joint")
    counts = np.random.default_rng([SEED, 6]).multinomial(
        SOURCES, np.full(SOURCES, 1/SOURCES), size=DRAWS)
    def versus(a, b):
        return comparison(a, b, counts)
    main = brier[:, -1, index]
    paired = {a: versus(main, brier[:, -1, ARMS.index(a)]) for a in ARMS if a != "joint"}
    paired.update({f"joint_{k}": versus(main, brier[:, i, index]) for i, k in enumerate(POOLS[:-1])})
    density = [records[str(k)]["joint"]["topology"]["same_edge"] for k in POOLS]
    gates = dict(clustering=density[-1] >= .2 and density[-1] > density[0],
                 selection=all(paired[k]["passed"] for k in ("random", "permuted", "fixed", "local")),
                 growth=paired["joint_26"]["passed"])
    changes = {arm: [float((brier[:, i, j] - brier[:, i+1, j]).mean()) for i in (0, 1)]
               for j, arm in enumerate(ARMS)}
    return dict(metrics=records, joint_104_vs=paired, adjacent_gains=changes, gates=gates)


def score(repo, folder):
    folder = Path(folder)
    locked = json.loads((HERE/"training.json").read_text())
    check(locked["program"] == program() and locked["pools"] == list(POOLS) and
          locked["arms"] == list(ARMS) and locked["rounds"] == ROUNDS, "source binding")
    with np.load(folder/"heads.npz", allow_pickle=False) as f:
        arrays = {k: f[k] for k in f.files}
    check(stamp(arrays) == locked["weights"], "weights or graph")
    start = perf_counter()
    split = roster(repo)
    check(split.meta == locked["split"], "roster")
    data = materialize(repo, split, held=True)
    check(len(data) == SOURCES * EVAL, "held population")
    loaded = perf_counter()
    brier, hit = score_heads(data, split.held, arrays["weights"])
    report = summarize(split, arrays["graph"], brier, hit)
    done = perf_counter()
    report.update(training=locked["weights"], dialogues=len(data),
                  steps=sum(len(y) for _, y in data.values()),
                  calls=sum(int(y.sum()) for _, y in data.values()), draws=DRAWS)
    clock = dict(load_s=loaded-start, score_s=done-loaded, fit=json.loads((folder/"fit_time.json").read_text()))
    (folder/"timing.json").write_text(json.dumps(clock, sort_keys=True, indent=1) + "\n")
    return report


if __name__ == "__main__":
    print(json.dumps(score(*sys.argv[1:]), sort_keys=True, indent=1, allow_nan=False))
