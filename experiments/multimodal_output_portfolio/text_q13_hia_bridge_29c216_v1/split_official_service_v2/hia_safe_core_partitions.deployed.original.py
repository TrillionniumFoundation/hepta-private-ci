"""Bounded terminal-path partitions for optional independent refinement.

This module builds formulas, never imports a solver or executes a candidate.
The caller must prove coverage, both path-uniqueness obligations and EVERY
Core x machine cell under its unchanged ABI assumptions and shared deadline.
There is no user-supplied predicate, truncation, reachable-cell heuristic or
replacement for the separate machine-memory and ABI-preservation checks.
"""
from __future__ import annotations

from dataclasses import dataclass


STRATEGY = "terminal-cross-product.v1"
LIMITS = {
    "core_terminal_paths": 32,
    "machine_terminal_paths": 32,
    "cross_product_cells": 256,
    "structural_queries": 3,
    "aggregate_query_bytes": 64 * 1024 * 1024,
}


class PartitionUnsupported(ValueError):
    """The optional partition strategy cannot cover the entire supplied model."""


@dataclass(frozen=True)
class Query:
    name: str
    violation: object
    guard: object
    core_path: int | None = None
    machine_path: int | None = None


@dataclass(frozen=True)
class Plan:
    queries: tuple[Query, ...]
    core_count: int
    machine_count: int
    cell_count: int

    def metadata(self):
        return {"strategy": STRATEGY, "core_terminal_paths": self.core_count,
                "machine_terminal_paths": self.machine_count,
                "cross_product_cells": self.cell_count,
                "structural_queries": 3, "total_queries": len(self.queries),
                "limits": dict(LIMITS), "cells_pruned": 0,
                "raw_abi_assumptions_unchanged": True}


def build_plan(theory, reference, observed, *, check_time):
    """Partition the ACTUAL bounded Core and machine outcome inventories.

    Empty inventories and excess bounds are unsupported, never silently
    dropped. In normal use the original terminal-coverage obligation has
    already passed before this function is reached. Abort outcomes remain in
    both inventories. Machine faults are still checked by the original,
    independent machine-memory and SysV obligations before this stage.

    Coverage is independently queried over the generated cross-product.
    Overlapping outcomes are rejected separately on each model, so a selected
    outcome equals that model's original priority-merge semantics. Per-cell
    checks compare full return words (except on mutual abort), abort kind and
    the entire caller-memory array, including prior writes on abort paths.
    """
    z, ctx = theory.z, theory.ctx
    counts = (len(reference), len(observed))
    if (not 0 < counts[0] <= LIMITS["core_terminal_paths"]
            or not 0 < counts[1] <= LIMITS["machine_terminal_paths"]
            or counts[0] * counts[1] > LIMITS["cross_product_cells"]):
        raise PartitionUnsupported("entire Core/machine terminal cross-product exceeds declared bounds")
    for rows in (reference, observed):
        for row in rows:
            check_time()
            if (type(row) is not dict or set(row) != {"kind", "path", "value", "memory"}
                    or row["kind"] not in ("return", "abort")):
                raise PartitionUnsupported("terminal outcome schema is unsupported")
    false, true = z.BoolVal(False, ctx=ctx), z.BoolVal(True, ctx=ctx)
    cells = []
    guards = []
    for i, core in enumerate(reference):
        for j, machine in enumerate(observed):
            check_time()
            guard = z.And(core["path"], machine["path"])
            violation = z.Or(
                z.BoolVal((core["kind"] == "abort") != (machine["kind"] == "abort"), ctx=ctx),
                z.And(z.BoolVal(core["kind"] != "abort", ctx=ctx),
                      core["value"] != machine["value"]),
                core["memory"] != machine["memory"])
            guards.append(guard)
            cells.append(Query(f"terminal_pair_{i:02d}_{j:02d}", violation, guard, i, j))

    def overlap(rows):
        pairs = []
        for i in range(len(rows)):
            for j in range(i):
                check_time()
                pairs.append(z.And(rows[i]["path"], rows[j]["path"]))
        return z.Or(*pairs, false)

    check_time()
    structural = (
        Query("partition_domain_coverage", z.Not(z.Or(*guards, false)), true),
        Query("partition_core_paths_disjoint", overlap(reference), true),
        Query("partition_machine_paths_disjoint", overlap(observed), true),
    )
    check_time()
    return Plan(structural + tuple(cells), counts[0], counts[1], len(cells))
