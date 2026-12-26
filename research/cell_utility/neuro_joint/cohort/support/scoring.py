"""Score frozen support-only gates against reserved suffixes. No routing after outcomes."""
import json
from pathlib import Path
import sys
from time import perf_counter

import numpy as np
from scipy.stats import rankdata

from ..hierarchy.scoring import compare
from ..samples import ROUNDS, check
from .fit import DIRECT, HERE, program, stamp
from .gate import GATES
from .panels import G, SEED, cohorts

DRAWS = 10000


def loss(x, y, w, models, indices, coefficients):
    """The three axes are draws, probability heads and held-out rows."""
    p = np.clip(models @ x.T, 0., 1.)
    base = p[:, :1]
    group = p[:, 1:G+1]
    selected = group[np.arange(len(p))[:, None], indices]
    gated = base + coefficients[..., None]*(selected-base)
    actual = np.concatenate([base, p[:, G+1:], gated], axis=1)
    costs = ((actual-y)**2) @ w
    hit = ((actual >= .5) == y) @ w
    gains = costs[:, :1] - ((group-y)**2) @ w
    return costs, hit, gains


def ranking(predicted, actual):
    def ranks(a):
        z = rankdata(a, axis=-1, method="average")
        z -= z.mean(axis=-1, keepdims=True)
        return z / np.where((z != 0).any(axis=-1, keepdims=True),
                            np.linalg.norm(z, axis=-1, keepdims=True), 1.)
    rho = (ranks(predicted)*ranks(actual)).sum(axis=-1)
    return dict(mean=float(rho.mean()), sources=rho.mean(axis=0).tolist(),
                positive_sources=int((rho.mean(axis=0) > 0).sum()),
                top_equal=float((predicted.argmax(axis=-1) == actual.argmax(axis=-1)).mean()))


def audit(coeff, predicted, gain):
    on = coeff > 0
    def active(a):
        return float(a[on].mean()) if on.any() else None
    return dict(coverage=float(on.mean()), weight_mean=float(coeff.mean()), active_gain=active(gain),
                active_oof=active(predicted), active_harm=active(gain < 0),
                actual=float(gain.mean()), optimistic=float((predicted-gain).mean()),
                oof=float(predicted.mean()), by_source=on.mean(axis=0).tolist())


def evaluate(panel, table, start):
    n = len(panel.held)
    def get(k):
        val = table[k][:, :, start:start+n]
        return val.reshape(2*ROUNDS, n, *val.shape[3:])
    beta, picks, coeff = get("weights"), get("selected"), get("coefficients")
    scores, hits, individual = [], [], []
    for i, ids in enumerate(panel.held):
        rows = [panel.data[j] for j in ids]
        x = np.vstack([x for x, _ in rows])
        y = np.concatenate([y for _, y in rows])
        w = np.concatenate([np.full(len(y), 1/(len(ids)*len(y))) for _, y in rows])
        cost, hit, gain = loss(x, y, w, beta[:, i], picks[:, i], coeff[:, i])
        scores.append(cost)
        hits.append(hit)
        individual.append(gain)
    b, h, gains = (np.stack(z, axis=1) for z in (scores, hits, individual))
    counts = np.random.default_rng([SEED, n]).multinomial(n, np.full(n, 1/n), DRAWS)
    meta = {}
    for j, arm in enumerate(DIRECT + GATES):
        val = dict(brier=float(b[:, :, j].mean()), hit=float(h[:, :, j].mean()))
        if arm != "sparse":
            diff = b[:, :, j]-b[:, :, len(DIRECT)]
            val["versus"] = compare(diff.reshape(ROUNDS, 2, n), counts)
        meta[arm] = val
    summaries = {}
    for j, name in enumerate(GATES):
        summaries[name] = audit(coeff[:, :, j], get("predicted")[:, :, j],
                                b[:, :, 0]-b[:, :, len(DIRECT)+j])
    upper = np.maximum(0., gains.max(axis=-1))
    return dict(sources=n, dialogues=len(panel.data), steps=sum(len(y) for _, y in panel.data.values()),
                service_overlap=panel.overlap, metrics=meta, activation=summaries,
                ranks=ranking(get("oof"), gains), oracle_gain=float(upper.mean()),
                oracle_brier=float((b[:, :, 0]-upper).mean()),
                oracle_active=float((upper > 0).mean()))


def score(repo, work):
    work = Path(work)
    frozen = json.loads((HERE/"training.json").read_text())
    check(program() == frozen["program"] and list(DIRECT) == frozen["direct"] and
          list(GATES) == frozen["gates"], "program")
    with np.load(work/"heads.npz", allow_pickle=False) as f:
        arrays = {k: f[k] for k in f.files}
    check(stamp(arrays) == frozen["archive"], "heads")
    start = perf_counter()
    targets, _, _, inputs = cohorts(repo, scoring=True)
    check(inputs == frozen["inputs"], "partitions")
    loaded = perf_counter()
    offset, report = 0, {}
    for name, target in targets.items():
        report[name] = evaluate(target, arrays, offset)
        offset += len(target.held)
    check(offset == arrays["weights"].shape[2], "size")
    gates = {k: all(p["metrics"][k]["versus"]["passed"] for p in report.values())
             for k in ("no_group", "fixed_group")}
    clock = dict(load_s=loaded-start, score_s=perf_counter()-loaded,
                 fit=json.loads((work/"fit_time.json").read_text()))
    (work/"timing.json").write_text(json.dumps(clock, sort_keys=True, indent=1)+"\n")
    return dict(panels=report, archive=frozen["archive"], gates=gates, draws=DRAWS)


if __name__ == "__main__":
    print(json.dumps(score(*sys.argv[1:]), sort_keys=True, indent=1, allow_nan=False))
