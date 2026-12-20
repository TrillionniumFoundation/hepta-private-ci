#!/usr/bin/env python3
"""Batch16 metadata verifier. Reads source bytes as data; never imports project code."""
import copy
import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent
AUDIT = ROOT.parent
COMMIT = "9b849ab60cb26677831b3fcac409317093e9585e"
TREE = "87bc796d1993c52fb13ebd1a45edd7b0cc446af2"
PRIOR_BLOB = "f8560a87ce9420bbf382b88f7c98e8ec5554af25"
TREE_BLOB = "dd2065c4d76fe919e0f649046336ae1fd76b380a"
SELECTION_BLOB = "6b395e73b01c085fb633f64130fee98a23c443ab"
ROOT_REVIEW_BLOB = "6915fa6a6dde4d118dc0671a8e3eed7855465d2d"
checks = 0

def need(ok, label):
    global checks
    checks += 1
    if not ok:
        raise ValueError(label)

def digest(data):
    return hashlib.sha256(data).hexdigest()

def blob(data):
    return hashlib.sha1(b"blob " + str(len(data)).encode("ascii") + b"\0" + data).hexdigest()

def read_json(path, expected_blob=None):
    data = path.read_bytes()
    if expected_blob is not None:
        need(blob(data) == expected_blob, "immutable JSON identity: " + str(path))
    return json.loads(data)

def put(name, value):
    (ROOT / name).write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

prior = read_json(AUDIT / "batch_15_memory_owner_h7_runtime_9b849" / "CURRENT_COVERAGE.json", PRIOR_BLOB)
tree = read_json(AUDIT / "batch_08_objective_artifact_plasticity_9b849" / "RECOVERY_INPUTS" / "FULL_TREE_9B849.json", TREE_BLOB)
need(tree["complete"] is True and tree["commit"] == COMMIT and tree["root_tree"] == TREE, "complete fixed tree")
blobs = {row["path"]: row for row in tree["entries"] if row["type"] == "blob"}
need(len(blobs) == 12636, "fixed tree file count")
selection = read_json(ROOT / "SELECTION.json", SELECTION_BLOB)
ids = read_json(ROOT / "SOURCE_IDENTITIES.json")
segments = read_json(ROOT / "READ_SEGMENTS.json")
notes = read_json(ROOT / "SOURCE_READ_NOTES.json")
rejected = read_json(ROOT / "REJECTED_READ_SEGMENTS.json")
fetches = read_json(ROOT / "SOURCE_FETCH_PROOF.json")
parent = read_json(ROOT / "PARENT_REVIEW_PRIOR_COVERAGE.json")
findings = read_json(ROOT / "CROSS_CHAIN_FINDINGS.json")
need(parent["previous_coverage"] == 743 and parent["root_review_git_blob"] == ROOT_REVIEW_BLOB, "ROOT accepted baseline")
need(parent["exit_code"] == 0 and parent["checks"] == 846, "baseline normal metadata review")
need(prior["source_commit"] == COMMIT and prior["source_tree"] == TREE, "prior source version")
need(prior["current_reviewed_path_count"] == 743, "prior coverage count")
previous = prior["current_reviewed_files"]
previous_by_path = {f["path"]: f for f in previous}
need(len(previous_by_path) == len(previous) == 743, "unique inherited paths")
for path, f in previous_by_path.items():
    need(path in blobs and f["git_blob"] == blobs[path]["sha"], "inherited same blob: " + path)
    need(f["bytes"] == blobs[path]["size"], "inherited bytes: " + path)
need(ids["source_commit"] == COMMIT and ids["source_tree"] == TREE, "new source version")
need(ids["semantic_read_complete"] and len(ids["files"]) == 50, "50 complete sources")
need(len(segments) == 123 and len(notes) == 50 and len(rejected) == 1, "read evidence cardinality")
accepted_ids = {s["id"] for s in segments}
need(len(accepted_ids) == 123, "unique accepted segment IDs")
need({s["id"] for s in rejected} == {"b16r040"}, "one fixed rejected display")
for s in rejected:
    need(s["id"] not in accepted_ids and s["read_credit"] == 0, "rejected segment has no credit")
    need(not s["display_complete"] and not s["model_read_complete"], "rejected remains incomplete")
