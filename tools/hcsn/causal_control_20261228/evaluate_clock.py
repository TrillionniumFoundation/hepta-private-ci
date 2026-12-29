"""Clock study. Freeze first, score on different seeds, retain failures."""
import argparse
from dataclasses import replace
from hashlib import sha256
import json
from pathlib import Path
import time

import numpy as np

from . import evaluate as first
from .clock import ClockController, assign_clock
from .controller import Controller, encode, load


ARMS = ("zero", "constant", "single_clock", "clock_raw", "clock")
GROUPS = {"fresh": [62028301, 64, [32]], "jitter": [62028401, 64, [21, 27, 37, 43]],
          "outside": [62028501, 32, [16, 48]]}
FIRST = first.ROOT / "research/hcsn_causal_control_20261228/lock"
PIN = "2f23bd5c46082b8ce0b9729564facf521ec25fb1a3b852875aa7f9766717ff01"


def cases(group):
    p = json.loads(first.PROTOCOL.read_bytes())
    start, count, boundaries = GROUPS[group]
    p["seeds"] = list(range(start, start+count))
    for i in range(count):
        sc = first.plant_task.make_scenario(p, i)
        a = boundaries[(i // 4 + i // 16) % len(boundaries)]
        grid = np.r_[np.linspace(0, 31, a), np.linspace(32, 63, 64-a)]
        targets = np.interp(grid, np.arange(64), sc.targets)
        targets.setflags(write=False)
        yield p, replace(sc, targets=targets)


def protocol():
    old = (FIRST / "freeze.json").read_bytes()
    if sha256(old).hexdigest() != PIN or first.sources() != json.loads(old)["sha256"]:
        raise ValueError("v1 reference changed")
    files = [Path(__file__), first.HERE / "clock.py"]
    return dict(v1_sha256=PIN, sources={p.name: sha256(p.read_bytes()).hexdigest() for p in files},
                groups=GROUPS, arms=ARMS, clock_f32=assign_clock(),
                inputs={g: sha256(encode([s.identity() for _, s in cases(g)])).hexdigest()
                        for g in GROUPS},
                primary="Fresh and jitter separately require lower mean and majority wins "
                        "for every family against zero AND old constant-horizon. Outside exploratory.",
                development="Five hand-specified weight settings evaluated on original 16 seed "
                            "cohort and their shifted variants. Prior rebalanced using that evidence.")


def score(lock, destination):
    saved = lock.read_bytes()
    if saved != encode(protocol()):
        raise ValueError("clock freeze mismatch")
    destination.mkdir(parents=True, exist_ok=False)
    priors = json.loads(saved)["clock_f32"]
    w = load(FIRST / "weights.json", json.loads((FIRST / "freeze.json").read_bytes())["weights_sha256"])
    base = first.CompactProgrammableStem(first.OLD / "compact_checkpoint")
    summary = {}
    worst = 0.
    times = dict.fromkeys(ARMS, 0.)
    try:
        for group in GROUPS:
            rows, families, traces = [], [], []
            for p, sc in cases(group):
                row, full = [], []
                families.append(sc.family)
                for arm in ARMS:
                    start = time.process_time()
                    if arm == "zero":
                        ctrl = first.cell_task.KnownController(arm, p)
                    elif arm == "constant":
                        ctrl = first.budget_controller.BudgetAwareController(
                            base, first.OLD / "budget_controller_checkpoint")
                    elif arm == "single_clock":
                        ctrl = Controller(base, w)
                    else:
                        ctrl = ClockController(base, w, priors, "raw" if arm == "clock_raw" else "causal")
                    try:
                        m, arr = first.plant_task.run_scenario(sc, ctrl, p)
                    finally:
                        if arm == "constant":
                            ctrl.close()
                    times[arm] += time.process_time()-start
                    audit = first.plant_task.audit_trace(sc, arr, p)
                    worst = max(worst, audit["maximum_absolute_error"])
                    row.append(m["total_task_cost"])
                    full.append(arr["trace"])
                rows.append(row)
                traces.append(full)
            data = np.asarray(traces, dtype="<f8")
            np.save(destination / (group+".npy"), data, allow_pickle=False)
            d = np.asarray(rows)
            by_family = {f: first.summarize(d[np.array(families) == f], ARMS)
                         for f in sorted(set(families))}
            summary[group] = dict(population=first.summarize(d, ARMS), by_family=by_family,
                                  per_seed_cost=rows, trace_sha256=sha256(data.tobytes()).hexdigest(),
                                  all_family_gate=all(k["primary_pass"] for k in by_family.values()))
    finally:
        base.reader.close()
    if saved != encode(protocol()):
        raise ValueError("clock freeze changed during scoring")
    n = sum(group[1] for group in GROUPS.values())*len(ARMS)
    result = dict(cohorts=summary, arms=ARMS, CPU_seconds_by_arm=times, device="CPU",
                  trajectories=n, ticks=n*64, max_audit_error=worst,
                  primary_pass=all(summary[g]["all_family_gate"] for g in ("fresh", "jitter")),
                  numpy=np.__version__, freeze_sha256=sha256(saved).hexdigest())
    (destination / "clock_result.json").write_bytes(encode(result))
    print(result["primary_pass"], worst)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("lock", type=Path)
    cli.add_argument("--output", type=Path)
    args = cli.parse_args()
    if args.output:
        score(args.lock, args.output)
    else:
        with args.lock.open("xb") as output:
            output.write(encode(protocol()))
