"""Independent exact-integer semantics and predeclared synthetic snapshot checks."""
import hashlib
import itertools
import json
from pathlib import Path
import random

import numpy as np
import fast_guard as frozen
import norm_gate as gate


def tupled(decisions):
    return [(d.action, d.proposed, d.reason) for d in decisions]


def independent(q, residual, ridge, zero_rhs, rows):
    q, r = [[int(v) for v in row] for row in q], [[int(v) for v in row] for row in residual]
    d, c = len(q), len(q[0])
    u = [sum(r[i][j]**2 for i in range(d)) for j in range(c)]
    answer, pair_checks, coarse_rows = [], 0, 0
    for row in rows:
        row = [int(v) for v in row]
        scores = [sum(row[i]*q[i][j] for i in range(d)) for j in range(c)]
        best = max(range(c), key=lambda j: scores[j])
        if zero_rhs:
            answer.append((0, best, "zero_rhs_exact_solution"))
            continue
        exact_ok, coarse_ok, h = True, True, sum(v*v for v in row)
        for other in range(c):
            if other == best:
                continue
            gap = scores[best]-scores[other]
            delta = sum((r[i][best]-r[i][other])**2 for i in range(d))
            coarse = 2*(u[best]+u[other])
            if delta > coarse:
                raise AssertionError("squared triangle inequality")
            positive = gap > 0 and (gap*ridge)**2 > h*delta
            tie = gap == 0 and h*delta == 0 and best < other
            p = gap > 0 and (gap*ridge)**2 > h*coarse
            if p and not positive:
                raise AssertionError("coarse pair does not imply exact pair")
            exact_ok = exact_ok and (positive or tie)
            coarse_ok = coarse_ok and p
            pair_checks += 1
        if coarse_ok and not exact_ok:
            raise AssertionError("coarse row does not imply original")
        coarse_rows += int(coarse_ok)
        answer.append((best if exact_ok else None, best,
                       "residual_certified" if exact_ok else "unresolved"))
    return answer, u, pair_checks, coarse_rows