selected = {f["path"]: f for f in selection["files"]}
fetched = {f["path"]: f for f in fetches["files"]}
notes_by_path = {n["path"]: n for n in notes}
need(len(selected) == len(fetched) == len(notes_by_path) == 50, "selection/fetch/notes exact cardinality")
new_rows = []
raw = []
classes = {"other_data_or_unclassified": 0, "test_or_test_support_source": 0, "documentation_or_license": 0}
for f in ids["files"]:
    path = f["path"]
    need(path not in previous_by_path, "new path has no previous credit: " + path)
    need(path in selected and path in blobs and path in fetched and path in notes_by_path, "new path membership: " + path)
    need(f["git_blob"] == selected[path]["git_blob"] == blobs[path]["sha"], "new source Git identity: " + path)
    data = (ROOT / "sources" / path).read_bytes()
    need(len(data) == f["bytes"] == selected[path]["bytes"] == blobs[path]["size"], "new source byte count: " + path)
    need(digest(data) == f["sha256"] and blob(data) == f["git_blob"], "new source full byte hashes: " + path)
    need(len(data.decode("utf-8").splitlines()) == f["lines"], "new source line count: " + path)
    need(f["normal_full_git_fetch"] and f["local_exact"] and f["semantic_read_complete"] and f["read_credit"] == 1, "source read flags: " + path)
    fp = fetched[path]
    need(fp["normal_tool_result"] and fp["structured_full_content_equal_to_materialized_source"], "normal complete fetch: " + path)
    need(fp["git_blob"] == f["git_blob"] and fp["bytes"] == f["bytes"] and fp["sha256"] == f["sha256"], "fetch identity: " + path)
    runs = sorted([s for s in segments if s["path"] == path], key=lambda s: s["start_line"])
    cursor = 1
    for s in runs:
        need(s["start_line"] == cursor and cursor <= s["end_line"] <= f["lines"], "exact contiguous visible range: " + s["id"])
        need(s["display_complete"] and s["model_read_complete"], "complete visible semantic read: " + s["id"])
        need(s["git_blob"] == f["git_blob"] and s["total_file_lines"] == f["lines"] and s["source_bytes"] == f["bytes"], "segment source identity: " + s["id"])
        cursor = s["end_line"] + 1
    need(cursor == f["lines"] + 1, "complete source 1..EOF: " + path)
    note = notes_by_path[path]
    need(bool(note["finding"]) and bool(note["references"]), "substantive source note: " + path)
    if path.endswith(".sql"):
        cls = "other_data_or_unclassified"
    elif path.endswith(".md"):
        cls = "documentation_or_license"
    else:
        need(path.endswith(".rs") and ("tests" in Path(path).stem or "test_support" in Path(path).stem), "fixed Rust tests/support taxonomy: " + path)
        cls = "test_or_test_support_source"
    need(path.startswith("codex-rs/hepta-memory/"), "one exact crate source scope")
    classes[cls] += 1
    new_rows.append({"path": path, "bytes": f["bytes"], "sha256": f["sha256"], "git_blob": f["git_blob"],
        "lines": f["lines"], "class": cls, "hepta": True, "scope": "full_source_semantic_read_batch16_fixed_9b849",
        "read_ids": [s["id"] for s in runs], "read_ranges": [[s["start_line"], s["end_line"]] for s in runs],
        "semantic_note": note["finding"], "references": note["references"], "local_exact": True, "normal_full_git_fetch": True})
    raw.append({"file": "sources/" + path, "repo_source_path": path, "bytes": f["bytes"], "sha256": f["sha256"],
        "git_blob": f["git_blob"], "normal_full_fetch": True, "full_content_equal": True,
        "proof": "SOURCE_FETCH_PROOF.json + local complete byte/hash verification"})
