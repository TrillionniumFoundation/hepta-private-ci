#!/usr/bin/env python3
"""Exact-arithmetic qualification of fixed-prior online edits, not model quality."""

from __future__ import annotations

import argparse
import hashlib
import itertools
import json
import os
from pathlib import Path
import platform
import resource
import sys
import time
from fractions import Fraction as F


def zeros(n, m):
    return [[F(0) for _ in range(m)] for _ in range(n)]


def eye(n):
    return [[F(i == j) for j in range(n)] for i in range(n)]


def transpose(a):
    return [list(x) for x in zip(*a)]


def add(a, b):
    return [[x + y for x, y in zip(ar, br)] for ar, br in zip(a, b)]


def scale(c, a):
    return [[c * x for x in ar] for ar in a]


def matmul(a, b):
    return [[sum((x * y for x, y in zip(ar, bc)), F(0))
             for bc in transpose(b)] for ar in a]


def solve(a, b):
    """Independent full elimination; no recursive-update helper is used."""
    n, m = len(a), len(b[0])
    q = [list(ar) + list(br) for ar, br in zip(a, b)]
    for col in range(n):
        pivot = next((r for r in range(col, n) if q[r][col]), None)
        if pivot is None:
            raise ValueError("singular exact system")
        q[col], q[pivot] = q[pivot], q[col]
        denom = q[col][col]
        q[col] = [v / denom for v in q[col]]
        for row in range(n):
            if row != col:
                multiple = q[row][col]
                q[row] = [x - multiple * y for x, y in zip(q[row], q[col])]
    return [r[n:n + m] for r in q]


def gram_rhs(rows, p=4, k=2):
    gram, rhs = zeros(p, p), zeros(p, k)
    for _, _, x, y in rows:
        gram = add(gram, matmul(transpose([x]), [x]))
        rhs = add(rhs, matmul(transpose([x]), [y]))
    return gram, rhs


def batch(rows, ridge, prior):
    gram, rhs = gram_rhs(rows, len(prior), len(prior[0]))
    return solve(add(gram, scale(ridge, eye(len(prior)))),
                 add(rhs, scale(ridge, prior)))


def rank_one(inverse, weights, row, sign):
    """sign is exactly +1 for insert or -1 for removal of the original row."""
    if sign not in (1, -1):
        raise ValueError("invalid update sign")
    _, _, x, y = row
    h = matmul(inverse, transpose([x]))
    denominator = F(1) + sign * matmul([x], h)[0][0]
    if denominator <= 0:
        raise ValueError("downdated system is not positive definite")
    residual = add([y], scale(-1, matmul([x], weights)))
    next_weights = add(weights, scale(F(sign) / denominator, matmul(h, residual)))
    next_inverse = add(inverse, scale(-F(sign) / denominator, matmul(h, transpose(h))))
    return next_inverse, next_weights, denominator


def objective(rows, weights, ridge, prior):
    residual = F(0)
    for _, _, x, y in rows:
        errors = add(matmul([x], weights), scale(-1, [y]))[0]
        residual += sum((v * v for v in errors), F(0))
    delta = add(weights, scale(-1, prior))
    return residual + ridge * sum((v * v for r in delta for v in r), F(0))


def squared_distance(a, b):
    return sum(((x-y)**2 for ar, br in zip(a, b) for x, y in zip(ar, br)), F(0))


