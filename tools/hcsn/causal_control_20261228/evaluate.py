"""Freeze and run the seven-arm CTRL comparison. No weight fitting occurs."""
import argparse
from dataclasses import replace
from hashlib import sha256
import json
from pathlib import Path
import platform
import time

import numpy as np

from ..foundation_20261227 import budget_controller, cell_task, plant_task
from ..foundation_20261227.compact import CompactProgrammableStem
from .controller import Controller, DEPTH, PARENT, compile_weights, encode, load

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
OLD = ROOT / "research/hcsn_foundation_20261227"
PROTOCOL = OLD / "budget_controller_protocol.json"
ARMS = ("zero", "observed_pd", "parent_compact", "constant", "persistence", "raw", "causal")
SEEDS = {"fresh": [62028101, 64], "shift": [62028201, 32]}
HEAD = "6f9c1d5adba582098378573a56cee66a112c15ec"


def sources():
    paths = [HERE / name for name in ("controller.py", "evaluate.py")]
    names = ["__init__", "budget_controller", "compact", "artifacts", "cell_task",
             "plant_task", "hcsn_adapter", "model", "program"]
    paths.extend(HERE.parent / "foundation_20261227" / (n + ".py") for n in names)
    paths.extend(HERE.parent / n for n in (
        "fixed_upper_moving_implicit_edit_20261222/implicit.py",
        "fixed_upper_moving_phase_20261222/moving.py",
        "fixed_upper_geometry_20261222/geometry.py",
        "fixed_upper_cost_20261222/fixed_upper.py"))
    paths.extend([PROTOCOL, OLD / "compact_checkpoint/manifest.json",
                  OLD / "budget_controller_checkpoint/manifest.json"])
    return {str(f.relative_to(ROOT)): sha256(f.read_bytes()).hexdigest() for f in paths}


