"""Exact-residual replay on pinned R15 input; refused actions remain -1.

The inherited stream, recurrence and baseline programs are loaded from pinned
R15 source. This is public historical replay, not new task-utility evidence.
"""
import argparse
import ast
from collections import Counter
import hashlib
import json
import os
from pathlib import Path
import platform
import random
import time

for key in ("BLIS_NUM_THREADS", "OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS", "MKL_NUM_THREADS"):
    os.environ[key] = "1"
import numpy as np
import scipy
from scipy.linalg import cho_factor, cho_solve

from residual_guard import IntegerRidgeState

HERE = Path(__file__).resolve().parent
DATA_SHA = "118f91e31b0894d399bb940bc143cd0b8e9732f077c7219d9fbc525bfebf5bb9"
BASELINE_SHA = "2495548fe70a6cc28c7754b9ee94f9d252e18ad247867f861862f636d374d36b"
UPSTREAM = "791783001fdc277486e13fbbafed48560306b1fc"
WIDTHS = (1, 8, 64, 256)
CLOCK = time.process_time_ns


def digest(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def load_inputs(data_path, baseline_path):
    if digest(data_path) != DATA_SHA or digest(baseline_path) != BASELINE_SHA:
        raise ValueError("pinned R15 input/source digest mismatch")
    with np.load(data_path, allow_pickle=False) as data:
        features = data["X"]
        labels, owners = data["Z"][:, :2].T
    if (features.shape != (15607, 61) or features.dtype.kind not in "iu"
            or not np.all((features == 0) | (features == 1))
            or labels.min() != 0 or labels.max() != 26 or len(np.unique(owners)) != 87):
        raise ValueError("unexpected R15 input profile")
    xi = np.column_stack((features, np.ones(len(features), dtype=np.int64))).astype(np.int64)
    x = xi.astype(np.float64)
    y = np.eye(27)[labels]
    environment = dict(np=np, cho_factor=cho_factor, cho_solve=cho_solve,
                       N=len(x), owners=owners, X=x, Y=y, I=np.eye(62),
                       RIDGE=16., EPS=1e-8, clock=CLOCK)
    tree = ast.parse(Path(baseline_path).read_text(), filename=str(baseline_path))
    names = {"stream", "solve", "add_stats", "recur", "output", "run"}
    functions = [node for node in tree.body if isinstance(node, ast.FunctionDef) and node.name in names]
    if {node.name for node in functions} != names:
        raise ValueError("missing pinned baseline functions")
    exec(compile(ast.Module(body=functions, type_ignores=[]), str(baseline_path), "exec"), environment)
    return xi, labels.astype(np.int64), environment


def _record_issue(state, w, rows, profile, solve, costs, counts):
    begin = CLOCK()
    witness = state.witness(w, profile)
    middle = CLOCK()
    decisions = witness.decide(rows)
    finish = CLOCK()
    costs["candidate_witness_ns"] += middle - begin
    costs["candidate_decision_ns"] += finish - middle
    actions = np.array([-1 if d.action is None else d.action for d in decisions], dtype=np.int16)
    proposed = np.array([d.proposed for d in decisions], dtype=np.int16)
    statuses = np.zeros(len(rows), dtype=np.uint8)
    for i, decision in enumerate(decisions):
        if decision.action is not None:
            key = "zero_rhs" if decision.reason == "zero_rhs_exact_solution" else "candidate_certified"
            counts[key] += 1
            statuses[i] = 2 if key == "zero_rhs" else 1
    unsure = np.flatnonzero(actions < 0)
    if len(unsure):
        counts["fallback_calls"] += 1
        counts["fallback_rows"] += len(unsure)
        begin = CLOCK()
        gram, rhs = state.moments()
        fallback = solve(gram.astype(np.float64), rhs.astype(np.float64))
        after_solve = CLOCK()
        fallback_witness = state.witness(fallback, profile)
        after_witness = CLOCK()
        fallback_decisions = fallback_witness.decide(rows[unsure])
        finish = CLOCK()
        costs["fallback_solve_ns"] += after_solve - begin
        costs["fallback_witness_ns"] += after_witness - after_solve
        costs["fallback_decision_ns"] += finish - after_witness
        for local, decision in enumerate(fallback_decisions):
            i = int(unsure[local])
            if decision.action is not None:
                actions[i] = decision.action
                statuses[i] = 3
                counts["fallback_certified"] += 1
            else:
                counts["unresolved"] += 1
    counts["decisions"] += len(rows)
    return actions, proposed, statuses


def guard_run(events, profile, xi, labels, baseline, progress=False):
    n = len(xi)
    predictions = np.full((2, n), -1, dtype=np.int16)
    proposals = np.full((2, n), -1, dtype=np.int16)
    statuses = np.zeros((2, n), dtype=np.uint8)
    costs = Counter()
    counts = [Counter(), Counter()]
    snapshots = []
    started, wall_started = CLOCK(), time.perf_counter_ns()
    state = IntegerRidgeState(62, 27, 16)
    inverse, weights = np.eye(62) / 16., np.zeros((62, 27))
    add_stop = None
    for position, (sign, ids, boundary) in enumerate(events):
        phase = int(sign < 0)
        rows = xi[ids]
        if sign > 0:
            actions, proposed, status = _record_issue(state, weights, rows, profile, baseline["solve"], costs, counts[phase])
            predictions[phase, ids], proposals[phase, ids], statuses[phase, ids] = actions, proposed, status
        before = CLOCK()
        if sign > 0:
            state.add(ids, rows, labels[ids])
        else:
            state.remove(ids)
        after_stats = CLOCK()
        baseline["recur"](inverse, weights, baseline["X"][ids], baseline["Y"][ids], sign)
        after_update = CLOCK()
        costs["integer_state_update_ns"] += after_stats - before
        costs["recurrence_update_ns"] += after_update - after_stats
        if sign < 0:
            actions, proposed, status = _record_issue(state, weights, rows, profile, baseline["solve"], costs, counts[phase])
            predictions[phase, ids], proposals[phase, ids], statuses[phase, ids] = actions, proposed, status
        if boundary:
            snapshots.append((position, state.live_count, *state.moments()))
            if sign > 0:
                add_stop = CLOCK()
        if progress and (position + 1) % 4000 == 0:
            print(json.dumps(dict(progress=profile, events=position + 1, total=len(events),
                                  cpu_seconds=(CLOCK() - started) / 1e9)), flush=True)
    stopped, wall_stopped = CLOCK(), time.perf_counter_ns()
    if state.live_count != 0 or state.moments()[1].any():
        raise AssertionError("withdrawal did not leave exact zero-RHS system")
    if add_stop is None:
        raise AssertionError("missing training boundary")
    # Independent reconstruction is outside measured programs. Capturing each
    # snapshot was included in the cost and does not influence any decision.
    alive = np.zeros(n, dtype=bool)
    positions = {position: (count, gram, rhs) for position, count, gram, rhs in snapshots}
    for position, (sign, ids, _) in enumerate(events):
        alive[ids] = sign > 0
        if position in positions:
            count, gram, rhs = positions[position]
            live = xi[alive]
            if count != int(alive.sum()):
                raise AssertionError("live row count disagreement")
            np.testing.assert_array_equal(gram, 16 * np.eye(62, dtype=np.int64) + live.T @ live)
            np.testing.assert_array_equal(rhs, live.T @ np.eye(27, dtype=np.int64)[labels[alive]])
    total_cpu = stopped - started
    report = dict(profile=profile, cpu_ns=total_cpu, wall_ns=wall_stopped - wall_started,
                  phase_cpu_ns=[add_stop - started, stopped - add_stop],
                  cost_ns=dict(costs), measured_other_cpu_ns=total_cpu - sum(costs.values()),
                  counts=[dict(c) for c in counts], rebuild_checks=len(snapshots),
                  prediction_sha256=hashlib.sha256(predictions.tobytes()).hexdigest(),
                  proposal_sha256=hashlib.sha256(proposals.tobytes()).hexdigest(),
                  status_sha256=hashlib.sha256(statuses.tobytes()).hexdigest(),
                  final_candidate_max_abs=float(np.abs(weights).max()))
    return report, predictions, proposals, statuses


def collect(args):
    xi, labels, baseline = load_inputs(args.data, args.baseline)
    metadata = dict(upstream_commit=UPSTREAM, dataset_sha256=DATA_SHA, baseline_sha256=BASELINE_SHA,
                    protocol_sha256=digest(HERE / "PROTOCOL.md"), source_sha256=digest(HERE / "residual_guard.py"),
                    runner_sha256=digest(__file__), rows=len(xi), features=62, outputs=27,
                    accounts=87, ridge=16, withdrawal_seed=8315, timing_repeats=1,
                    python=platform.python_version(), numpy=np.__version__, scipy=scipy.__version__,
                    machine=platform.machine(), platform=platform.platform(),
                    arithmetic="exact integer Gram, exact dyadic/Q24 candidate score, residual certificate",
                    scope="exposed public historical replay; no independent task-utility or generalization claim")
    result = dict(metadata=metadata, widths={})
    args.output.mkdir(parents=True, exist_ok=True)
    rng = random.Random(16013)
    for width in args.widths:
        events = list(baseline["stream"](width))
        report = dict(events=len(events), baselines={}, profiles={})
        baseline_predictions = {}
        for name in ("raw", "guard", "resolve"):
            wall = time.perf_counter_ns()
            prediction, phase_cpu = baseline["run"](events, name)
            elapsed = time.perf_counter_ns() - wall
            baseline_predictions[name] = prediction
            report["baselines"][name] = dict(cpu_ns=sum(phase_cpu), phase_cpu_ns=phase_cpu,
                                             wall_ns=elapsed, prediction_sha256=hashlib.sha256(prediction.tobytes()).hexdigest())
        report["baselines"]["guard"]["float_argmax_disagreements_with_resolve"] = int(
            (baseline_predictions["guard"] != baseline_predictions["resolve"]).sum())
        report["baselines"]["raw"]["float_argmax_disagreements_with_resolve"] = int(
            (baseline_predictions["raw"] != baseline_predictions["resolve"]).sum())
        profiles = list(args.profiles)
        rng.shuffle(profiles)
        report["profile_execution_order"] = profiles
        for profile in profiles:
            print(json.dumps(dict(start_width=width, profile=profile, events=len(events))), flush=True)
            measured, prediction, proposals, statuses = guard_run(events, profile, xi, labels, baseline, args.progress)
            certified = prediction >= 0
            reference = baseline_predictions["resolve"]
            measured["diagnostic_certified_vs_float_resolve_disagreements"] = int(((prediction != reference) & certified).sum())
            measured["diagnostic_proposed_vs_float_resolve_disagreements"] = int((proposals != reference).sum())
            measured["accepted_rows"] = int(certified.sum())
            measured["abstained_rows"] = int((~certified).sum())
            measured["abstention_ids"] = [np.flatnonzero(~certified[phase]).tolist() for phase in (0, 1)]
            measured["certified_fraction"] = float(certified.mean())
            measured["cpu_ratio_to_resolve"] = measured["cpu_ns"] / report["baselines"]["resolve"]["cpu_ns"]
            np.savez_compressed(args.output / f"predictions-{width}-{profile}.npz",
                                predictions=prediction, proposals=proposals, statuses=statuses,
                                float_resolve=reference, float_raw=baseline_predictions["raw"])
            report["profiles"][profile] = measured
            print(json.dumps(dict(done_width=width, profile=profile, accepted=measured["accepted_rows"],
                                  abstained=measured["abstained_rows"], cpu_seconds=measured["cpu_ns"] / 1e9,
                                  certified_float_differences=measured["diagnostic_certified_vs_float_resolve_disagreements"])), flush=True)
            result["widths"][str(width)] = report
            (args.output / "results.json").write_text(json.dumps(result, indent=2, sort_keys=True) + "\n")
    return result


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--data", type=Path, default=HERE / "inputs" / "cases.npz")
    parser.add_argument("--baseline", type=Path, default=HERE / "inherited" / "r15_replay.py")
    parser.add_argument("--output", type=Path, default=HERE / "results")
    parser.add_argument("--widths", type=int, nargs="+", choices=WIDTHS, default=list(WIDTHS))
    parser.add_argument("--profiles", nargs="+", choices=("binary64_exact", "q24_exact"), default=["binary64_exact", "q24_exact"])
    parser.add_argument("--progress", action="store_true")
    collect(parser.parse_args())


if __name__ == "__main__":
    main()
