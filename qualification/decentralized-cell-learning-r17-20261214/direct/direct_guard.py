"""Fresh floating candidates accepted only by the frozen exact integer guard."""
from collections import Counter
import hashlib
import time

import numpy as np

from fast_guard import IntegerRidgeState

CLOCK = time.process_time_ns


def fresh_candidate(state, solve):
    gram, rhs = state.moments()
    return solve(gram.astype(np.float64), rhs.astype(np.float64))


def issue(state, weights, rows, costs, counts):
    started = CLOCK()
    witness = state.witness(weights, "q24_exact")
    constructed = CLOCK()
    decisions = witness.decide(rows)
    finished = CLOCK()
    costs["candidate_witness_ns"] += constructed - started
    costs["candidate_decision_ns"] += finished - constructed
    actions = np.asarray([-1 if decision.action is None else decision.action for decision in decisions], dtype=np.int16)
    proposed = np.asarray([decision.proposed for decision in decisions], dtype=np.int16)
    statuses = np.zeros(len(rows), dtype=np.uint8)
    for i, decision in enumerate(decisions):
        if decision.action is None:
            counts["unresolved"] += 1
        else:
            zero = decision.reason == "zero_rhs_exact_solution"
            counts["zero_rhs" if zero else "candidate_certified"] += 1
            statuses[i] = 2 if zero else 1
    counts["decisions"] += len(rows)
    return actions, proposed, statuses


def direct_run(events, xi, labels, baseline):
    n, d = xi.shape
    c, ridge = baseline["Y"].shape[1], int(baseline["RIDGE"])
    predictions = np.full((2, n), -1, dtype=np.int16)
    proposals = np.full((2, n), -1, dtype=np.int16)
    statuses = np.zeros((2, n), dtype=np.uint8)
    costs = Counter(fallback_solve_ns=0, fallback_witness_ns=0, fallback_decision_ns=0)
    counts = [Counter(fallback_calls=0, fallback_rows=0, fallback_certified=0) for _ in range(2)]
    snapshots = []
    started, wall_started = CLOCK(), time.perf_counter_ns()
    state = IntegerRidgeState(d, c, ridge)
    weights = np.zeros((d, c), dtype=np.float64)
    add_stop = None
    solves = 0
    for position, (sign, ids, boundary) in enumerate(events):
        phase = int(sign < 0)
        rows = xi[ids]
        if sign > 0:
            values = issue(state, weights, rows, costs, counts[phase])
            predictions[phase, ids], proposals[phase, ids], statuses[phase, ids] = values
        before = CLOCK()
        if sign > 0:
            state.add(ids, rows, labels[ids])
        else:
            state.remove(ids)
        after_stats = CLOCK()
        weights = fresh_candidate(state, baseline["solve"])
        after_candidate = CLOCK()
        costs["integer_state_update_ns"] += after_stats - before
        costs["candidate_solve_ns"] += after_candidate - after_stats
        solves += 1
        if sign < 0:
            values = issue(state, weights, rows, costs, counts[phase])
            predictions[phase, ids], proposals[phase, ids], statuses[phase, ids] = values
        if boundary:
            snapshots.append((position, state.live_count, *state.moments()))
            if sign > 0:
                add_stop = CLOCK()
    stopped, wall_stopped = CLOCK(), time.perf_counter_ns()
    if state.live_count != 0 or state.moments()[1].any():
        raise AssertionError("withdrawal did not leave exact zero-RHS system")
    if add_stop is None:
        raise AssertionError("missing training boundary")
    alive = np.zeros(n, dtype=bool)
    positions = {position: (count, gram, rhs) for position, count, gram, rhs in snapshots}
    for position, (sign, ids, _) in enumerate(events):
        alive[ids] = sign > 0
        if position in positions:
            count, gram, rhs = positions[position]
            live = xi[alive]
            if count != int(alive.sum()):
                raise AssertionError("live row count disagreement")
            np.testing.assert_array_equal(gram, ridge * np.eye(d, dtype=np.int64) + live.T @ live)
            np.testing.assert_array_equal(rhs, live.T @ np.eye(c, dtype=np.int64)[labels[alive]])
    cpu_ns = stopped - started
    report = dict(profile="q24_exact", candidate_method="fresh_current_exact_moments_cholesky",
                  fallback_policy="abstain_after_fresh_candidate; no repeated identical solve",
                  cpu_ns=cpu_ns, wall_ns=wall_stopped - wall_started,
                  phase_cpu_ns=[add_stop - started, stopped - add_stop], cost_ns=dict(costs),
                  measured_other_cpu_ns=cpu_ns - sum(costs.values()), counts=[dict(row) for row in counts],
                  candidate_solve_calls=solves, rebuild_checks=len(snapshots),
                  prediction_sha256=hashlib.sha256(predictions.tobytes()).hexdigest(),
                  proposal_sha256=hashlib.sha256(proposals.tobytes()).hexdigest(),
                  status_sha256=hashlib.sha256(statuses.tobytes()).hexdigest(),
                  final_candidate_max_abs=float(np.abs(weights).max()))
    return report, predictions, proposals, statuses