def encode(value):
    if isinstance(value, F):
        return {"numerator": value.numerator, "denominator": value.denominator,
                "float_for_display_only": float(value)}
    if isinstance(value, dict):
        return {str(k): encode(v) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [encode(v) for v in value]
    return value


def write_new(path, value):
    blob = (json.dumps(encode(value), ensure_ascii=False, indent=2, sort_keys=True) + "\n").encode()
    with path.open("xb") as stream:
        stream.write(blob)
        stream.flush()
        os.fsync(stream.fileno())
    return hashlib.sha256(blob).hexdigest()


def run_study():
    ridge = F(1, 8)
    prior = [[F(0), F(0)] for _ in range(3)] + [[F(1, 2), F(1, 2)]]
    rows = []
    for i in range(16):
        x = [F(i % 5 - 2, 4), F((3 * i) % 7 - 3, 4),
             F((i * i) % 11 - 5, 8), F(1)]
        first = F(((5 * i + 1) % 7) < 3)
        rows.append((f"row-{i:02d}", f"source-{i // 4}", x, [first, 1-first]))
    shards = [rows[i:i + 4] for i in range(0, 16, 4)]
    central = batch(rows, ridge, prior)
    central_objective = objective(rows, central, ridge, prior)
    permutations, prefix_checks, inverse_checks = [], 0, 0
    for order in itertools.permutations(range(4)):
        inverse, weights = scale(1 / ridge, eye(4)), [r[:] for r in prior]
        seen = []
        sequential = [r[:] for r in prior]
        minimum_denom = None
        for shard in order:
            sequential = batch(shards[shard], ridge, sequential)
            for row in shards[shard]:
                inverse, weights, denom = rank_one(inverse, weights, row, 1)
                minimum_denom = denom if minimum_denom is None else min(denom, minimum_denom)
                seen.append(row)
                direct = batch(seen, ridge, prior)
                gram, _ = gram_rhs(seen)
                assert weights == direct
                assert matmul(add(gram, scale(ridge, eye(4))), inverse) == eye(4)
                prefix_checks += 1
                inverse_checks += 1
        assert weights == central
        gap = objective(rows, sequential, ridge, prior) - central_objective
        assert gap >= 0
        permutations.append({"shard_order": order, "anchored_exact": True,
                             "sequential_new_parent_weights": sequential,
                             "sequential_distance_from_anchor": squared_distance(sequential, central),
                             "sequential_objective_gap": gap,
                             "minimum_insert_denominator": minimum_denom})
    gram, rhs = gram_rhs(rows)
    central_inverse = solve(add(gram, scale(ridge, eye(4))), eye(4))
    withdrawals, withdrawal_checks = [], 0
    for mask in range(16):
        inverse, weights = [r[:] for r in central_inverse], [r[:] for r in central]
        retained = rows[:]
        removed, denominators = [], []
        for shard in range(4):
            if mask & (1 << shard):
                for row in shards[shard]:
                    inverse, weights, denom = rank_one(inverse, weights, row, -1)
                    retained.remove(row)
                    removed.append(row[0])
                    denominators.append(denom)
                    assert weights == batch(retained, ridge, prior)
                    remaining_gram, _ = gram_rhs(retained)
                    assert matmul(add(remaining_gram, scale(ridge, eye(4))), inverse) == eye(4)
                    withdrawal_checks += 1
        withdrawals.append({"source_subset_mask": mask, "removed_ids": removed,
                            "remaining_rows": len(retained), "weights": weights,
                            "exact_rebuild_equal": True, "denominators": denominators})
    averaged = scale(F(1, 4), add(add(batch(shards[0], ridge, prior), batch(shards[1], ridge, prior)),
                                  add(batch(shards[2], ridge, prior), batch(shards[3], ridge, prior))))
    repeated_prior = batch(rows, 4 * ridge, prior)
    assert averaged != central and repeated_prior != central
    repeated_id = rows + [rows[0]]
    relabeled = rows + [("new-id-same-original-event", "new-source", rows[0][2], rows[0][3])]
    assert batch(repeated_id, ridge, prior) == batch(relabeled, ridge, prior)
    assert batch(relabeled, ridge, prior) != central
    transform = [[F(2), F(0), F(0), F(0)], [F(0), F(1, 2), F(0), F(0)],
                 [F(0), F(0), F(4), F(0)], [F(-1), F(1, 4), F(1, 2), F(1)]]
    transformed_rows = [(rid, source, matmul([x], transform)[0], y) for rid, source, x, y in rows]
    gt, bt = gram_rhs(transformed_rows)
    assert gt == matmul(matmul(transpose(transform), gram), transform)
    assert bt == matmul(transpose(transform), rhs)
    transformed_prior = solve(transform, prior)
    correct_metric = matmul(transpose(transform), transform)
    transformed_solution = solve(add(gt, scale(ridge, correct_metric)),
                                 add(bt, scale(ridge, matmul(transpose(transform), prior))))
    assert matmul(transform, transformed_solution) == central
    incorrect_isotropic = batch(transformed_rows, ridge, transformed_prior)
    incorrect_raw = matmul(transform, incorrect_isotropic)
    assert incorrect_raw != central
    # Scalar example isolates changing the prior from non-commuting Hessians.
    scalar_a = [("a", "a", [F(1)], [F(1)])]
    scalar_b = [("b", "b", [F(1)], [F(-1)])]
    scalar_ab = batch(scalar_b, F(1), batch(scalar_a, F(1), [[F(0)]]))
    scalar_ba = batch(scalar_a, F(1), batch(scalar_b, F(1), [[F(0)]]))
    scalar_pooled = batch(scalar_a + scalar_b, F(1), [[F(0)]])
    assert scalar_ab == [[F(-1, 4)]] and scalar_ba == [[F(1, 4)]] and scalar_pooled == [[F(0)]]
    # Exact SPD does not establish safety for a direct binary64 downdate.
    large = 2 ** 27
    exact_inverse = F(1, 1 + large * large)
    exact_denom = 1 - large * large * exact_inverse
    binary64_denom = 1.0 - float(large) * float(exact_inverse) * float(large)
    assert exact_denom > 0 and binary64_denom == 0.0
    unique_chained = {json.dumps(encode(r["sequential_new_parent_weights"]), sort_keys=True) for r in permutations}
    assert prefix_checks == 384 and inverse_checks == 384 and withdrawal_checks == 128
    return {
        "schema": "hepta.online-edit-algebra.exact-results.v1",
        "qualification_scope": "fixed rational features, fixed parent prior, SUM ridge; no native solver change",
        "rows": rows, "ridge": ridge, "prior": prior, "central_weights": central,
        "central_objective": central_objective, "permutations": permutations,
        "withdrawals": withdrawals,
        "counts": {"shard_permutations": len(permutations), "exact_prefix_weight_checks": prefix_checks,
                   "exact_prefix_inverse_checks": inverse_checks, "source_withdrawal_subsets": 16,
                   "exact_withdrawal_step_checks": withdrawal_checks,
                   "distinct_sequential_parent_results": len(unique_chained),
                   "provider_calls": 0, "hidden_weight_edits": 0, "BP_calls": 0},
        "negative_controls": {
            "average_local_weights": {"weights": averaged, "distance": squared_distance(averaged, central)},
            "repeated_prior_once_per_source": {"weights": repeated_prior, "distance": squared_distance(repeated_prior, central)},
            "reidentified_event": {"duplicate_and_reidentified_same_numeric_result": True,
                                   "distance_from_unique_event_objective": squared_distance(batch(relabeled, ridge, prior), central)},
            "normalizer_with_unchanged_isotropic_penalty": {"raw_weights": incorrect_raw,
                                                             "distance": squared_distance(incorrect_raw, central)},
            "scalar_chained_prior": {"a_then_b": scalar_ab, "b_then_a": scalar_ba, "pooled": scalar_pooled},
            "binary64_downdate": {"x": large, "exact_inverse": exact_inverse,
                                    "exact_denominator": exact_denom, "binary64_denominator": binary64_denom,
                                    "mantissa_bits": sys.float_info.mant_dig}},
        "affine_migration": {"transform": transform, "metric": correct_metric,
                             "transformed_solution": transformed_solution, "exact_raw_solution_equal": True},
        "claims": {"native_incremental_solver_implemented": False, "quality_gain_tested": False,
                   "wall_clock_speedup_established": False, "statistical_unlearning_established": False,
                   "distributed_source_authentication_established": False, "pouw_established": False}}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    args.output.mkdir(parents=False, exist_ok=False, mode=0o700)
    source = Path(__file__).read_bytes()
    protocol = Path(__file__).with_name("PROTOCOL.json").read_bytes()
    started = time.time()
    write_new(args.output / "INTENT.json", {"schema": "hepta.online-edit-algebra.intent.v1",
              "started_unix_seconds": started, "source_sha256": hashlib.sha256(source).hexdigest(),
              "protocol_sha256": hashlib.sha256(protocol).hexdigest(),
              "python": sys.version, "platform": platform.platform(), "argv": sys.argv,
              "automatic_retry": False, "external_inputs": [], "fraction_arithmetic": True})
    before = time.perf_counter()
    results = run_study()
    elapsed = time.perf_counter() - before
    result_hash = write_new(args.output / "RESULTS.json", results)
    use = resource.getrusage(resource.RUSAGE_SELF)
    write_new(args.output / "EXECUTION.json", {"schema": "hepta.online-edit-algebra.execution.v1",
              "status": "completed", "exit_code": 0, "study_wall_seconds": elapsed,
              "whole_process_user_seconds": use.ru_utime, "whole_process_system_seconds": use.ru_stime,
              "maximum_rss_host_units": use.ru_maxrss, "finished_unix_seconds": time.time(),
              "results_sha256": result_hash, "counts": results["counts"]})
    print(json.dumps({"status": "completed", "result_sha256": result_hash,
                      "counts": results["counts"], "study_wall_seconds": elapsed}, sort_keys=True))


if __name__ == "__main__":
    main()
