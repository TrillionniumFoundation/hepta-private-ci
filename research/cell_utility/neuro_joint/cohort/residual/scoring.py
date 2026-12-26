"""Routes use pre-decision features and strict within-dialogue feedback. No performance oracle."""
import json
from pathlib import Path
import sys
from time import perf_counter

import numpy as np

from ..samples import check
from ..support.fit import stamp
from .fit import HERE, program
from .records import K, SEED, SPLITS, TASKS, adjust, age, load, previous, profile, targets

ARMS = ("global", "all_feedback", "reset", "pooled", "anonymous", "visible", "cue", "sticky",
        "wide_pooled", "wide_anonymous", "wide_visible", "other")
PRIMARY = ("anonymous", "visible")
DRAWS = 10000


def routing(score, advantage, start):
    correction = 4*previous(advantage, start)/(4+age(start))[:, None]
    return (score+correction).argmax(axis=1)


def risks(p, mu):
    return (p-mu)**2+mu*(1-mu)


def forecast(batch, model, split):
    y, truth = targets(batch, model["levels"], split)
    raw = np.clip(batch.x @ model["global_head"], 0., 1.)
    full_feedback = adjust(raw, y, batch.first)
    reset = adjust(raw, y, batch.reset)
    inform = profile(batch.x, batch.reset) @ model["router"]
    old_inform = profile(batch.x, batch.first) @ model["router"]
    cue = inform.argmax(axis=1)
    visible = np.minimum(batch.service, K)
    records = {}
    idx = np.arange(len(visible))
    for j, task in enumerate(TASKS):
        p = reset[:, j]
        z = np.column_stack([np.ones(len(p)), 2*p-1])
        compact = np.clip(p[:, None]+z @ model["small"][j].T, 0., 1.)
        wide = np.clip(p[:, None]+batch.x @ model["full"][:, :, j].T, 0., 1.)
        # Feedback only enters through previous() in routing, never at the current step.
        benefit = (compact[:, -1:]-y[:, j:j+1])**2-(compact[:, :K]-y[:, j:j+1])**2
        anon = routing(inform, benefit, batch.reset)
        sticky = routing(old_inform, benefit, batch.first)
        out = np.stack([raw[:, j], full_feedback[:, j], p, compact[:, -1], compact[idx, anon],
                        compact[idx, visible], compact[idx, cue], compact[idx, sticky],
                        wide[:, -1], wide[idx, anon], wide[idx, visible]], axis=1)
        def evaluate(mu):
            cost = risks(out, mu[:, None])
            other = (risks(compact[:, :K], mu[:, None]).sum(axis=1)-cost[:, 4])/(K-1)
            return np.column_stack([cost, other])
        pooled = out[:, 3]
        changes = out[:, 4:6]-pooled[:, None]
        alignment = 2*(y[:, j]-pooled)[:, None]*changes
        records[task] = dict(real=evaluate(y[:, j]), expected=evaluate(truth[:, j]),
                             match=(anon == batch.service), cue_match=(cue == batch.service),
                             changed=(anon != cue), alignment=alignment, square=changes**2)
    return records


def strata(batch):
    length = age(batch.reset)
    for phase, label in enumerate(("stable", "switch")):
        for seen, name in ((True, "known"), (False, "novel")):
            eligible = (batch.phase == phase) & ((batch.service < K) == seen)
            yield label+"_"+name, eligible
            if seen:
                yield label+"_"+name+"_early", eligible & (length < 4)
                yield label+"_"+name+"_late", eligible & (length >= 4)


def weights(batch, mask):
    # Retain cells with at least 20 distinct dialogues for the service and stratum.
    idx = np.flatnonzero(mask)
    pair = batch.service[idx]*(len(batch.keys)+1)+batch.group[idx]
    unique, inverse, lengths = np.unique(pair, return_inverse=True, return_counts=True)
    svc = unique//(len(batch.keys)+1)
    keys, count = np.unique(svc, return_counts=True)
    keep = keys[count >= 20]
    selected = np.isin(batch.service[idx], keep)
    ids = idx[selected]
    bins = np.searchsorted(keep, batch.service[ids])
    w = 1/(lengths[inverse[selected]]*count[count >= 20][bins])
    check(np.allclose(np.bincount(bins, weights=w), 1.), "weights")
    audit = dict(steps=len(idx), covered_steps=len(ids), services=len(keys), sources=len(keep),
                 dialogues=int(len(np.unique(batch.group[ids]))),
                 service_dialogues=count[count >= 20].tolist(), discarded=int((count < 20).sum()))
    return ids, bins, w, audit


