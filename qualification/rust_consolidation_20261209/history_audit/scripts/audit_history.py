#!/usr/bin/env python3
"""Read-only Git graph audit; no remote mutations or working-tree changes.

All frozen heads are traversed with ^classificationBase, so multiple merge bases
do not truncate exclusive history. For non-merge commits every changed HIA path
is protected, including deletions and rename sources (--no-renames). For merges,
an edge delta whose postimage equals the frozen baseline is an import/return to
shared baseline, not fresh HIA work; differing postimages are protected. Parent
evidence propagates regardless of a later revert. Named HIA heads are protected
and taint ordinary descendants only when the HIA head is outside the baseline.
Previously frozen HIA exclusions are retained conservatively.
"""

import argparse
import collections
import concurrent.futures
import datetime
import gzip
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import time


BASE = "494689d10dde0883f9140b9ed6c42f1c97833fac"
ZERO = "0" * 40
SHA_RE = re.compile(rb"[0-9a-f]{40}")


def write_json(path, value):
    temporary = path.with_suffix(path.suffix + ".tmp")
    temporary.write_text(json.dumps(value, ensure_ascii=True, indent=2) + "\n")
    temporary.replace(path)


def nul_tokens(stream):
    pending = b""
    while chunk := stream.read(1024 * 1024):
        pieces = (pending + chunk).split(b"\0")
        pending = pieces.pop()
        yield from pieces
    if pending:
        raise RuntimeError("Unterminated Git NUL stream")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--repo", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--snapshot", type=Path, required=True)
    parser.add_argument("--previous", type=Path)
    parser.add_argument("--candidate", required=True)
    args = parser.parse_args()
    args.out.mkdir(parents=True, exist_ok=True)
    started = time.monotonic()
    env = {**os.environ, "GIT_OPTIONAL_LOCKS": "0", "GIT_NO_LAZY_FETCH": "1"}

    def git(*argv, input_data=None):
        return subprocess.run(
            ["git", "-C", str(args.repo), *argv], input=input_data,
            capture_output=True, check=True, env=env,
        ).stdout

    snapshot = args.snapshot.read_bytes()
    rows = []
    for line in snapshot.decode().splitlines():
        sha, ref = line.split("\t")
        if not ref.startswith("refs/heads/") or not re.fullmatch(r"[0-9a-f]{40}", sha):
            raise ValueError("Invalid frozen head")
        rows.append({"name": ref[len("refs/heads/"):], "sha": sha})
    if len({row["name"] for row in rows}) != len(rows):
        raise ValueError("Duplicate branch name")
    previous_rows = json.loads(args.previous.read_text()) if args.previous else []
    previous_by_sha = {row["sha"]: row for row in previous_rows}
    previous_excluded = {
        row["name"]: row for row in previous_rows
        if row["classification"].startswith("protect_hia")
    }
    prior_base = next((row["sha"] for row in previous_rows if row["name"] == "main"), BASE)
    if prior_base != BASE:
        raise ValueError("Previous snapshot uses different classification base")
    tips = sorted({row["sha"] for row in rows} | {args.candidate})
    graph_input = ("\n".join(tips) + "\n^" + BASE + "\n").encode()
    graph = git("rev-list", "--topo-order", "--reverse", "--parents", "--stdin", input_data=graph_input)
    with gzip.open(args.out / "exclusive-graph.txt.gz", "wb") as stream:
        stream.write(graph)
    nodes = {}
    ordered = []
    for line in graph.decode().splitlines():
        sha, *parents = line.split()
        ordered.append(sha)
        nodes[sha] = {"parents": parents, "edge_file_events": 0}
    commits_path = args.out / "exclusive-commits.txt"
    commits_path.write_text("\n".join(ordered) + "\n")
    baseline = {}
    for entry in git("ls-tree", "-r", "-z", BASE).split(b"\0"):
        if not entry:
            continue
        metadata, path = entry.split(b"\t", 1)
        mode, kind, sha = metadata.decode().split()
        if b"hia" in path.lower():
            baseline[path] = (mode, sha)
    print(json.dumps({"phase": "graph", "heads": len(rows), "exclusive_commits": len(nodes),
                      "baseline_hia_paths": len(baseline)}), flush=True)

    event_count = 0
    hia_count = 0
    baseline_merge_imports = 0
    stderr_path = args.out / "diff-tree.stderr"
    with commits_path.open("rb") as stdin, stderr_path.open("wb") as stderr, gzip.open(
        args.out / "hia-path-events.jsonl.gz", "wt", encoding="utf-8"
    ) as hia_stream:
        process = subprocess.Popen(
            ["git", "-C", str(args.repo), "diff-tree", "--root", "-r", "-m", "--raw",
             "-z", "--no-renames", "--no-abbrev", "--stdin"],
            stdin=stdin, stdout=subprocess.PIPE, stderr=stderr, env=env,
        )
        tokens = iter(nul_tokens(process.stdout))
        current = None
        seen = set()
        for token in tokens:
            header = token.strip(b"\n")
            if SHA_RE.fullmatch(header):
                current = header.decode()
                if current not in nodes:
                    raise RuntimeError("Unexpected commit in Git output")
                seen.add(current)
                continue
            if not token.startswith(b":") or current is None:
                raise RuntimeError(f"Unexpected raw-diff token: {token[:100]!r}")
            oldmode, newmode, oldsha, newsha, status = token[1:].decode().split()
            if status[0] in "RC":
                raise RuntimeError("Rename detection was not disabled")
            path_bytes = next(tokens)
            path = path_bytes.decode("utf-8", errors="surrogateescape")
            node = nodes[current]
            node["edge_file_events"] += 1
            event_count += 1
            if path.endswith(".rs") or path.rsplit("/", 1)[-1] in ("Cargo.toml", "Cargo.lock"):
                node.setdefault("own_rust", {"commit": current, "path": path, "status": status})
            if b"hia" not in path_bytes.lower():
                continue
            event = {"commit": current, "path": path, "status": status,
                     "old_mode": oldmode, "new_mode": newmode,
                     "old_blob": oldsha, "new_blob": newsha}
            shared_baseline = (
                len(node["parents"]) > 1
                and (newmode, newsha) == baseline.get(path_bytes, ("000000", ZERO))
            )
            event["shared_baseline_merge_postimage"] = shared_baseline
            hia_stream.write(json.dumps(event, ensure_ascii=True) + "\n")
            hia_count += 1
            if shared_baseline:
                baseline_merge_imports += 1
            else:
                node.setdefault("own_hia", event)
            if hia_count % 20000 == 0:
                print(json.dumps({"phase": "diff", "commits_seen": len(seen),
                                  "file_events": event_count, "hia_events": hia_count}), flush=True)
        if process.wait() != 0:
            raise RuntimeError(stderr_path.read_text())

    with gzip.open(args.out / "direct-commit-evidence.jsonl.gz", "wt", encoding="utf-8") as stream:
        for sha in ordered:
            stream.write(json.dumps({"sha": sha, **nodes[sha]}, ensure_ascii=True) + "\n")
    write_json(args.out / "direct-evidence-checkpoint.json", {
        "classificationBase": BASE,
        "graph_sha256": hashlib.sha256(graph).hexdigest(),
        "script_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        "edge_file_event_count": event_count, "hia_edge_event_count": hia_count,
        "shared_baseline_hia_merge_events": baseline_merge_imports,
        "evidence_sha256": hashlib.sha256((args.out / "direct-commit-evidence.jsonl.gz").read_bytes()).hexdigest(),
    })
    print(json.dumps({"phase": "path_scan_complete", "file_events": event_count,
                      "hia_events": hia_count}), flush=True)

    hia_names = collections.defaultdict(list)
    for row in rows:
        if "hia" in row["name"].lower() and row["sha"] in nodes:
            hia_names[row["sha"]].append(row["name"])
    for sha in ordered:
        node = nodes[sha]
        if "own_hia" in node:
            node["hia"] = node["own_hia"]
        if "own_rust" in node:
            node["rust"] = node["own_rust"]
        if sha in hia_names:
            node["hia_named_ancestor"] = {"sha": sha, "names": sorted(hia_names[sha])}
        for parent in node["parents"]:
            ancestor = nodes.get(parent, {})
            for key in ("hia", "rust", "hia_named_ancestor"):
                if key in ancestor:
                    node.setdefault(key, ancestor[key])

    reachable = set(git("rev-list", args.candidate).decode().splitlines())
    bases_by_sha = {}
    missing = []
    for sha in tips:
        prior = previous_by_sha.get(sha, {}).get("delta", {})
        if "bases" in prior:
            bases_by_sha[sha] = prior["bases"]
        elif sha not in nodes:
            bases_by_sha[sha] = [sha]
        else:
            missing.append(sha)
    def merge_bases(sha):
        try:
            return sha, git("merge-base", "--all", BASE, sha).decode().splitlines()
        except subprocess.CalledProcessError as error:
            if error.returncode == 1 and not error.stdout and not error.stderr:
                return sha, []
            raise
    with concurrent.futures.ThreadPoolExecutor(max_workers=4) as pool:
        bases_by_sha.update(pool.map(merge_bases, missing))

    for row in rows:
        sha = row["sha"]
        node = nodes.get(sha, {})
        row["in_candidate"] = sha in reachable
        row["in_classification_base"] = sha not in nodes
        row["merge_bases"] = bases_by_sha[sha]
        row["rust_history"] = "rust" in node
        if "rust" in node:
            row["rust_witness"] = node["rust"]
        reasons = []
        if "hia" in row["name"].lower():
            reasons.append("hia_name")
        if row["name"] in previous_excluded:
            reasons.append("previous_frozen_hia_exclusion")
            old = previous_excluded[row["name"]]
            row["previous_excluded_sha"] = old["sha"]
        if "hia" in node:
            reasons.append("exclusive_hia_path_history")
            row["hia_witness"] = node["hia"]
        if "hia_named_ancestor" in node:
            reasons.append("exclusive_hia_named_head_ancestor")
            row["hia_named_ancestor"] = node["hia_named_ancestor"]
        row["exclusion_reasons"] = reasons
        row["classification"] = (
            "keep_main" if row["name"] == "main" else
            "protected_hia" if reasons else
            "review_unrelated_history" if not row["merge_bases"] else
            "ordinary_rust_history" if row["rust_history"] else
            "already_in_classification_base" if row["in_classification_base"] else
            "ordinary_other_history"
        )

    eligible = collections.defaultdict(list)
    for row in rows:
        if row["classification"] == "ordinary_rust_history" and not row["in_candidate"]:
            eligible[row["sha"]].append(row["name"])
    bit_index = {sha: index for index, sha in enumerate(eligible)}
    bits = {}
    for sha in ordered:
        value = 0
        for parent in nodes[sha]["parents"]:
            value |= bits.get(parent, 0)
        if sha in bit_index:
            value |= 1 << bit_index[sha]
        bits[sha] = value
    weights = [len(eligible[sha]) for sha in bit_index]
    def weighted(value):
        total = 0
        while value:
            low = value & -value
            total += weights[low.bit_length() - 1]
            value ^= low
        return total
    ranking = sorted(({
        "sha": sha, "names": names, "uncovered_unique_tips": bits[sha].bit_count(),
        "uncovered_branch_refs": weighted(bits[sha]), "merge_bases": bases_by_sha[sha],
    } for sha, names in eligible.items()),
        key=lambda row: (-row["uncovered_branch_refs"], -row["uncovered_unique_tips"], row["sha"]))
    excluded = {row["name"]: row["sha"] for row in rows if row["exclusion_reasons"]}
    counts = collections.Counter(row["classification"] for row in rows)
    summary = {
        "schema": "hepta.branch-history-audit.v1", "repository": "TrillionniumFoundation/hepta-private-ci",
        "classificationBase": BASE, "candidate": args.candidate,
        "created_at_utc": datetime.datetime.now(datetime.timezone.utc).isoformat(),
        "snapshot_sha256": hashlib.sha256(snapshot).hexdigest(),
        "script_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        "head_count": len(rows), "unique_head_count": len({row["sha"] for row in rows}),
        "exclusive_commit_count": len(nodes), "edge_file_event_count": event_count,
        "hia_edge_event_count": hia_count, "shared_baseline_hia_merge_events": baseline_merge_imports,
        "classification_counts": dict(counts), "excluded_branch_count": len(excluded),
        "candidate_reachable_refs": sum(row["in_candidate"] for row in rows),
        "candidate_newly_reachable_refs_since_base": sum(row["in_candidate"] and not row["in_classification_base"] for row in rows),
        "candidate_history_witness": {key: nodes.get(args.candidate, {}).get(key) for key in ("hia", "hia_named_ancestor")},
        "multiple_merge_base_refs": sum(len(row["merge_bases"]) > 1 for row in rows),
        "ordinary_uncovered_rust_refs": sum(len(names) for names in eligible.values()),
        "elapsed_seconds": round(time.monotonic() - started, 3),
        "limits": ["Ancestry is not semantic source coverage", "Branch-name history before this frozen snapshot is unavailable",
                   "HIA path matching is conservative case-insensitive substring matching",
                   "Merge HIA edge postimages identical to classificationBase are shared baseline, while parent evidence persists"],
    }
    write_json(args.out / "history-audit-summary.json", summary)
    write_json(args.out / "history-branch-classification.json", rows)
    write_json(args.out / "history-excluded-branches.json", {
        "schema": "hepta.hia-exclusions.v1", "classificationBase": BASE,
        "snapshot_sha256": summary["snapshot_sha256"], "excludedBranches": excluded,
    })
    write_json(args.out / "ordinary-rust-coverage-ranking.json", ranking)
    write_json(args.out / "candidate-reachable-branches.json", [row for row in rows if row["in_candidate"]])
    print(json.dumps(summary), flush=True)
    print(json.dumps({"top_candidates": ranking[:15]}), flush=True)


if __name__ == "__main__":
    main()