need(sum(f["bytes"] for f in new_rows) == 696936 and sum(f["lines"] for f in new_rows) == 19424, "exact source byte/line totals")
need(classes == {"other_data_or_unclassified": 16, "test_or_test_support_source": 33, "documentation_or_license": 1}, "inherited fixed taxonomy")
need({f["id"] for f in findings} == {"F16-01", "F16-02"}, "two substantive cross-chain findings")
all_by_path = {**previous_by_path, **{f["path"]: f for f in new_rows}}
for finding in findings:
    need(finding["source_commit"] == COMMIT, "finding fixed version")
    for ref in finding["references"]:
        f = all_by_path[ref["path"]]
        need(ref["git_blob"] == f["git_blob"], "cross-chain original blob: " + ref["path"])
        for start, end in ref["ranges"]:
            need(1 <= start <= end <= f["lines"], "cross-chain line bounds: " + ref["path"])
all_rows = sorted(previous + new_rows, key=lambda f: f["path"])
need(len(all_by_path) == len(all_rows) == 793, "candidate cumulative unique paths")
remaining = copy.deepcopy(prior["remaining_repository_class_counts"])
hepta = copy.deepcopy(prior["remaining_hepta_class_counts"])
directories = copy.deepcopy(prior["hepta_directory_counts"])
for cls, number in classes.items():
    remaining[cls] -= number
    hepta[cls] -= number
    d = directories["codex-rs/hepta-memory"]["unread"]
    d[cls] -= number
    need(d[cls] >= 0 and remaining[cls] >= 0 and hepta[cls] >= 0, "nonnegative category: " + cls)
    if not d[cls]:
        del d[cls]
need(sum(remaining.values()) == 12636 - 793, "remaining fixed tree cardinality")
need(hepta["implementation_candidate"] == 412 and hepta["test_or_test_support_source"] == 526, "remaining Hepta implementation/tests")
coverage = {"schema": "hepta-fixed-tree-semantic-coverage-batch16-v1", "source_commit": COMMIT, "source_tree": TREE,
    "prior_coverage_git_blob": PRIOR_BLOB, "same_blob_inherited_count": 743, "prior_root_review_git_blob": ROOT_REVIEW_BLOB,
    "new_full_read_count": 50, "new_full_lines": 19424, "new_full_bytes": 696936,
    "new_class_counts": classes, "new_hepta_class_counts": classes, "new_full_read_files": new_rows,
    "current_reviewed_path_count": 793, "current_reviewed_files": all_rows, "root_formally_accepted_at_delivery": 743,
    "new_50_root_review_pending": True, "remaining_repository_class_counts": remaining, "remaining_hepta_class_counts": hepta,
    "hepta_directory_counts": directories,
    "scope": "743 ROOT-accepted paths retained with identical blobs; 50 new full reads have 123 complete visible segments and one rejected zero-credit display. Candidate cumulative793 awaits ROOT review. Original taxonomy is retained, including16 SQL in other_data_or_unclassified. No whole-repository completion claim.",
    "repository_code_executed": False, "tests_executed": False, "ref_updated": False}
put("CURRENT_COVERAGE.json", coverage)
done = set(all_by_path)
prefixes = ("codex-rs/hepta-learning-ledger/src/", "codex-rs/hepta-compact-engine/src/", "codex-rs/hepta-memory-federation/src/")
next_files = [f for p, f in blobs.items() if p not in done and p.startswith(prefixes) and p.endswith(".rs") and "tests" not in Path(p).stem and "test_support" not in Path(p).stem]
need(len(next_files) == 38, "next38 implementation sources")
extra_paths = [
    "codex-rs/hepta-cognitive-types/src/lane_c.rs",
    "codex-rs/hepta-learning-ledger/src/checkpoint_tests.rs",
    "codex-rs/hepta-learning-ledger/src/dataset_ledger_binding_tests.rs",
    "codex-rs/hepta-learning-ledger/src/production_tests.rs",
    "codex-rs/hepta-learning-ledger/src/production_growth_tests.rs",
    "codex-rs/hepta-learning-ledger/src/run_start_tests.rs",
    "codex-rs/hepta-learning-ledger/src/retrieval_assignment_tests.rs",
    "codex-rs/hepta-learning-ledger/src/ledger_tests.rs",
    "codex-rs/hepta-learning-ledger/src/durable_tests.rs",
    "codex-rs/hepta-memory-federation/src/lib_tests.rs",
    "codex-rs/hepta-memory-federation/src/v2_tests.rs",
    "codex-rs/hepta-cognitive-types/src/lane_c_tests.rs",
]
for path in extra_paths:
    need(path in blobs and path not in done, "extra next scope path is fixed and unread: " + path)
    next_files.append(blobs[path])
