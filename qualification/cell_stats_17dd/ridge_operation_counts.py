#!/usr/bin/env python3
"""Exact source-level loop counts, not a wall-time or end-to-end benchmark.

Run: python qualification/cell_stats_17dd/ridge_operation_counts.py
Uses only Python's standard library. Fixed parent, features, targets and SUM
ridge throughout; every compared final solution has the same objective.
"""

from __future__ import annotations

import csv
import hashlib
import json
from pathlib import Path
import time


def shapes(d: int, k: int) -> tuple[int, int, int]:
    """p includes bias; k includes learned action and value, not uncertainty."""
    assert 1 <= d <= 64 and 2 <= k <= 17
    p = d + 1
    # One multiply/accumulate per data Gram/RHS entry. The old unit-weight
    # fitter's extra multiplication by weight=1 is excluded by its receipt.
    data = p * (p + k)
    solve = k * p + (p**3 - p) // 6 + (p + k) * p * (2 * p - 1)
    # Independently enumerate the actual inner-product loop iteration counts.
    gram_rhs = sum(1 for _ in range(p) for _ in range(p))
    gram_rhs += sum(1 for _ in range(k) for _ in range(p))
    prior = sum(1 for _ in range(k) for _ in range(p))
    cholesky = sum(1 for i in range(p) for j in range(i + 1) for _ in range(j))
    triangular = sum(i + p - 1 - i for i in range(p))
    residual = sum(1 for _ in range(p) for _ in range(p))
    assert data == gram_rhs
    assert solve == prior + cholesky + (p + k) * (triangular + residual)
    return p, data, solve


def scenarios(n: int, d: int, k: int, shards: int) -> dict[str, int | float]:
    assert 1 <= shards <= n <= 256 and n % shards == 0
    p, data, solve = shapes(d, k)
    prefixes = [(n // shards) * j for j in range(1, shards + 1)]
    repeated_rows = sum(prefixes)
    assert repeated_rows == n * (shards + 1) // 2
    integer_macs = n * data
    merge_adds = (shards - 1) * data
    # Identical publication cadence retains all shards solves. Final-only
    # cadence deliberately removes intermediate candidates from both baselines.
    repeated = repeated_rows * data + shards * solve
    every_prefix = integer_macs + merge_adds + shards * solve
    once = integer_macs + merge_adds + solve
    final_batch = n * data + solve
    return {
        'n': n, 'd': d, 'p_with_bias': p, 'k_learned': k, 'shards': shards,
        'one_solve_fp64_mac_terms': solve,
        'repeat_prefix_batch_fp64_mac_terms': repeated,
        'cached_stats_i128_mac_terms': integer_macs,
        'cached_stats_i128_merge_additions': merge_adds,
        'cached_stats_each_prefix_fp64_mac_terms': shards * solve,
        'cached_stats_final_only_fp64_mac_terms': solve,
        'single_final_batch_fp64_mac_terms': final_batch,
        'abstract_equal_unit_same_cadence_ratio': repeated / every_prefix,
        'abstract_equal_unit_final_only_ratio': final_batch / once,
        # If one merge-add costs one FP64 MAC and ignores nonarithmetic work,
        # this is the strict upper threshold on i128-MAC/FP64-MAC cost for
        # cached moments to reduce same-cadence arithmetic cost.
        'i128_mac_relative_cost_threshold_if_merge_add_cost_1':
            (shards + 1) / 2 - (shards - 1) / n,
    }


def write_csv(path: Path, rows: list[dict]) -> None:
    with path.open('w', newline='') as out:
        writer = csv.DictWriter(out, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


def main() -> None:
    started = time.perf_counter()
    directory = Path(__file__).resolve().parent
    source = directory.parents[1] / 'codex-rs/hepta-neuron/src'
    rows = [scenarios(n, d, k, m)
            for d in (4, 16, 32, 64) for k in (2, 5, 17)
            for n in (32, 128, 256) for m in (4, 8)]
    crossovers = []
    for d in (4, 16, 32, 64):
        for k in (2, 5, 17):
            p, data, solve = shapes(d, k)
            crossovers.append({
                'd': d, 'p_with_bias': p, 'k_learned': k,
                'data_mac_terms_per_row': data,
                'one_solve_fp64_mac_terms': solve,
                # Symbolic equal-count crossover only; i128 and FP64 costs differ.
                'n_where_data_terms_reach_solve_terms': (solve + data - 1) // data,
                'matrix_q48_bytes_excluding_row_identity': 16 * data,
                'row_identity_bytes_per_row': 96,
            })
    write_csv(directory / 'ridge_operation_counts.csv', rows)
    write_csv(directory / 'ridge_operation_crossovers.csv', crossovers)
    report = {
        'scope': 'Exact MAC-term/addition counts from bounded loops, not CPU instructions or time.',
        'cases': len(rows),
        'loop_enumeration_verified': True,
        'excluded': ['encoder', 'target generation', 'validation', 'hashing',
                     'sorting', 'allocation', 'matrix scaling and divisions',
                     'sqrt', 'freezing', 'network', 'admission'],
        'warning': ('i128 MAC, FP64 MAC and checked i128 addition have different '
                    'costs. Abstract equal-unit ratios are not speedups. '
                    'A single final batch is not arithmetically improved by '
                    'partitioning when equal costs are assumed.'),
        'source_sha256': {name: hashlib.sha256((source / name).read_bytes()).hexdigest()
                          for name in ('cell_head_ridge.rs', 'cell_head_ridge_solver.rs',
                                       'cell_head_ridge_statistics.rs')},
        'elapsed_seconds': time.perf_counter() - started,
    }
    (directory / 'ridge_operation_counts.json').write_text(json.dumps(report, indent=2) + '\n')
    print(json.dumps(report, indent=2))
    print(json.dumps(scenarios(256, 64, 17, 8), indent=2))


if __name__ == '__main__':
    main()
