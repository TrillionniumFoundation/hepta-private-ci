#!/usr/bin/env python3
"""Offline byte binding, filename grouping and bounded scope calculations.

This program does not execute scientific models, learn a predictor, authenticate
data custody, certify semantic review, or move any Git reference.
"""
import argparse
import collections
import fractions
import gzip
import hashlib
import json
import math
import os
import pathlib
import re
import subprocess

BASE = "bf0c17bac93e3cabe991dc5b399316f579554117"
REMAINDER_SHA256 = "2e47d9f106d51e4197e8b4893f21d80578e7d9213871cf5d2d91bdb08641800b"
EXPECTED_PATHS = 7867

def digest(raw):
    return hashlib.sha256(raw).hexdigest()

def save(path, obj):
    path.write_text(json.dumps(obj, ensure_ascii=False, sort_keys=True, indent=2) + "\n")

def classify(path):
    lower = path.lower()
    name = lower.rsplit("/", 1)[-1]
    if re.search(r"\.(tar|tar\.gz|tgz|zip|7z|tar\.zst|bundle|pack|rar)$", lower):
        return "historical_frozen_archive_candidates", "archive suffix; freezing and contents not inferred"
    if name in {"protocol.json", "blockers.json", "current_state.json"} or lower.endswith((".md", ".rst", ".tex", ".adoc", ".org")):
        return "theory_planning_candidates", "document suffix or explicit planning filename"
    if lower.endswith((".py", ".rs", ".hia", ".hpt", ".c", ".cc", ".cpp", ".h", ".sh", ".js", ".ts", ".toml", ".yml", ".yaml", ".smt2")):
        return "mechanism_source_candidates", "source/config/proof suffix; original versus copied/generated unresolved"
    if lower.endswith((".json", ".jsonl", ".jsonl.gz", ".csv", ".tsv", ".log", ".txt", ".out", ".err", ".npz", ".npy", ".pt", ".pth", ".safetensors", ".bin", ".elf", ".o", ".so", ".png", ".svg", ".pdf", ".gz")):
        return "generated_data_log_candidates", "data/log/binary/figure suffix; generation or actual execution not inferred"
    return "unresolved_type", "requires content-level classification"