need(len(next_files) == len({f["path"] for f in next_files}) == 50, "next fixed50 unique unread files")
priority = [
    "codex-rs/hepta-learning-ledger/src/production.rs",
    "codex-rs/hepta-learning-ledger/src/ledger.rs",
    "codex-rs/hepta-learning-ledger/src/checkpoint.rs",
    "codex-rs/hepta-learning-ledger/src/run_start.rs",
    "codex-rs/hepta-learning-ledger/src/protocol.rs",
    "codex-rs/hepta-memory-federation/src/lib.rs",
    "codex-rs/hepta-memory-federation/src/v2.rs",
    "codex-rs/hepta-cognitive-types/src/lane_c.rs",
    "codex-rs/hepta-compact-engine/src/lib.rs",
]
order = {p: i for i, p in enumerate(priority)}
next_files.sort(key=lambda f: (order.get(f["path"], 100), f["path"]))
put("NEXT_SCOPE_PLAN.json", {"schema": "hepta-static-next-batch17-selection-v1", "source_commit": COMMIT, "source_tree": TREE,
    "status": "FROZEN_SELECTION_ONLY_ZERO_SEMANTIC_CREDIT", "previous_paths_after_batch16_candidate": 793,
    "previous_paths_formally_root_accepted": 743, "batch16_root_review_pending": True,
    "file_count": 50, "total_bytes": sum(f["size"] for f in next_files),
    "priorities": ["Actual learning-ledger production/checkpoint/dataset/run-start consumers",
                   "Memory federation and Compact engine normal lifecycle contracts",
                   "Lane-C source and narrow corresponding test contracts"],
    "source_semantics_unread": True,
    "files": [{"path": f["path"], "git_blob": f["sha"], "bytes": f["size"], "read_credit": 0} for f in next_files],
    "execution_forbidden": ["project source", "tests", "AST/import", "H/science", "Git ref"]})
put("RAW_SOURCE_REFERENCES.json", {"schema": "hepta-batch16-raw-source-references-v1", "count": 50, "total_bytes": 696936,
    "files": raw, "note": "Original immutable Git blobs with normal full-fetch and exact local bytes. They need no duplicate blob creation."})
validation = {"schema": "hepta-static-batch16-metadata-validation-v1", "status": "PASS", "checks": checks,
    "source_commit": COMMIT, "source_tree": TREE, "inherited_exact_paths": 743, "new_source_paths": 50,
    "candidate_cumulative_paths": 793, "root_review_of_new_50_pending": True, "source_bytes": 696936, "source_lines": 19424,
    "complete_read_segments": 123, "rejected_zero_credit_segments": 1, "cross_chain_findings": 2,
    "new_class_counts": classes, "next_unread_paths": len(next_files), "next_unread_bytes": sum(f["size"] for f in next_files),
    "patch_written": False, "patch_applied": False, "repository_imports": False, "AST_or_compilation": False,
    "project_tests": False, "science_or_H": False, "Git_ref": False,
    "scope": "Metadata and complete byte verification only; no Rust/build/model/science/deployment success inferred."}
put("METADATA_VALIDATION.json", validation)
print(json.dumps(validation, ensure_ascii=False))
