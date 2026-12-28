"""Refresh the full tracked-blob inventory by exact Git identity reuse."""

import collections
import gzip
import hashlib
import json
from pathlib import Path
import subprocess
import time


ROOT = Path(__file__).resolve().parents[3]
HERE = Path(__file__).resolve().parent
OLD = "45f4d808197b04a6a68ba4b2ac3d6f0c80944573"
NEW = "47601b765ac1f6831bb0403a64cb42200729850b"


def git(*args):
    return subprocess.run(["git", *args], cwd=ROOT, capture_output=True,
                          check=True, timeout=30).stdout


def tree(commit):
    result = {}
    for row in git("ls-tree", "-rz", commit).split(b"\0"):
        if not row:
            continue
        metadata, path = row.split(b"\t", 1)
        mode, kind, sha = metadata.decode().split()
        if kind != "blob":
            raise ValueError("Unexpected non-blob tracked entry: " + path.decode())
        result[path.decode()] = (mode, sha)
    return result


def main():
    started = time.perf_counter()
    original_bytes = (HERE / "main_source_inventory.json.gz").read_bytes()
    original = json.loads(gzip.decompress(original_bytes))
    assert original["summary"]["head"] == OLD
    old_tree, new_tree = tree(OLD), tree(NEW)
    cached = {row["path"]: row for row in original["entries"]}
    assert len(cached) == len(original["entries"]) and set(cached) == set(old_tree)
    assert all((cached[path]["mode"], cached[path]["git_sha1"]) == identity
               for path, identity in old_tree.items())
    entries, changes, reused = [], [], 0
    for path, (mode, sha) in sorted(new_tree.items()):
        if old_tree.get(path) == (mode, sha):
            entries.append(cached[path])
            reused += 1
            continue
        data = git("show", NEW + ":" + path)
        actual = hashlib.sha1(b"blob " + str(len(data)).encode() + b"\0" + data).hexdigest()
        assert actual == sha
        try:
            text = data.decode("utf-8")
            is_text = "\0" not in text
        except UnicodeDecodeError:
            is_text = False
        row = {"path": path, "git_sha1": sha,
               "sha256": hashlib.sha256(data).hexdigest(), "bytes": len(data),
               "mode": mode, "text": is_text,
               "lines": len(data.splitlines()) if is_text else 0}
        entries.append(row)
        changes.append({"old": cached.get(path), "new": row})
        destination = HERE / "main_refresh_47601b7_sources" / path
        destination.parent.mkdir(parents=True, exist_ok=True)
        destination.write_bytes(data)
    deleted = sorted(set(old_tree) - set(new_tree))
    groups = collections.Counter(row["sha256"] for row in entries)
    report = {
        "schema": "hcsn.full-inventory.git-identity-refresh.v1",
        "baseline_commit": OLD, "current_observed_commit": NEW,
        "baseline_inventory_sha256": hashlib.sha256(original_bytes).hexdigest(),
        "baseline_inventory_file": "main_source_inventory.json.gz",
        "current_git_tree": git("rev-parse", NEW + "^{tree}").decode().strip(),
        "baseline_tree_completely_matched_to_saved_entries": True,
        "tracked_blobs": len(entries), "bytes": sum(row["bytes"] for row in entries),
        "text_files": sum(row["text"] for row in entries),
        "text_lines": sum(row["lines"] for row in entries if row["text"]),
        "previously_read_blobs_reused_by_exact_path_mode_and_git_identity": reused,
        "new_or_changed_blobs_read_and_rehashed": len(changes),
        "deleted_paths": deleted, "read_or_object_errors": [],
        "changes": changes, "duplicate_content_groups": sum(n > 1 for n in groups.values()),
        "duplicate_extra_paths": sum(n - 1 for n in groups.values() if n > 1),
        "reconstruction": "Reuse baseline entries except deletions and replace/add every changes.new entry; every current tracked path and Git identity was checked.",
        "semantic_delta": "Only Supervisor restart-budget test assertions changed: assert one AutomaticRestartQueued event for each attempt and the cumulative RestartQueued event count. HCSN and production sources are unchanged between these two commits.",
        "execution_scope": "Read-only Git/text review; no Rust tests or product CI executed by this refresh.",
        "wall_seconds": time.perf_counter() - started,
    }
    out = HERE / "MAIN_REFRESH_47601b7.json"
    out.write_text(json.dumps(report, indent=2) + "\n")
    print(json.dumps({key: report[key] for key in ["current_observed_commit", "tracked_blobs", "bytes", "text_lines", "previously_read_blobs_reused_by_exact_path_mode_and_git_identity", "new_or_changed_blobs_read_and_rehashed", "wall_seconds"]}, indent=2))


if __name__ == "__main__":
    main()
