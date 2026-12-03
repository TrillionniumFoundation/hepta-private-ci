"""Pin complete Git trees and compare selected learning surfaces without fetching.

This inventories names and Git object identities, not semantic review coverage.
No model, Rust build, external process, or network request is started.
"""

import argparse
from collections import Counter
import gzip
import hashlib
import json
import os
from pathlib import Path
import subprocess


PINS = {
    "hepta_main": ("hepta", "be506ace0fd86c142c971cd8544798a3730196df"),
    "hepta_current_owner": ("hepta", "976a066054d7ced46319d8a3d60373b250a46859"),
    "hepta_shared_head": ("hepta", "e82bf2fd860385d5ec6f52e61a7fc568a2372c8f"),
    "hepta_provider_origin": ("hepta", "b238e12636a9f69542c7d9e00029652d6bf5bd6c"),
    "hepta_memory_recovery": ("hepta", "f9badfbb39878ba16c9364b96363da2fe2774092"),
    "hepta_native_q24": ("hepta", "577634d402e8bed8c7e67c8d07b99b80752bb16f"),
    "chain_main": ("chain", "59bd6ae4223caff6695dc9cf2ee2cdcdc6df5e88"),
    "chain_learning_candidate": ("chain", "98a5b3d09ce9c55619c05ae6e72670803c33e16e"),
}

SURFACES = {
    "hepta_shared_head": "codex-rs/hepta-neuron/src/cell_head_ridge_statistics.rs",
    "hepta_provider_origin": "codex-rs/core/src/model_provider_policy/tool_origin.rs",
    "hepta_memory_recovery": "codex-rs/hepta-memory/src/cognitive_store_recovery.rs",
    "hepta_native_q24": "codex-rs/hepta-neuron/src/cell_head_action_only_certificate.rs",
    "chain_learning_candidate": "scripts/dev_circuit_evaluation.py",
}


def encoded(value):
    return (json.dumps(value, ensure_ascii=False, sort_keys=True, indent=2) + "\n").encode()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--hepta-repo", type=Path, required=True)
    parser.add_argument("--chain-repo", type=Path, required=True)
    parser.add_argument("--source-repo", action="append", default=[], metavar="PIN=PATH",
                        help="Optional local object-store override for a pinned candidate")
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    repos = {"hepta": args.hepta_repo, "chain": args.chain_repo}
    overrides = dict(value.split("=", 1) for value in args.source_repo)
    if set(overrides) - PINS.keys():
        parser.error("unknown source-repo pin")
    env = {**os.environ, "GIT_NO_LAZY_FETCH": "1", "GIT_TERMINAL_PROMPT": "0"}
    args.output.mkdir(parents=True, exist_ok=True)
    entries_by_pin = {}
    report = {"schema": "hepta-chain-tree-inventory-v1", "semantic_review_complete": False,
              "scope": "all tracked paths in eight pinned trees; selected blob comparisons",
              "pins": {}, "selected_surfaces": {}}
    for name, (repo, commit) in PINS.items():
        command = ["git", "-C", str(overrides.get(name, repos[repo]))]
        raw = subprocess.check_output(command + ["ls-tree", "-r", "-z", commit], env=env)
        entries = []
        for row in raw.split(b"\0"):
            if not row:
                continue
            metadata, path = row.split(b"\t", 1)
            mode, kind, oid = metadata.decode().split()
            entries.append({"path": path.decode(), "mode": mode, "kind": kind, "oid": oid})
        entries_by_pin[name] = {entry["path"]: entry for entry in entries}
        payload = encoded(entries)
        archive = gzip.compress(payload, mtime=0)
        filename = name + ".tree.json.gz"
        (args.output / filename).write_bytes(archive)
        main_name = repo + "_main"
        ancestry = subprocess.run(command + ["merge-base", "--is-ancestor", commit,
                                             PINS[main_name][1]], env=env, capture_output=True)
        report["pins"][name] = {
            "commit": commit,
            "tree": subprocess.check_output(command + ["rev-parse", commit + "^{tree}"], env=env).decode().strip(),
            "tracked_entries": len(entries),
            "top_level_counts": dict(sorted(Counter(e["path"].split("/")[0] for e in entries).items())),
            "ancestor_of_main": True if ancestry.returncode == 0 else False if ancestry.returncode == 1 else None,
            "ancestry_error": ancestry.stderr.decode().strip() or None,
            "tree_inventory_file": filename,
            "tree_inventory_sha256": hashlib.sha256(payload).hexdigest(),
            "compressed_sha256": hashlib.sha256(archive).hexdigest(),
        }
    for name, path in SURFACES.items():
        repo, _ = PINS[name]
        main_entry = entries_by_pin[repo + "_main"].get(path)
        candidate = entries_by_pin[name].get(path)
        report["selected_surfaces"][name] = {
            "path": path, "candidate_entry": candidate, "main_entry": main_entry,
            "same_blob_as_main": candidate is not None and candidate == main_entry,
        }
    (args.output / "SOURCE_INVENTORY.json").write_bytes(encoded(report))
    print(json.dumps({"pins": {name: {key: value[key] for key in (
        "commit", "tracked_entries", "ancestor_of_main")} for name, value in report["pins"].items()},
        "selected_surfaces": report["selected_surfaces"]}, indent=2))


if __name__ == "__main__":
    main()