def validate(output):
    if not __debug__:
        raise RuntimeError("qualification must not run under Python -O")
    rng = random.Random(17021)
    digest = hashlib.sha256()
    snapshots = queries = pairs = coarse_rows = mismatches = 0
    accepted = refused = zero_rhs = 0
    names = []

    def check(name, q, residual, ridge, rows, is_zero=False, dtype=np.int64):
        nonlocal snapshots, queries, pairs, coarse_rows, accepted, refused, zero_rhs, mismatches
        q = np.asarray(q, dtype=np.int64)
        residual = np.asarray(residual, dtype=dtype)
        rows = np.asarray(rows, dtype=np.int64).reshape((-1, q.shape[0]))
        base = frozen.ResidualWitness(q, frozen.Q24, residual, ridge, snapshots, is_zero, "q24_exact", False)
        wrapped = gate.CachedNormWitness(base)
        observed = wrapped.decide(rows)
        old = base.decide(rows)
        expected, norms, checked, coarse = independent(q, residual, ridge, is_zero, rows)
        a, b = tupled(observed), tupled(old)
        if a != b or a != expected:
            mismatches += 1
            raise AssertionError((name, "whole Decision differs", a, b, expected))
        if not is_zero:
            if wrapped._u.tolist() != norms or wrapped._u.flags.writeable:
                raise AssertionError((name, "norm cache is not exact/readonly"))
        elif wrapped._u is not None:
            raise AssertionError("zero_rhs should not allocate residual norms")
        record = dict(name=name, q=q.tolist(), residual=residual.tolist(), ridge=ridge,
                      rows=rows.tolist(), zero_rhs=is_zero)
        digest.update(json.dumps(record, sort_keys=True, separators=(",", ":")).encode()+b"\n")
        snapshots += 1; queries += len(rows); pairs += checked; coarse_rows += coarse
        accepted += sum(x.action is not None for x in observed)
        refused += sum(x.action is None for x in observed)
        zero_rhs += sum(x.reason == "zero_rhs_exact_solution" for x in observed)

    for m in (1, 2, 3):
        name = "strict_boundary_gap_"+str(m); names.append(name)
        check(name, [[m, 0]], [[1, -1]], 1, [[1], [0]])
    names.append("common_residual_positive_and_tied")
    check(names[-1], [[1, 0], [0, 0]], [[2**54, 2**54], [-2**54, -2**54]], 1,
          [[1, 0], [0, 1], [0, 0], [1, 1]])
    names.append("zero_rhs_nonzero_proposal")
    check(names[-1], [[0, 1], [0, 1]], [[0, 0], [0, 0]], 16, [[1, 1], [0, 0]], True)
    names.append("maximum_q_ridge_and_width")
    check(names[-1], [[8*frozen.Q24, -8*frozen.Q24]]*128, [[0, 0]]*128, 1000000,
          [[1]*128, [0]*128, [1]+[0]*127])
    names.append("maximum_outputs_large_norm_object")
    check(names[-1], [[(j%3-1)*frozen.Q24 for j in range(64)]]*128,
          [[(1 if (i+j)%2 else -1)*2**54 for j in range(64)] for i in range(128)],
          16, [[1]*128, [0]*128], dtype=object)
    names.append("conservative_norm_bound_exact_cast")
    check(names[-1], [[1, 0], [0, 0]], [[3037000499, 0], [0, 0]], 1000000,
          [[1, 0], [1, 1]])
    names.append("empty_batch")
    check(names[-1], [[1, 0]], [[0, 0]], 16, [])
    for trial in range(512):
        d, c = rng.choice((1, 2, 4, 8)), rng.choice((2, 3, 5))
        ridge = rng.choice((1, 3, 16, 1000000))
        scale = rng.choice((0, 1, 2**15, 2**31, 2**54))
        qscale = rng.choice((0, 1, frozen.Q24//8, frozen.Q24, 8*frozen.Q24))
        q = [[rng.choice((-1, 0, 1))*qscale for _ in range(c)] for _ in range(d)]
        residual = [[rng.choice((-1, 0, 1))*scale for _ in range(c)] for _ in range(d)]
        rows = list(itertools.product((0, 1), repeat=d))
        check("seed17021_"+str(trial), q, residual, ridge, rows, trial%17 == 0)

    base = frozen.ResidualWitness(np.asarray([[1, 0], [0, 0]], dtype=np.int64),
                                  frozen.Q24, np.zeros((2, 2), dtype=np.int64),
                                  16, 0, False, "q24_exact", False)
    wrapped = gate.CachedNormWitness(base)
    invalid = [np.asarray([[0., 1.]]), np.asarray([[0, 2]]), np.asarray([[-1, 0]]),
               np.asarray([[0, 1, 0]]), np.asarray([0, 1]), np.asarray([[0, 1]], dtype=object)]
    rejection_checks = 0
    for rows in invalid:
        errors = []
        for witness in (base, wrapped):
            try:
                witness.decide(rows)
            except Exception as exc:
                errors.append((type(exc).__name__, str(exc)))
            else:
                raise AssertionError("invalid query unexpectedly accepted")
        if errors[0] != errors[1]:
            raise AssertionError("invalid-query rejection changed")
        rejection_checks += 1

    state = gate.IntegerRidgeState(3, 2, 16)
    initial = np.asarray([[1, 0, 1], [0, 1, 1]], dtype=np.int64)
    state.add([0, 1], initial, np.asarray([0, 1]))
    weights = np.asarray([[0.125, 0.0], [0.0, 0.125], [0.25, 0.125]], dtype=np.float64)
    old_witness = state.witness(weights, "q24_exact")
    rows = np.asarray(list(itertools.product((0, 1), repeat=3)), dtype=np.int64)
    before, cache = tupled(old_witness.decide(rows)), old_witness._u.copy()
    old_version = old_witness.version
    state.add([2], np.asarray([[1, 1, 1]]), np.asarray([1]))
    state.remove([0, 1, 2])
    if old_witness.version != old_version or state.version == old_version:
        raise AssertionError("witness version changed")
    if tupled(old_witness.decide(rows)) != before or not np.array_equal(old_witness._u, cache):
        raise AssertionError("retained witness/cache changed after updates")
    new_witness = state.witness(weights, "q24_exact")
    if not new_witness.zero_rhs or any(d.action != 0 for d in new_witness.decide(rows)):
        raise AssertionError("zero RHS policy changed after withdrawal")
    for name in ("norm_build_i64_columns", "norm_build_python_columns", "norm_build_exact_i64_casts",
                 "coarse_i64_rows", "coarse_python_rows", "coarse_accepted_rows",
                 "frozen_fallback_rows", "zero_rhs_delegations", "empty_delegations"):
        if gate.COUNTERS[name] <= 0:
            raise AssertionError("required branch unexercised: "+name)
    result = dict(schema="r18-cached-norm-synthetic-qualification-v1", seed=17021,
                  random_snapshots=512, targeted_snapshot_names=names, snapshots=snapshots,
                  queries=queries, pair_implication_checks=pairs, coarse_accepted_rows=coarse_rows,
                  accepted=accepted, refused=refused, zero_rhs_decisions=zero_rhs,
                  whole_decision_mismatches=mismatches, input_stream_sha256=digest.hexdigest(),
                  invalid_query_rejection_checks=rejection_checks,
                  witness_version_and_immutable_cache_checked=True,
                  branch_counts=dict(gate.COUNTERS), detail_cpu_ns=dict(gate.DETAIL_CPU_NS),
                  scope="Exact synthetic residual/Decision equivalence, not fitted-state truth or timing")
    Path(output).write_text(json.dumps(result, indent=2, sort_keys=True)+"\n")
    return result
