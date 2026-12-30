"""Independent Fraction oracle for the complete direct-candidate event loop."""
from fractions import Fraction
import json
from pathlib import Path
import random

import numpy as np
from scipy.linalg import cho_factor, cho_solve

from direct_guard import direct_run
from references import import_checked


def validate(output, inherited):
    if not __debug__:
        raise RuntimeError("Fraction verification requires assertions enabled")
    oracle = import_checked("r17_direct_fraction_oracle", Path(inherited) / "test_residual_guard.py")
    rng = random.Random(17019)
    accepted = refused = compared = contradictions = zero_states = 0
    poisoned_accepted = poisoned_refused = 0
    for trial in range(108):
        d, c, ridge = 4, 3, rng.choice([1, 3, 16])
        n, width = rng.randint(3, 24), rng.choice([1, 2, 8])
        rows = [[rng.randrange(2) for _ in range(d - 1)] + [1] for _ in range(n)]
        labels = [rng.randrange(c) for _ in range(n)]
        if trial % 4 == 0:
            rows[0] = [0] * d
        if trial == 1:
            rows, labels, n, width = [[0, 0, 0, 1]] * 3, [1, 0, 0], 3, 1
        order = list(range(n))
        rng.shuffle(order)
        events = []
        for start in range(0, n, width):
            events.append((1, np.arange(start, min(start + width, n)), start + width >= n))
        for start in range(0, n, width):
            events.append((-1, np.asarray(order[start:start + width]), True))
        alive = set()
        expected = np.zeros((2, n), dtype=np.int16)
        for sign, ids, _ in events:
            phase = int(sign < 0)
            if sign < 0:
                alive.difference_update(map(int, ids))
            current = sorted(alive)
            gram, rhs = oracle.exact_state([rows[i] for i in current], [labels[i] for i in current], d, c, ridge)
            exact = oracle.solve_exact(gram, rhs)
            for identity in ids:
                scores = [sum(Fraction(rows[int(identity)][i]) * exact[i][j] for i in range(d)) for j in range(c)]
                expected[phase, identity] = max(range(c), key=lambda action: scores[action])
                zero_states += int(not any(any(row) for row in rhs))
            if sign > 0:
                alive.update(map(int, ids))
        def solve(gram, rhs):
            if trial >= 100:
                return np.zeros_like(rhs, dtype=np.float64)
            return cho_solve(cho_factor(gram, check_finite=False), rhs, check_finite=False)
        baseline = dict(Y=np.eye(c)[labels], RIDGE=float(ridge), solve=solve)
        report, prediction, proposals, statuses = direct_run(events, np.asarray(rows, dtype=np.int64),
                                                             np.asarray(labels, dtype=np.int64), baseline)
        valid = prediction >= 0
        wrong = int(((prediction != expected) & valid).sum())
        contradictions += wrong
        if wrong:
            raise AssertionError((trial, "false accepted certificate", wrong))
        if report["candidate_solve_calls"] != len(events):
            raise AssertionError("missing fresh candidate")
        if sum(report["cost_ns"].values()) + report["measured_other_cpu_ns"] != report["cpu_ns"]:
            raise AssertionError("unaccounted measured work")
        if np.any(statuses == 3) or any(part["fallback_calls"] for part in report["counts"]):
            raise AssertionError("undeclared redundant fallback")
        if int((statuses == 0).sum()) != int((~valid).sum()):
            raise AssertionError("refusal/status mismatch")
        compared += prediction.size
        accepted += int(valid.sum())
        refused += int((~valid).sum())
        if trial >= 100:
            poisoned_accepted += int(valid.sum())
            poisoned_refused += int((~valid).sum())
    if poisoned_refused == 0:
        raise AssertionError("untrusted-candidate refusal probe unexercised")
    result = dict(seed=17019, ordinary_systems=100, zero_candidate_fault_systems=8,
                  compared=compared, accepted=accepted, refused=refused, false_certificates=contradictions,
                  exact_zero_rhs_queries=zero_states, fault_candidate_accepted=poisoned_accepted,
                  fault_candidate_refused=poisoned_refused, insertion_withdrawal_checked=True,
                  exact_state_rebuilds_checked=True, fresh_candidate_per_event=True,
                  no_redundant_fallback=True, scope="independent exact-rational action oracle; not task utility")
    Path(output).write_text(json.dumps(result, indent=2, sort_keys=True) + "\n")
    print(json.dumps(result, sort_keys=True), flush=True)
    return result