def main():
    here = pathlib.Path(__file__).resolve().parent
    ap = argparse.ArgumentParser()
    ap.add_argument("--repo", type=pathlib.Path, required=True)
    ap.add_argument("--remaining", type=pathlib.Path, default=here.parent / "evidence/REMAINING_RESEARCH.jsonl.gz")
    ap.add_argument("--ledger", type=pathlib.Path, default=here / "SOURCE_REVIEW_LEDGER.json")
    ap.add_argument("--output", type=pathlib.Path, required=True)
    args = ap.parse_args()
    args.output.mkdir(parents=True, exist_ok=False)
    env = {**os.environ, "GIT_NO_LAZY_FETCH": "1", "GIT_TERMINAL_PROMPT": "0"}
    def git(*items):
        return subprocess.check_output(["git", "-C", str(args.repo), *items], env=env)
    raw = args.remaining.read_bytes()
    if digest(raw) != REMAINDER_SHA256:
        raise ValueError("frozen original remainder input identity changed")
    rows = [json.loads(line) for line in gzip.decompress(raw).decode().splitlines()]
    if len(rows) != EXPECTED_PATHS or len({x["path"] for x in rows}) != EXPECTED_PATHS:
        raise ValueError("invalid remainder count or duplicate path")
    ledger = json.loads(args.ledger.read_text())
    bindings = []
    keys = set()
    for entry in ledger:
        key = (entry["commit"], entry["path"])
        if key in keys:
            raise ValueError("duplicate source review entry")
        keys.add(key)
        data = git("show", entry["commit"] + ":" + entry["path"])
        oid = hashlib.sha1(b"blob " + str(len(data)).encode() + b"\0" + data).hexdigest()
        if (oid, digest(data), len(data), len(data.decode().splitlines())) != (
            entry["git_blob"], entry["sha256"], entry["bytes"], entry["lines"]
        ):
            raise ValueError("source identity mismatch: " + entry["path"])
        if entry["review_level"] == "semantic_selected_lines":
            for start, end in entry["ranges"]:
                if not 1 <= start <= end <= entry["lines"]:
                    raise ValueError("invalid declared review range")
        elif entry["review_level"] != "semantic_full_text":
            raise ValueError("unrecognized declared review level")
        bindings.append({"commit": entry["commit"], "path": entry["path"], "git_blob": oid, "sha256": digest(data), "matches": True})
    reviews = {(x["commit"], x["path"]): x for x in ledger}
    counts = collections.Counter()
    families = collections.defaultdict(collections.Counter)
    classed = []
    newly_reviewed = []
    for row in sorted(rows, key=lambda x: x["path"]):
        group, basis = classify(row["path"])
        review = reviews.get((BASE, row["path"]))
        if review is not None and review["git_blob"] != row["git_blob"]:
            raise ValueError("review does not match original remainder object")
        status = review["review_level"] if review is not None else "no_new_semantic_review_in_these_two_continuation_batches"
        if review is not None:
            newly_reviewed.append(row["path"])
        item = {**row, "commit": BASE, "classification": group, "classification_basis": basis,
                "batch2_review_level": status}
        classed.append(item)
        counts[group] += 1
        families[row["path"].split("/")[1]][group] += 1
    with (args.output / "RESEARCH_CLASSIFICATION.jsonl.gz").open("wb") as stream:
        with gzip.GzipFile(filename="", mode="wb", fileobj=stream, mtime=0) as compressed:
            for entry in classed:
                compressed.write((json.dumps(entry, ensure_ascii=False, sort_keys=True, separators=(",", ":")) + "\n").encode())
    labels = sorted(counts)
    table = ["family\tall_paths\t" + "\t".join(labels)]
    for family, numbers in sorted(families.items()):
        table.append(family + "\t" + str(sum(numbers.values())) + "\t" + "\t".join(str(numbers[x]) for x in labels))
    (args.output / "FAMILY_CLASSIFICATION.tsv").write_text("\n".join(table) + "\n")
    summary = {
        "schema": "hepta.repository-semantic-batch2.v1",
        "snapshot": BASE,
        "input_sha256": REMAINDER_SHA256,
        "input_paths": len(rows),
        "input_unique_git_blobs": len({x["git_blob"] for x in rows}),
        "candidate_classification_counts": dict(counts),
        "families": len(families),
        "declared_semantic_review_records": len(ledger),
        "review_levels": dict(collections.Counter(x["review_level"] for x in ledger)),
        "new_research_reviews_within_original_remainder": newly_reviewed,
        "original_remainder_after_this_batch": len(rows) - len(newly_reviewed),
        "scope": "Filename/type grouping only. Source/config/SMT extensions do not establish original mechanism code. Archive extensions do not establish freezing. Human review levels are declared, not machine-certified.",
        "new_scientific_runs": 0, "git_refs_moved": False,
    }
    save(args.output / "CLASSIFICATION_SUMMARY.json", summary)
    save(args.output / "SOURCE_BINDING_VERIFICATION.json", {
        "scope": "Exact source-byte identities and declared range bounds only; not a proof of semantics, model execution or authority",
        "bindings": bindings,
    })
    # Literal-symbol use inventory helps locate consumers; it is not proof that
    # every equivalent mechanism or dynamically generated caller is absent.
    pattern = "LearningIteration|learning_iteration|IterationLedgerV1"
    result = subprocess.run(["git", "-C", str(args.repo), "grep", "-n", "-I", "-E", pattern, BASE, "--", "codex-rs"], capture_output=True, text=True, env=env)
    if result.returncode not in (0, 1):
        raise RuntimeError("fixed source use-site query failed")
    outside = [line for line in result.stdout.splitlines() if ":codex-rs/hepta-learning-artifacts/" not in line]
    save(args.output / "COORDINATOR_USE_SITES.json", {
        "commit": BASE, "pattern": pattern, "scope": "codex-rs outside hepta-learning-artifacts; literal symbol screening only",
        "matches": outside, "exit_code_before_scope_filter": result.returncode,
    })
    # Two deliberately tiny mathematical diagnostics, not Rust or HIA execution.
    Q = 1 << 24
    values = {"baseline": 0, "child_a": 0, "child_b": -8 * Q, "retained": -Q, "resource_delta": 8 * Q}
    numeric_filter_pass = all(-8 * Q <= x <= 8 * Q for x in values.values()) and not (values["child_a"] < values["baseline"] and values["child_b"] < values["baseline"]) and values["retained"] >= -Q
    equal_mix_gross = fractions.Fraction(values["child_a"] + values["child_b"], 2 * Q)
    net_if_resource_is_cost = equal_mix_gross - fractions.Fraction(values["resource_delta"], Q)
    if not numeric_filter_pass or net_if_resource_is_cost >= 0:
        raise AssertionError("split prefilter diagnostic changed")
    W = ((0, 1), (1, 0))
    state = (1, 0)
    original = tuple(sum(W[i][j] * state[j] for j in range(2)) for i in range(2))
    disconnected = (W[0][0] * state[0], W[1][1] * state[1])
    if original == disconnected:
        raise AssertionError("partition is not itself functional equivalence")
    save(args.output / "BOUNDED_SCOPE_CHECKS.json", {
        "scope": "Exact integer/rational arithmetic and one displayed floating radius. No Rust, HIA, learned model, production integration or new task evaluation.",
        "split_numeric_prefilter": {"input_q24": values, "numeric_conditions_pass": numeric_filter_pass, "equal_mix_gross_in_units": str(equal_mix_gross), "net_with_illustrative_one_to_one_cost": str(net_if_resource_is_cost), "meaning": "Permissive proposal prefilter does not certify joint utility. Digests and independent adoption remain separate. Equal mixture and cost conversion are explicit illustrative assumptions, not Hepta's unspecified deployment objective."},
        "state_partition": {"matrix": W, "state": state, "original_next": original, "partition_without_cross_edges_next": disconnected, "meaning": "Copying state coordinates alone does not prove preservation of dynamics; this is not a claim that Hepta actually deletes these edges."},
        "memory_lab_bound": {"roots": 200, "arms_times_windows": 21, "family_alpha": 0.05, "single_interval_radius": math.sqrt(math.log(2 * 21 / .05) / (2 * 200)), "equal_sample_nonoverlap_minimum_gap_away_from_clipping": 2 * math.sqrt(math.log(2 * 21 / .05) / (2 * 200)), "meaning": "A minimum root count is not a power guarantee. Requires bounded independent source-root outcomes and frozen arms/windows."},
    })
    print(json.dumps({"verified_sources": len(bindings), "classified_paths": len(rows), "new_research_full_text": len(newly_reviewed), "remaining": summary["original_remainder_after_this_batch"], "new_scientific_runs": 0}, sort_keys=True))

if __name__ == "__main__":
    main()
