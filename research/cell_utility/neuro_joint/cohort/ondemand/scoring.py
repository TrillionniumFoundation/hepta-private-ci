"""Scoring uses the sealed endpoint heads. No endpoint can ask for another model."""
import json
from pathlib import Path
import sys
from time import perf_counter

import numpy as np

from .acquire import BUDGETS, MAIN, POLICIES
from .fit import FAULTS, GROWTH, HERE, TESTED, program
from .wire import LOCAL, TASKS
from ..growth.panels import SPLITS, receivers
from ..growth.scoring import assess
from ..samples import check
from ..support.fit import stamp

SEED, DRAWS = 26123042, 10000
PAIRS = (("adjacent", "global"), ("free", "global"), ("adjacent", "free"))
Q = .05/(len(SPLITS)*len(PAIRS))


def paired(delta, counts):
    n = len(delta)
    lower = float(np.quantile(counts @ delta/n, Q))
    wins = int((delta > 0).sum())
    return dict(gain=float(delta.mean()), wins=wins, worst=float(delta.min()), lower=lower,
                sources=delta.tolist(), passed=bool(delta.mean() >= .001 and wins > n/2 and lower > 0))


def compare(n, si, values):
    rng = np.random.default_rng([SEED, si])
    counts = rng.multinomial(n, np.full(n, 1/n), DRAWS)
    result = {}
    for method, against in PAIRS:
        losses = values[:, :, BUDGETS.index(MAIN)]
        gap = losses[:, :, POLICIES.index(against)]-losses[:, :, POLICIES.index(method)]
        summary = paired(gap.mean(axis=1), counts)
        summary.update(per_order=gap.mean(axis=0).tolist())
        result[method+"_over_"+against] = summary
    return result


def evaluate(groups, split, data, frozen):
    n = len(groups)
    stats = frozen["panels"][split]
    heads, chosen, faults, valid = [data[split+"_"+k] for k in ("heads", "selected", "faults", "valid")]
    risk = np.full(valid.shape, np.nan)
    for j, group in enumerate(groups):
        wanted = valid[j]
        scores, _, _ = assess([(x, y[:, :TASKS]) for x, y in group], heads[j, wanted])
        risk[j, wanted] = scores.mean(axis=1)
    ix = np.arange(n)[:, None, None, None]
    runs, failure = risk[ix, chosen], risk[ix, faults]
    check(np.isfinite(runs).all() and np.isfinite(failure).all(), "unloaded model")
    check(np.array_equal(runs[:, :, 0], np.broadcast_to(risk[:, None, :1], runs[:, :, 0].shape)), "one")
    local = float(risk[:, LOCAL].mean())
    global_head = float(risk[:, 0].mean())
    old = json.loads((GROWTH/"results.json").read_text())["panels"][split]["brier"]
    drift = max(abs(local-old["local"]["main"]), abs(global_head-old["global"]["main"]))
    check(drift < 1e-12, "baseline replay")
    summary = compare(n, SPLITS.index(split), runs)
    curves, problems = {}, {}
    for m, name in enumerate(POLICIES):
        rows = []
        for i, budget in enumerate(BUDGETS):
            traffic = stats["curves"][str(budget)][name]["bytes"]
            vals = runs[:, :, i, m]
            rel = risk[:, 0]-vals.mean(axis=1)
            spent = traffic-stats["curves"]["1"]["global"]["bytes"]
            prev_spent = traffic-rows[-1]["bytes"] if rows else 0.
            improvement = float(rows[-1]["brier"]-vals.mean()) if rows else 0.
            rows.append(dict(budget=budget, brier=float(vals.mean()), bytes=traffic, gain=float(rel.mean()),
                             wins=int((rel > 1e-14).sum()), worst=float(rel.min()),
                             gain_per_byte=float(rel.mean()/spent) if spent > 0. else None,
                             more_bytes=prev_spent, additional_gain=improvement,
                             additional_per_byte=improvement/prev_spent if prev_spent > 0. else None))
        curves[name] = rows
    for i, method in enumerate(TESTED):
        problems[method] = {}
        ref = runs[:, :, BUDGETS.index(MAIN), POLICIES.index(method)]
        for j, fault in enumerate(FAULTS):
            values = failure[:, :, i, j]
            if fault == "version":
                check(np.array_equal(values, ref), "retain old model")
            if fault == "root":
                check(np.all(values == risk[:, LOCAL, None]), "cold fallback")
            problems[method][fault] = dict(brier=float(values.mean()),
                                           deterioration=float((values-ref).mean()))
    return dict(comparisons=summary, curves=curves, faults=problems, local=local, root=global_head,
                full_growth=old["growth"]["main"], full_free=old["free"]["main"], previous_error=drift)


def run(repo, work):
    folder = Path(work)
    frozen = json.loads((HERE/"training.json").read_text())
    check(program() == frozen["program"], "program")
    with np.load(folder/"frozen.npz", allow_pickle=False) as f:
        archive = {k: f[k] for k in f.files}
    check(stamp(archive) == frozen["archive"], "training")
    start = perf_counter()
    panels, _, meta = receivers(repo, archive, True)
    for split in SPLITS:
        meta[split].pop("mixed")
    lock = json.loads((GROWTH/"training.json").read_text())
    check(meta == lock["prepared"]["panels"], "evaluation roster")
    ready = perf_counter()
    reports = {split: evaluate(panels[split], split, archive, frozen) for split in SPLITS}
    done = perf_counter()
    timing = json.loads((folder/"fit_time.json").read_text())
    timing.update(eval_load_s=ready-start, evaluation_s=done-ready)
    (folder/"timing.json").write_text(json.dumps(timing, sort_keys=True, indent=1)+"\n")
    return dict(archive=frozen["archive"], panels=reports, draws=DRAWS, q=Q)


if __name__ == "__main__":
    print(json.dumps(run(*sys.argv[1:]), sort_keys=True, indent=1, allow_nan=False))
