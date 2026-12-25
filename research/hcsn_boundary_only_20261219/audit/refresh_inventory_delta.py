"""Check every current path against a retained full-read inventory by blob identity."""

import argparse
import collections
import gzip
import hashlib
import json
from pathlib import Path
import time

from refresh_main_inventory import git, tree


INVENTORY = "research/hcsn_boundary_only_20261219/audit/main_source_inventory.json.gz"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--inventory-commit", required=True)
    parser.add_argument("--current-commit", required=True)
    parser.add_argument("--output", required=True, type=Path)
    arguments = parser.parse_args()
    for commit in (arguments.inventory_commit, arguments.current_commit):
        if len(commit) != 40 or any(character not in "0123456789abcdef" for character in commit):
            raise ValueError("Exact commit SHAs are required")
    if arguments.output.exists():
        raise FileExistsError(arguments.output)
    started = time.perf_counter()
    original_bytes = git("show", arguments.inventory_commit + ":" + INVENTORY)
    original = json.loads(gzip.decompress(original_bytes))
    cached = {entry["path"]: entry for entry in original["entries"]}
    if len(cached) != original["summary"]["tracked_blobs"] or original["summary"]["read_or_object_errors"]:
        raise ValueError("Baseline inventory is incomplete or contains duplicate paths")
    current = tree(arguments.current_commit)
    entries, changes = [], []
    reused = 0
    for path, (mode, identity) in sorted(current.items()):
        previous = cached.get(path)
        if previous is not None and (previous["mode"], previous["git_sha1"]) == (mode, identity):
            entries.append(previous)
            reused += 1
            continue
        data = git("show", arguments.current_commit + ":" + path)
        actual = hashlib.sha1(b"blob " + str(len(data)).encode() + b"\0" + data).hexdigest()
        if actual != identity:
            raise ValueError("Git blob identity mismatch: " + path)
        try:
            is_text = "\0" not in data.decode("utf-8")
        except UnicodeDecodeError:
            is_text = False
        entry = {"path": path, "mode": mode, "git_sha1": identity,
                 "sha256": hashlib.sha256(data).hexdigest(), "bytes": len(data),
                 "text": is_text, "lines": len(data.splitlines()) if is_text else 0}
        entries.append(entry)
        changes.append({"old": previous, "new": entry})
    groups = collections.Counter(entry["sha256"] for entry in entries)
    report = {"schema": "hcsn.full-inventory.git-identity-refresh.v2",
        "baseline_commit": original["summary"]["head"], "inventory_commit": arguments.inventory_commit,
        "baseline_inventory_file": INVENTORY, "baseline_inventory_sha256": hashlib.sha256(original_bytes).hexdigest(),
        "current_observed_commit": arguments.current_commit,
        "current_git_tree": git("rev-parse", arguments.current_commit + "^{tree}").decode().strip(),
        "tracked_blobs": len(entries), "bytes": sum(entry["bytes"] for entry in entries),
        "text_files": sum(entry["text"] for entry in entries),
        "text_lines": sum(entry["lines"] for entry in entries),
        "previously_read_blobs_reused_by_exact_path_mode_and_git_identity": reused,
        "new_or_changed_blobs_read_and_rehashed": len(changes), "read_or_object_errors": [],
        "deleted_paths": sorted(set(cached) - set(current)), "changes": changes,
        "top_level_counts": dict(sorted(collections.Counter(entry["path"].split("/")[0] for entry in entries).items())),
        "duplicate_content_groups": sum(count > 1 for count in groups.values()),
        "duplicate_extra_paths": sum(count - 1 for count in groups.values() if count > 1),
        "baseline_verification": "Retained complete-read receipt reused, not rerun; every current tree path/mode/blob compared with its entries.",
        "semantic_scope": "Complete metadata inventory plus changed-blob byte validation; targeted neuron semantics are a separate review. No exploit work or repository-wide security assurance.",
        "duplicate_scope": "Equal bytes are not permission to delete paths; fixtures, layouts and public interfaces may require duplication.",
        "execution_scope": "No product build, Rust CI, runtime activation or branch deletion.",
        "script_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        "wall_seconds": time.perf_counter() - started}
    with arguments.output.open("x") as stream:
        json.dump(report, stream, indent=2, allow_nan=False)
        stream.write("\n")
    print(json.dumps({key: report[key] for key in ("current_observed_commit", "tracked_blobs", "text_lines",
        "previously_read_blobs_reused_by_exact_path_mode_and_git_identity", "new_or_changed_blobs_read_and_rehashed", "wall_seconds")}))


if __name__ == "__main__":
    main()
