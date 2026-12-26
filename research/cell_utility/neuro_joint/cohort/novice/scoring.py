"""Score equal-budget arms on a common dialogue suffix. No scoring feedback in fixed n runs."""
import json
from pathlib import Path
import sys
from time import perf_counter

import numpy as np

from ..online.paths import Ridge
from ..samples import check
from ..support.fit import HERE as SUPPORT, stamp
from ..support.panels import cohorts
from .fit import ARMS, EPS, HERE, LAMBDA, N, PREVIOUS, program

DRAWS, SEED = 10000, 26122856
GROUPS = ("test", "dev", "absent", "related")
PRIMARY = ("novice", "16", "online")


def predictions(raw, alpha):
    out = np.clip(raw, 0., 1.)
    if out.shape[1] == len(ARMS):
        out[:, 6] = out[:, 3] + alpha[:, None]*(out[:, 6]-out[:, 3])
    return out


def receiver(sequence, beta, gram, alpha):
    x = np.concatenate([z for z, _ in sequence])
    y = np.concatenate([v for _, v in sequence])
    w = np.concatenate([np.full(len(v), 1/(len(v)*len(sequence))) for _, v in sequence])
    loss = {}
    for j, n in enumerate(N):
        count = len(ARMS) if n == 16 else len(ARMS)-1
        results = []
        for k in range(len(LAMBDA)):
            raw = beta[j, k, :, :count] @ x.T
            p = predictions(raw, alpha)
            results.append((((p-y)**2) @ w).mean(axis=0))
        loss[str(n)] = np.stack(results)
    loss["novice"] = np.mean([loss[k] for k in ("1", "2", "4", "8")], axis=0)
    evolving = []
    for k, reg in enumerate(LAMBDA):
        state = Ridge(gram, reg, beta[-1, k])
        scores = []
        for z, v in sequence:
            raw = state.predict(z)
            p = predictions(raw, alpha)
            scores.append(((p-v)**2).mean(axis=(0, 2)))
            state.observe(z, v, raw)
        evolving.append(np.mean(scores, axis=0))
    loss["online"] = np.stack(evolving)
    return loss


def compare(gain, counts):
    n = len(gain)
    draws = counts @ gain/n
    lower = float(np.quantile(draws, .05/9))
    return dict(gain=float(gain.mean()), wins=int((gain > 0).sum()), worst=float(gain.min()),
                lower=lower, by_source=gain.tolist(),
                passed=bool(gain.mean() >= .001 and (gain > 0).sum() > n/2 and lower > 0))


def effects(loss):
    """Split G4-L.5 symmetrically into a penalty effect and a prior effect."""
    local, shared = loss[:, :, 0], loss[:, :, 3]
    raw = shared[:, 1] - local[:, 0]
    prior = (shared-local).mean(axis=1)
    strength = .5*((local[:, 1]-local[:, 0])+(shared[:, 1]-shared[:, 0]))
    check(np.max(np.abs(raw-prior-strength)) < EPS, "effect decomposition")
    return dict(original=float(raw.mean()), prior=float(prior.mean()), penalty=float(strength.mean()))


def summarize(group, roster, rows):
    peers = [j for j, row in enumerate(roster) if (
        row["panel"] == group if group in GROUPS[:2] else row["related"] == (group == "related"))]
    services = sorted({roster[j]["service"] for j in peers})
    n = len(services)
    counts = np.random.default_rng([SEED, GROUPS.index(group)]).multinomial(n, np.full(n, 1/n), DRAWS)
    result = {}
    for stage in rows[0]:
        values = np.stack([np.mean([rows[j][stage] for j in peers if roster[j]["service"] == k], axis=0)
                           for k in services])
        means = {str(reg): dict(zip(ARMS[:values.shape[-1]], values[:, k].mean(axis=0).tolist(), strict=True))
                 for k, reg in enumerate(LAMBDA)}
        controls = {str(reg): compare(values[:, k, 0]-values[:, k, 3], counts)
                    for k, reg in enumerate(LAMBDA)}
        result[stage] = dict(brier=means, versus=controls, decomposition=effects(values))
    return dict(services=services, receivers=len(peers), sources=n,
                dialogues=sum(roster[j]["held"] for j in peers), stages=result)


def drift(panels):
    current = json.loads((PREVIOUS/"results.json").read_text())["panels"]
    static = json.loads((SUPPORT/"results.json").read_text())["panels"]
    errors = []
    for key, panel in panels.items():
        for stage, source in (("16", static), ("online", current)):
            if key not in source:
                continue
            old = source[key]["metrics"]
            new = panel["stages"][stage]["brier"]
            paired = {"global": "no_group", "centroid": "fixed_group", "nearest4": "nearest4",
                      "selected": "sparse" if stage == "16" else "selected"}
            errors.append(abs(new["0.5"]["local"]-old["local"]["brier"]))
            errors.extend(abs(new["4.0"][arm]-old[k]["brier"]) for arm, k in paired.items())
    check(max(errors) < EPS, "known losses")
    return max(errors)


def score(repo, work):
    folder = Path(work)
    frozen = json.loads((HERE/"training.json").read_text())
    check(frozen["program"] == program(), "code")
    old = json.loads((SUPPORT/"training.json").read_text())
    with np.load(folder/"weights.npz", allow_pickle=False) as f:
        values = {k: f[k] for k in f.files}
    check(stamp(values) == frozen["archive"] and frozen["source"] == old["archive"], "weights")
    start = perf_counter()
    panels, _, _, inputs = cohorts(repo, scoring=True)
    check(inputs == old["inputs"], "input")
    loaded = perf_counter()
    rows, roster = [], frozen["roster"]
    for key, panel in panels.items():
        for held in panel.held:
            i = len(rows)
            check(roster[i]["panel"] == key and roster[i]["held"] == len(held), "order")
            rows.append(receiver([panel.data[j] for j in held], values["beta"][:, :, i],
                                 values["gram"][i], values["alpha"][i]))
    check(len(rows) == len(roster), "coverage")
    report = {k: summarize(k, roster, rows) for k in GROUPS}
    gates = {k: {stage: report[k]["stages"][stage]["versus"]["0.5"]["passed"] for stage in PRIMARY}
             for k in GROUPS[:3]}
    error = drift(report)
    timing = dict(score_load_s=loaded-start, score_s=perf_counter()-loaded,
                  **json.loads((folder/"prepare.json").read_text()))
    (folder/"timing.json").write_text(json.dumps(timing, sort_keys=True, indent=1)+"\n")
    return dict(panels=report, gates=gates, draws=DRAWS, archive=frozen["archive"], old_error=error)


if __name__ == "__main__":
    print(json.dumps(score(*sys.argv[1:]), sort_keys=True, indent=1, allow_nan=False))
