#!/usr/bin/env python3
"""Index exact metadata flags and join the two frozen-head inventories.

Flags are statements in historical source documents, not test results from this
audit. Absent keys remain absent and are never normalized to false.
"""
import argparse
import collections
import csv
import gzip
import json
import lzma
from pathlib import Path

from rebuild import require, write_csv, write_json


def read_rows(path):
    opener = lzma.open if path.suffix == ".xz" else gzip.open
    with opener(path, "rt", newline="") as stream:
        return list(csv.DictReader(stream))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=Path(__file__).resolve().parent)
    parser.add_argument("--cache", type=Path, required=True)
    parser.add_argument("--original-inventory", type=Path, required=True)
    args = parser.parse_args()
    out = args.output
    heads = read_rows(out / "heads.csv.gz")
    old_heads = read_rows(args.original_inventory / "heads.csv.gz")
    require(not ({r["branch"] for r in heads} & {r["branch"] for r in old_heads}), "overlapping branch names")
    tree_heads = collections.defaultdict(list)
    for row in heads:
        tree_heads[row["tree"]].append(row)
    path_rows = read_rows(out / "selected_paths.csv.xz")
    names = {"hia/migration.json", "hia/verification.json", "hia/joint_module_roles.json", "hia/toolchain.json"}
    groups = collections.defaultdict(list)
    for row in path_rows:
        if row["path"] in names:
            groups[(row["path"], row["oid"])].append(row)
    fields = [
        "whole_codex_rewritten", "production_dispatch_migrated", "default_release_migrated",
        "workspace_qualified", "performance_qualified", "legacy_source_retired",
        "legacy_retirement_ready", "whole_product_performance_qualified",
        "opt_in_production_callers_verified", "current_build_or_runtime_executed",
    ]
    flags = []
    counts = collections.defaultdict(lambda: collections.defaultdict(collections.Counter))
    for (path, oid), rows in sorted(groups.items()):
        data = json.loads((args.cache / oid).read_text())
        bound_heads = [head for row in rows for head in tree_heads[row["tree"]]]
        representative = min(bound_heads, key=lambda h: h["branch"])
        for field in fields:
            present = field in data
            value = json.dumps(data[field], ensure_ascii=False, sort_keys=True) if present else ""
            flags.append({
                "path": path, "oid": oid, "field": field, "present": present,
                "value_json": value, "head_count": len(bound_heads),
                "representative_commit": representative["sha"],
                "representative_tree": representative["tree"],
            })
            counts[path][field][value if present else "<absent>"] += 1
    all_heads = old_heads + heads
    old_bindings = read_rows(args.original_inventory / "bindings.csv.gz")
    new_bindings = read_rows(out / "bindings.csv.gz")
    keys = list(old_bindings[0])[1:]
    require(list(new_bindings[0])[1:] == keys, "incompatible key-path schemas")
    all_bindings = old_bindings + new_bindings
    require({r["branch"] for r in all_bindings} == {r["branch"] for r in all_heads}, "binding coverage mismatch")
    presence = [{
        "path": key, "non_hia_named_heads": sum(bool(r[key]) for r in old_bindings),
        "hia_named_heads": sum(bool(r[key]) for r in new_bindings),
        "all_heads": sum(bool(r[key]) for r in all_bindings),
    } for key in keys]
    coexistence = [{
        "path_a": a, "path_b": b, "heads_with_both": sum(bool(r[a] and r[b]) for r in all_bindings),
    } for a in keys for b in keys]
    roles = "codex-rs/hepta-neuron/src/cell_roles.rs"
    route = "codex-rs/hepta-intelligence/src/cell_circuit_route.rs"
    host = "codex-rs/hepta-agentd/src/terminal_host.rs"
    combinations = {
        "roles_and_route": sum(bool(r[roles] and r[route]) for r in all_bindings),
        "roles_and_terminal_host": sum(bool(r[roles] and r[host]) for r in all_bindings),
        "roles_and_route_and_terminal_host": sum(bool(r[roles] and r[route] and r[host]) for r in all_bindings),
        "scope": "Exact paths coexisting at a head; not call reachability, compilation or integration success",
    }
    combined = {
        "schema": 1,
        "non_hia_named_heads": len(old_heads), "hia_named_heads": len(heads), "all_frozen_heads": len(all_heads),
        "unique_commits": len({r["sha"] for r in all_heads}), "unique_root_trees": len({r["tree"] for r in all_heads}),
        "commit_overlap_between_subsets": len({r["sha"] for r in old_heads} & {r["sha"] for r in heads}),
        "root_tree_overlap_between_subsets": len({r["tree"] for r in old_heads} & {r["tree"] for r in heads}),
        "original_key_count": len(keys), "combined_key_binding_cells": len(all_heads) * len(keys),
        "focused_coexistence": combinations,
        "scope": "Join of prior non-HIA bindings and this fresh HIA-name subset; not all-head semantic or execution qualification",
    }
    write_csv(out / "capability_flags.csv.gz", list(flags[0]), flags)
    write_json(out / "capability_flag_counts.json", counts)
    write_json(out / "combined_coverage.json", combined)
    write_csv(out / "combined_key_presence.csv", list(presence[0]), presence)
    write_csv(out / "combined_key_coexistence.csv", list(coexistence[0]), coexistence)
    print(json.dumps(combined, sort_keys=True))


if __name__ == "__main__":
    main()