def inputs(group):
    p = json.loads(PROTOCOL.read_bytes())
    start, count = SEEDS[group]
    p["seeds"] = list(range(start, start + count))
    for i in range(count):
        sc = plant_task.make_scenario(p, i)
        if group == "shift":
            # Off-schedule stress. Unknown to the controller, time warp the target.
            a = 24 if (i // 4) % 2 else 40
            idx = np.r_[np.linspace(0, 31, a), np.linspace(32, 63, 64-a)]
            targets = np.interp(idx, np.arange(64), sc.targets)
            targets.setflags(write=False)
            sc = replace(sc, targets=targets)
        yield p, sc


def design(weight_bytes):
    return dict(
        upstream=HEAD, sha256=sources(), weights_sha256=sha256(weight_bytes).hexdigest(),
        parent=PARENT, seeds=SEEDS, arms=ARMS, planner_depth=DEPTH,
        aggregate_inputs={k: sha256(encode([s.identity() for _, s in inputs(k)])).hexdigest()
                          for k in SEEDS},
        primary="fresh: lower mean AND strict majority wins per family vs zero and constant",
        secondary="shift: move the half-way boundary to 24 or 40 ticks. Descriptive only.",
        prior="Four public schedules. No scenario ID, time warp, force or latent state passed.",
        diagnostic="raw bypasses compact fields. persistence disables template forecasting.",
        development="Original public 16-seed cohort was observed. New seeds disjoint.",
        equivalence="absolute difference <= 1e-12 counts as a tie")


def freeze(path):
    path.mkdir(parents=True, exist_ok=False)
    weights = encode(compile_weights())
    (path / "weights.json").write_bytes(weights)
    (path / "freeze.json").write_bytes(encode(design(weights)))


def summarize(d, names):
    candidate = d[:, -1]
    comparison = {}
    for idx, name in enumerate(names[:-1]):
        diff = candidate - d[:, idx]
        comparison[name] = dict(
            wins=int(sum(diff < -1e-12)), losses=int(sum(diff > 1e-12)),
            ties=int(sum(abs(diff) <= 1e-12)), mean_delta=float(diff.mean()),
            median_delta=float(np.median(diff)), max_abs_delta=float(max(abs(diff))))
    return dict(n=len(d), mean=dict(zip(names, d.mean(axis=0))), versus=comparison,
                primary_pass=all(comparison[k]["wins"] > len(d) / 2 and
                                 comparison[k]["mean_delta"] < 0 for k in ("zero", "constant")))


def evaluate(lock, output):
    started = time.perf_counter()
    freeze_bytes = (lock / "freeze.json").read_bytes()
    weight_bytes = (lock / "weights.json").read_bytes()
    if encode(design(weight_bytes)) != freeze_bytes or encode(compile_weights()) != weight_bytes:
        raise ValueError("changed protocol, inputs, source or weights")
    w = load(lock / "weights.json", json.loads(freeze_bytes)["weights_sha256"])
    output.mkdir(parents=True, exist_ok=False)
    base = CompactProgrammableStem(OLD / "compact_checkpoint")
    counters = {k: 0. for k in ARMS}
    records = {}
    worst = 0.
    try:
        for cohort in SEEDS:
            scores, digests, traces = [], {}, []
            families = []
            for p, sc in inputs(cohort):
                row, group = [], []
                families.append(sc.family)
                for arm in ARMS:
                    start = time.process_time()
                    if arm == "constant":
                        ctrl = budget_controller.BudgetAwareController(
                            base, OLD / "budget_controller_checkpoint")
                    elif arm == "parent_compact":
                        ctrl = cell_task.StemController(base, False)
                    elif arm in ("zero", "observed_pd"):
                        ctrl = cell_task.KnownController(arm, p)
                    else:
                        ctrl = Controller(base, w, arm)
                    try:
                        metrics, arrays = plant_task.run_scenario(sc, ctrl, p)
                    finally:
                        if arm == "constant":
                            ctrl.close()
                    counters[arm] += time.process_time() - start
                    audit = plant_task.audit_trace(sc, arrays, p)
                    worst = max(worst, audit["maximum_absolute_error"])
                    row.append(metrics["total_task_cost"])
                    group.append(arrays["trace"])
                scores.append(row)
                traces.append(group)
                digests[str(sc.seed)] = sha256(np.asarray(group, dtype="<f8").tobytes()).hexdigest()
            np.save(output / (cohort + ".npy"), np.asarray(traces, dtype="<f8"), allow_pickle=False)
            d = np.asarray(scores)
            breakdown = {f: summarize(d[np.array(families) == f], ARMS) for f in sorted(set(families))}
            records[cohort] = dict(
                population=summarize(d, ARMS), by_family=breakdown,
                per_seed_cost=scores, trace_sha256_per_seed=digests,
                all_family_gate=all(k["primary_pass"] for k in breakdown.values()))
    finally:
        base.reader.close()
    if sources() != json.loads(freeze_bytes)["sha256"]:
        raise ValueError("changed source during evaluation")
    total = sum(item[1] for item in SEEDS.values()) * len(ARMS)
    result = dict(arms=ARMS, cohorts=records, evaluated_trajectories=total,
                  total_audited_ticks=64 * total, trace_order=["seed", "arm", "tick", "column"],
                  trace_columns=plant_task.TRACE_COLUMNS, worst_audit_error=worst,
                  freeze_sha256=sha256(freeze_bytes).hexdigest(), CPU_seconds_by_arm=counters,
                  cpu_scope="Controller creation + simulation including Python, excluding independent audit.",
                  weights_fitted=0, weights_stored=sum(t.size for t in w.values()),
                  weights_nonzero=sum(int(np.count_nonzero(t)) for t in w.values()),
                  planner_depth=DEPTH, public_known_schedules=True, third_party_evaluation=False,
                  device="CPU", numpy=np.__version__, python=platform.python_version(),
                  wall_seconds_excluding_imports_and_final_json=time.perf_counter()-started)
    (output / "result.json").write_bytes(encode(result))
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("lock", type=Path)
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    if args.output is None:
        freeze(args.lock)
    else:
        record = evaluate(args.lock, args.output)
        for name, info in record["cohorts"].items():
            print(name, info["all_family_gate"], info["population"])
