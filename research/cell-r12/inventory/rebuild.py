#!/usr/bin/env python3
"""Refresh key-path bindings at fixed heads without writing any remote refs.

The R11 second inventory is reused only for byte-identical commit SHAs.
HIA-named heads are recorded, not expanded. New/moved non-HIA heads must
already be available in an independent shallow, blob-filtered bare repository.
This is a commit/tree/path inventory, not source review or runtime testing.
"""
import argparse
import collections
import csv
import gzip
import hashlib
import io
import json
from pathlib import Path
import re
import subprocess


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def read_refs(path: Path) -> dict[str, str]:
    rows: dict[str, str] = {}
    for line in path.read_text().splitlines():
        sha, ref = line.split()
        assert re.fullmatch(r"[0-9a-f]{40}", sha), sha
        assert ref.startswith("refs/heads/"), ref
        branch = ref.removeprefix("refs/heads/")
        assert branch not in rows, branch
        rows[branch] = sha
    return rows


def read_csv_gz(path: Path) -> tuple[list[str], list[dict[str, str]]]:
    with gzip.open(path, "rt", newline="") as stream:
        reader = csv.DictReader(stream)
        keys = reader.fieldnames
        assert keys
        return keys, list(reader)


def write_csv(path: Path, keys: list[str], rows: list[dict]) -> None:
    text = io.StringIO(newline="")
    writer = csv.DictWriter(text, fieldnames=keys, lineterminator="\n")
    writer.writeheader()
    writer.writerows(rows)
    data = text.getvalue().encode()
    if path.suffix == ".gz":
        data = gzip.compress(data, mtime=0)
    path.write_bytes(data)


