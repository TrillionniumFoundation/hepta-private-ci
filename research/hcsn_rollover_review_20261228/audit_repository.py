"""Inventory the pinned Git tree and scan every locally present tracked text file.

This is coverage/accounting, not a semantic audit of each file or remote branch.
It reads tree metadata without requesting blob sizes or fetching absent blobs.
Only the two requested inventory reports are written; project files are untouched.
"""
import argparse
from collections import Counter, defaultdict
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import re
import subprocess
import time


EXTENSIONS = frozenset(".rs .py .md .hia .toml .ts .tsx .js .c .cpp .h .sh .yml .yaml .bzl .proto .sql".split())
PATTERNS = {
    "hcsn": re.compile(r"(?<![A-Za-z0-9])hcsn(?![A-Za-z0-9])|Hepta[ _-]+Continuous[ _-]+Spiking", re.I),
    "free_boundary": re.compile(r"free[\s_\-\u2010-\u2014]+boundar(?:y|ies)", re.I),
    "he_xiong": re.compile(r"\bHe[\s_\-\u2010-\u2014]+Xiong\b|Rollover\s+Risk\s+and\s+Credit\s+Risk", re.I),
}


def git(root, *args):
    return subprocess.check_output(["git", "-C", str(root), *args])


def inventory(root, heads_path, output):
    start = time.perf_counter()
    pinned = git(root, "rev-parse", "HEAD").decode().strip()
    raw_tree = git(root, "ls-tree", "-rz", pinned)
    rows = []
    for record in raw_tree.split(b"\0"):
        if not record:
            continue
        metadata, path = record.split(b"\t", 1)
        mode, kind, oid = metadata.decode("ascii").split()
        rows.append((mode, kind, oid, path.decode("utf-8", errors="surrogateescape")))
    by_extension = defaultdict(Counter)
    by_top_directory = defaultdict(Counter)
    total, hit_counts, hit_file_counts = Counter(), Counter(), Counter()
    changed, errors, unstable, relevant = [], [], [], []
    missing_examples = []
    for mode, kind, oid, relative in rows:
        suffix = Path(relative).suffix.lower() or "<none>"
        top = relative.split("/", 1)[0] if "/" in relative else "<root>"
        by_extension[suffix]["tracked_entries"] += 1
        by_top_directory[top]["tracked_entries"] += 1
        total["tracked_entries"] += 1
        if kind != "blob":
            total["non_blob_entries"] += 1
            continue
        total["tracked_blobs"] += 1
        if suffix not in EXTENSIONS:
            continue
        total["eligible_tracked_text_files"] += 1
        by_extension[suffix]["eligible_text_files"] += 1
        path = root / relative
        if mode == "120000":
            total["eligible_symlinks_not_followed"] += 1
            continue
        try:
            before = path.stat()
            data = path.read_bytes()
            after = path.stat()
        except FileNotFoundError:
            total["eligible_text_missing_locally"] += 1
            by_extension[suffix]["missing_locally"] += 1
            if len(missing_examples) < 40:
                missing_examples.append(relative)
            continue
        except OSError as exc:
            errors.append({"path": relative, "error": str(exc)})
            continue
        if (before.st_size, before.st_mtime_ns) != (after.st_size, after.st_mtime_ns):
            unstable.append(relative)
        total["scanned_text_files"] += 1
        total["scanned_text_bytes"] += len(data)
        for counts in (by_extension[suffix], by_top_directory[top]):
            counts["scanned_text_files"] += 1
            counts["scanned_text_bytes"] += len(data)
        # Git's standard blob identity compares observed bytes to the pinned tree.
        worktree_oid = hashlib.sha1(b"blob " + str(len(data)).encode() + b"\0" + data).hexdigest()
        same = worktree_oid == oid
        total["matching_pinned_blobs" if same else "changed_since_pinned_blobs"] += 1
        if not same:
            changed.append({"path": relative, "pinned_blob": oid,
                            "observed_blob": worktree_oid, "observed_bytes": len(data)})
        try:
            content = data.decode("utf-8")
        except UnicodeDecodeError:
            total["files_with_utf8_replacements"] += 1
            content = data.decode("utf-8", errors="replace")
        hits = {name: len(pattern.findall(content)) for name, pattern in PATTERNS.items()}
        for name, count in hits.items():
            hit_counts[name] += count
            hit_file_counts[name] += bool(count)
        path_relevant = bool(re.search(r"hcsn|free[_-]?boundar|he[_-]?xiong|rollover", relative, re.I))
        if any(hits.values()) or path_relevant:
            relevant.append({"path": relative, "bytes": len(data),
                             "lines": content.count("\n") + int(bool(content) and not content.endswith("\n")),
                             "pinned_blob": oid, "matches_pinned_blob": same,
                             "content_hits": hits, "path_matches_topic": path_relevant})
            by_top_directory[top]["topic_relevant_files"] += 1
    head_rows = []
    raw_heads = heads_path.read_bytes()
    for line in raw_heads.decode().splitlines():
        oid, ref = line.split(None, 1)
        if ref.startswith("refs/heads/"):
            head_rows.append((oid, ref))
    main = [oid for oid, ref in head_rows if ref == "refs/heads/main"]
    notes = [
        "This inventory is not a semantic audit of every file or branch.",
        "Only tracked files with the listed text extensions and locally present bytes were scanned.",
        "Tree inventory covers the pinned main commit; remote head names were counted, not checked out or semantically reviewed.",
        "Keyword hits indicate retrieval coverage, not correctness, completion, novelty, or production readiness.",
        "Observed modifications are reported relative to pinned Git blobs and are preserved.",
        "New untracked work products are outside the pinned-tree scan; no absent blobs were fetched.",
    ]
    output.mkdir(parents=True, exist_ok=True)
    census = {"schema": "hcsn.repository_inventory.v1",
              "generated_at_utc": datetime.now(timezone.utc).isoformat(),
              "pinned_commit": pinned, "script_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
              "tree_inventory_method": "git ls-tree -rz <pinned_commit>; no --long and no blob fetch",
              "text_extensions": sorted(EXTENSIONS), "counts": dict(sorted(total.items())),
              "content_match_counts": dict(sorted(hit_counts.items())),
              "content_match_file_counts": dict(sorted(hit_file_counts.items())),
              "topic_index_file_count": len(relevant),
              "by_extension": {key: dict(value) for key, value in sorted(by_extension.items())},
              "by_top_directory": {key: dict(value) for key, value in sorted(by_top_directory.items())},
              "changed_since_pinned": changed, "missing_text_examples": missing_examples,
              "read_errors": errors, "files_changed_during_read": unstable,
              "remote_heads": {"source_filename": heads_path.name,
                               "source_sha256": hashlib.sha256(raw_heads).hexdigest(),
                               "head_count": len(head_rows),
                               "unique_names": len({ref for _, ref in head_rows}),
                               "unique_commit_ids": len({oid for oid, _ in head_rows}),
                               "main_commit_ids": main,
                               "captured_main_matches_inventory": main == [pinned],
                               "semantically_audited_all_branches": False},
              "scope_notes": notes, "elapsed_seconds": time.perf_counter() - start}
    index = {"schema": "hcsn.source_index.v1", "pinned_commit": pinned,
             "selection": "content keyword match or topic-bearing tracked text path",
             "scope_notes": notes, "file_count": len(relevant), "files": relevant}
    for name, report in (("CENSUS.json", census), ("HCSN_SOURCE_INDEX.json", index)):
        (output / name).write_text(json.dumps(report, indent=2, sort_keys=True, ensure_ascii=True) + "\n")
    return census


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--root", type=Path, default=Path(__file__).resolve().parents[2])
    parser.add_argument("--remote-heads", type=Path, required=True)
    parser.add_argument("--output", type=Path, default=Path(__file__).with_name("inventory"))
    args = parser.parse_args()
    result = inventory(args.root.resolve(), args.remote_heads, args.output)
    print(json.dumps({key: result[key] for key in ("pinned_commit", "counts",
          "content_match_file_counts", "topic_index_file_count", "remote_heads",
          "changed_since_pinned", "read_errors", "files_changed_during_read", "elapsed_seconds")},
          indent=2))
    if result["read_errors"] or result["files_changed_during_read"]:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