def summarize(record, ids, bins, w, counts, control):
    def reduce(a):
        if a.ndim == 1:
            return np.bincount(bins, weights=w*a[ids])
        return np.stack([reduce(v) for v in a.T], axis=1)
    def mean(a):
        return float(reduce(a).mean())
    loss = reduce(record["real"])
    n = len(loss)
    results = dict(brier=dict(zip(ARMS, loss.mean(axis=0).tolist(), strict=True)),
                   route_match=mean(record["match"]), cue_match=mean(record["cue_match"]),
                   route_changed=mean(record["changed"]), comparisons={})
    for i, name in enumerate(PRIMARY):
        gap = loss[:, 3]-loss[:, 4+i]
        lower = np.quantile(counts @ gap/n, .05/8)
        check(np.allclose(reduce(record["alignment"][:, i]-record["square"][:, i]), gap,
                          atol=1e-12), "decomposition")
        results["comparisons"][name] = dict(gain=float(gap.mean()), lower=float(lower),
            wins=int((gap > 0).sum()), by_source=gap.tolist(), worst=float(gap.min()),
            alignment=mean(record["alignment"][:, i]), square=mean(record["square"][:, i]),
            passed=bool(gap.mean() >= .001 and (gap > 0).sum() > n/2 and lower > 0))
    raw = record["real"][:, 3]-record["real"][:, 4]
    results["matched_gain_contribution"] = mean(raw*record["match"])
    results["mismatch_gain_contribution"] = mean(raw*(~record["match"]))
    if control:
        expected = reduce(record["expected"]).mean(axis=0)
        results["conditional"] = dict(zip(ARMS, expected.tolist(), strict=True))
    return results


def score(repo, work):
    folder = Path(work)
    frozen = json.loads((HERE/"training.json").read_text())
    check(program() == frozen["program"], "code")
    with np.load(folder/"model.npz", allow_pickle=False) as f:
        model = {k: f[k] for k in f.files}
    check(stamp(model) == frozen["archive"], "frozen model")
    seen = set(model["keys"].tolist())
    output, gates, controls = {}, {}, {}
    times = dict(train=json.loads((folder/"prepare.json").read_text()))
    for split in SPLITS[1:]:
        start = perf_counter()
        batch = load(repo, split, seen, model["names"].tolist())
        ready = perf_counter()
        records = forecast(batch, model, split)
        tables = {}
        gates[split], controls[split] = {}, {}
        for j, (name, mask) in enumerate(strata(batch)):
            ids, bins, w, audit = weights(batch, mask)
            n = audit["sources"]
            report = dict(coverage=audit)
            if n:
                counts = np.random.default_rng([SEED, SPLITS.index(split), j]).multinomial(n, np.full(n, 1/n), DRAWS)
                report["tasks"] = {k: summarize(v, ids, bins, w, counts, k != "actual")
                                   for k, v in records.items()}
            if name in ("stable_known", "switch_known"):
                check(n > 0, "known service population")
                tasks = report["tasks"]
                gates[split][name] = {k: tasks["actual"]["comparisons"][k]["passed"] for k in PRIMARY}
                controls[split][name] = {}
                for k in TASKS[1:]:
                    c = tasks[k]["conditional"]
                    controls[split][name][k] = c["pooled"]-c["visible"]
            tables[name] = report
        output[split] = dict(metadata=batch.info, tables=tables)
        times[split] = dict(load_s=ready-start, replay_s=perf_counter()-ready)
    (folder/"timing.json").write_text(json.dumps(times, sort_keys=True, indent=1)+"\n")
    return dict(archive=frozen["archive"], panels=output, gates=gates, draws=DRAWS, controls=controls)


if __name__ == "__main__":
    print(json.dumps(score(*sys.argv[1:]), sort_keys=True, indent=1, allow_nan=False))