def write_json(path: Path, data: dict) -> None:
    path.write_text(json.dumps(data, ensure_ascii=False, sort_keys=True, indent=2) + "\n")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--baseline", required=True, type=Path)
    parser.add_argument("--git-dir", required=True, type=Path)
    parser.add_argument("--output", type=Path, default=Path(__file__).resolve().parent)
    args = parser.parse_args()
    baseline, repo, out = args.baseline, args.git_dir, args.output
    assert (out / "current.tsv").is_file()

    old = read_refs(baseline / "current.tsv")
    current = read_refs(out / "current.tsv")
    _, old_heads_rows = read_csv_gz(baseline / "data/heads.csv.gz")
    binding_keys, old_binding_rows = read_csv_gz(baseline / "data/bindings.csv.gz")
    keys = binding_keys[1:]
    assert binding_keys[0] == "branch"
    old_heads = {row["branch"]: row for row in old_heads_rows}
    old_bindings = {row["branch"]: row for row in old_binding_rows}
    assert len(old_heads) == len(old_heads_rows)
    assert len(old_bindings) == len(old_binding_rows)
    old_summary = json.loads((baseline / "data/summary.json").read_text())
    old_totals = json.loads((baseline / "totals.json").read_text())
    for path in ("current.tsv", "data/heads.csv.gz"):
        assert sha256(baseline / path) == old_totals["digests"][path]
    assert {name: row["sha"] for name, row in old_heads.items()} == {
        name: sha for name, sha in old.items() if "hia" not in name.lower()
    }
    assert set(old_heads) == set(old_bindings)
    assert old_summary["keys"] == keys
    assert old_summary["heads_total"] == len(old)
    assert old_summary["heads"] == len(old_heads)
    baseline_coexist = [
        [sum(bool(row[a] and row[b]) for row in old_binding_rows) for a in keys]
        for b in keys
    ]
    assert baseline_coexist == old_summary["coexist"]

    added = set(current) - set(old)
    removed = set(old) - set(current)
    moved = {name for name in set(current) & set(old) if current[name] != old[name]}
    unchanged = set(current) & set(old) - moved
    reserved = {name: sha for name, sha in current.items() if "hia" in name.lower()}
    eligible = {name: sha for name, sha in current.items() if name not in reserved}
    fresh_names = sorted((added | moved) & set(eligible))
    assert not (added | moved) & set(reserved), "HIA ref changes require separate reporting"
    fresh_commits = sorted({eligible[name] for name in fresh_names})

    def git(*parts: str) -> bytes:
        result = subprocess.run(
            ["git", "--git-dir", str(repo), *parts],
            check=True, capture_output=True,
        )
        return result.stdout

    fresh_commit_rows = []
    commit_trees: dict[str, str] = {}
    for sha in fresh_commits:
        body = git("cat-file", "commit", sha)
        calculated = hashlib.sha1(b"commit " + str(len(body)).encode() + b"\0" + body).hexdigest()
        assert calculated == sha
        first = body.splitlines()[0].decode()
        assert re.fullmatch(r"tree [0-9a-f]{40}", first), first
        tree = first.split()[1]
        commit_trees[sha] = tree
        fresh_commit_rows.append({
            "sha": sha, "tree": tree,
            "commit_body_sha256": hashlib.sha256(body).hexdigest(),
            "commit_git_object_hash_verified": True,
        })

    tree_keys: dict[str, dict[str, str]] = {}
    tree_stats = []
    fresh_paths_union: set[str] = set()
    for tree in sorted(set(commit_trees.values())):
        raw = git("ls-tree", "-r", "-z", "--full-tree", tree)
        lookup = {}
        modes: collections.Counter[str] = collections.Counter()
        types: collections.Counter[str] = collections.Counter()
        paths = set()
        for entry in raw.split(b"\0"):
            if not entry:
                continue
            meta, path_bytes = entry.split(b"\t", 1)
            mode, kind, oid = meta.decode().split()
            path = path_bytes.decode("utf-8", "surrogateescape")
            assert path not in paths
            paths.add(path)
            modes[mode] += 1
            types[kind] += 1
            if path in keys:
                assert kind == "blob", (path, kind)
                lookup[path] = oid
        fresh_paths_union.update(paths)
        tree_keys[tree] = {key: lookup.get(key, "") for key in keys}
        tree_stats.append({
            "tree": tree,
            "recursive_entries": len(paths),
            "ls_tree_z_sha256": hashlib.sha256(raw).hexdigest(),
            "key_paths_present": len(lookup),
            "entry_types": json.dumps(dict(types), sort_keys=True),
            "entry_modes": json.dumps(dict(modes), sort_keys=True),
        })

    heads, bindings, provenance = [], [], []
    for name, sha in sorted(eligible.items()):
        if name in fresh_names:
            tree = commit_trees[sha]
            row = {"branch": name, **tree_keys[tree]}
            source = "fresh_commit_and_recursive_tree"
        else:
            assert old[name] == sha
            assert old_heads[name]["sha"] == sha
            tree = old_heads[name]["tree"]
            row = dict(old_bindings[name])
            source = "r11_second_same_commit_sha"
        heads.append({"branch": name, "sha": sha, "tree": tree})
        bindings.append(row)
        provenance.append({
            "branch": name, "sha": sha, "tree": tree, "source": source,
            "reference_delta": "added" if name in added else "moved" if name in moved else "unchanged",
        })

    by_name = {row["branch"]: row for row in bindings}
    assert len(heads) == len(bindings) == len(eligible)
    main_head = next(row for row in heads if row["branch"] == "main")
    counts = []
    for key in keys:
        seen = [row[key] for row in bindings if row[key]]
        counts.append({
            "path": key,
            "baseline_heads_present": sum(bool(row[key]) for row in old_binding_rows),
            "current_heads_present": len(seen),
            "current_unique_blobs": len(set(seen)),
            "main_blob": by_name["main"][key],
            "fresh_heads_present": sum(bool(by_name[name][key]) for name in fresh_names),
        })
    coexist = [
        [sum(bool(row[a] and row[b]) for row in bindings) for a in keys]
        for b in keys
    ]
    ref_changes = [{
        "branch": name,
        "change": "added" if name in added else "removed" if name in removed else "moved",
        "old_sha": old.get(name, ""), "current_sha": current.get(name, ""),
        "hia_reserved": "hia" in name.lower(),
    } for name in sorted(added | removed | moved)]
    binding_changes = [{
        "branch": name,
        "reference_delta": "added" if name in added else "moved",
        "path": key,
        "old_blob": old_bindings.get(name, {}).get(key, ""),
        "current_blob": by_name[name][key],
    } for name in fresh_names for key in keys
        if old_bindings.get(name, {}).get(key, "") != by_name[name][key]]
    key_refs = []
    for label, key in (
        ("cell_roles_path", "codex-rs/hepta-neuron/src/cell_roles.rs"),
        ("explicit_v4_host_path", "codex-rs/hepta-agentd/src/terminal_host.rs"),
        ("shared_terminal_replay_path", "codex-rs/hepta-agentd/src/shared_terminal_replay.rs"),
        ("cell_route_path", "codex-rs/hepta-intelligence/src/cell_circuit_route.rs"),
    ):
        for row in heads:
            blob = by_name[row["branch"]][key]
            if blob:
                key_refs.append({"category": label, **row, "path": key, "blob": blob})

    write_csv(out / "heads.csv.gz", ["branch", "sha", "tree"], heads)
    write_csv(out / "bindings.csv.gz", binding_keys, bindings)
    write_csv(out / "provenance.csv.gz", ["branch", "sha", "tree", "source", "reference_delta"], provenance)
    write_csv(out / "reserved_hia_refs.csv.gz", ["branch", "sha"], [
        {"branch": name, "sha": sha} for name, sha in sorted(reserved.items())
    ])
    write_csv(out / "reference_changes.csv", ["branch", "change", "old_sha", "current_sha", "hia_reserved"], ref_changes)
    write_csv(out / "binding_changes.csv", ["branch", "reference_delta", "path", "old_blob", "current_blob"], binding_changes)
    write_csv(out / "key_path_counts.csv", list(counts[0]), counts)
    write_csv(out / "key_presence_refs.csv.gz", ["category", "branch", "sha", "tree", "path", "blob"], key_refs)
    write_csv(out / "fresh_commits.csv", list(fresh_commit_rows[0]), fresh_commit_rows)
    write_csv(out / "fresh_tree_scans.csv", list(tree_stats[0]), tree_stats)

    source_hashes = {
        "r11_second/" + path: sha256(baseline / path)
        for path in ("current.tsv", "data/heads.csv.gz", "data/bindings.csv.gz", "data/summary.json", "totals.json")
    }
    summary = {
        "schema": "hepta.cell_inventory_delta.v1",
        "repository": "TrillionniumFoundation/hepta-private-ci",
        "snapshot_source": "current.tsv copied from root-fixed remote-heads.tsv",
        "baseline": "research/cell-r11/scope/second",
        "baseline_heads_total": len(old),
        "heads_total": len(current),
        "reserved_hia_ref_only": len(reserved),
        "heads_with_commit_tree_key_bindings": len(heads),
        "unique_commits": len({row["sha"] for row in heads}),
        "unique_root_trees": len({row["tree"] for row in heads}),
        "reference_delta": {
            "added": len(added), "removed": len(removed), "moved": len(moved),
            "unchanged": len(unchanged),
            "hia_removed": sum("hia" in name.lower() for name in removed),
            "hia_added_or_moved": sum("hia" in name.lower() for name in added | moved),
        },
        "coverage": {
            "fresh_non_hia_heads": len(fresh_names),
            "fresh_commits": len(fresh_commits),
            "fresh_root_trees": len(tree_keys),
            "fresh_recursive_entry_occurrences_per_distinct_tree": sum(row["recursive_entries"] for row in tree_stats),
            "fresh_recursive_distinct_paths": len(fresh_paths_union),
            "reused_non_hia_heads_at_identical_sha": len(heads) - len(fresh_names),
            "key_paths": len(keys),
            "key_bindings_cells_including_absence": len(keys) * len(heads),
            "new_key_blob_bindings_not_in_prior_branch": len(binding_changes),
            "source_files_line_reviewed_by_this_inventory": 0,
            "branch_runtime_tests_performed_by_this_inventory": 0,
            "all_branch_source_byte_counts_recomputed": False,
        },
        "main": {
            **main_head,
            "bindings": {key: by_name["main"][key] for key in keys},
            "cell_roles_path_present": bool(by_name["main"]["codex-rs/hepta-neuron/src/cell_roles.rs"]),
            "explicit_v4_terminal_host_path_present": bool(by_name["main"]["codex-rs/hepta-agentd/src/terminal_host.rs"]),
        },
        "keys": keys, "coexist": coexist,
        "baseline_input_sha256": source_hashes,
        "limitations": [
            "This is a fixed-ref commit/tree/key-path inventory, not line-by-line review or runtime validation of every branch.",
            "Reused rows inherit the R11 second inventory evidence; this run does not re-read their Git objects.",
            "HIA-named branches are reference-only and not expanded or modified.",
            "Path coexistence does not prove compiled inclusion, reachable execution, correct integration, or RSI.",
            "No inference is made about why remote references disappeared.",
            "Snapshot describes supplied fixed refs, not remote changes after the snapshot.",
        ],
    }
    write_json(out / "summary.json", summary)
    digest_files = [
        "current.tsv", "heads.csv.gz", "bindings.csv.gz", "provenance.csv.gz",
        "reserved_hia_refs.csv.gz", "reference_changes.csv", "binding_changes.csv",
        "key_path_counts.csv", "key_presence_refs.csv.gz", "fresh_commits.csv",
        "fresh_tree_scans.csv", "summary.json", "rebuild.py",
    ]
    write_json(out / "digests.json", {path: sha256(out / path) for path in digest_files})
    print(json.dumps({
        "heads_total": len(current), "expanded_bindings_heads": len(heads),
        "fresh": len(fresh_names), "reused": len(heads) - len(fresh_names),
        "reserved_hia": len(reserved), "keys": len(keys),
        "main": main_head["sha"],
        "cell_roles_heads": next(row["current_heads_present"] for row in counts if row["path"].endswith("/cell_roles.rs")),
        "terminal_host_heads": next(row["current_heads_present"] for row in counts if row["path"].endswith("/terminal_host.rs")),
    }, sort_keys=True))


if __name__ == "__main__":
    main()
