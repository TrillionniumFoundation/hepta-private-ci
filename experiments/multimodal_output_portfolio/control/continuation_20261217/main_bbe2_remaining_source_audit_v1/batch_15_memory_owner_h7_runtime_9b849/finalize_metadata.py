#!/usr/bin/env python3
"""Pure metadata verifier/merger for Batch15. Never imports or executes project sources."""
import copy
import difflib
import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent
AUDIT = ROOT.parent
COMMIT = "9b849ab60cb26677831b3fcac409317093e9585e"
TREE = "87bc796d1993c52fb13ebd1a45edd7b0cc446af2"
PRIOR_BLOB = "91109490259367ae454f6370f2f5554f75e09038"
TREE_BLOB = "dd2065c4d76fe919e0f649046336ae1fd76b380a"
SELECTION_BLOB = "8cd0d0f8b7b7cf613b037ad0e0a9c5fe2ed615fc"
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

prior = read_json(AUDIT / "batch_14_features_appserver_cognitive_9b849" / "CURRENT_COVERAGE.json", PRIOR_BLOB)
tree_path = AUDIT / "batch_08_objective_artifact_plasticity_9b849" / "RECOVERY_INPUTS" / "FULL_TREE_9B849.json"
tree = read_json(tree_path, TREE_BLOB)
need(tree["complete"] is True, "tree must be complete")
need(tree["commit"] == COMMIT and tree["root_tree"] == TREE, "tree version")
blobs = {row["path"]: row for row in tree["entries"] if row["type"] == "blob"}
need(len(blobs) == 12636, "fixed full tree blob count")
selection = read_json(ROOT / "SELECTION.json", SELECTION_BLOB)
ids = read_json(ROOT / "SOURCE_IDENTITIES.json")
segments = read_json(ROOT / "READ_SEGMENTS.json")
notes = read_json(ROOT / "SOURCE_READ_NOTES.json")
rejected = read_json(ROOT / "REJECTED_READ_SEGMENTS.json")
fetches = read_json(ROOT / "SOURCE_FETCH_PROOF.json")
parent = read_json(ROOT / "PARENT_REVIEW_PRIOR_COVERAGE.json")
need(parent["previous_coverage"] == 693, "ROOT accepted prior coverage")
need(parent["root_review_git_blob"] == "8f04293cc36ee0c528d64a1e891d69ca924bb310", "ROOT prior review pin")
need(prior["source_commit"] == COMMIT and prior["source_tree"] == TREE, "prior version")
need(prior["current_reviewed_path_count"] == 693, "prior path count")
previous = prior["current_reviewed_files"]
previous_by_path = {f["path"]: f for f in previous}
need(len(previous_by_path) == len(previous) == 693, "prior unique paths")
for path, row in previous_by_path.items():
    need(path in blobs and row["git_blob"] == blobs[path]["sha"], "prior same blob: " + path)
    need(row["bytes"] == blobs[path]["size"], "prior bytes: " + path)
need(ids["source_commit"] == COMMIT and ids["source_tree"] == TREE, "new source version")
need(len(ids["files"]) == 50 and ids["semantic_read_complete"], "50 fully read sources")
need(len(segments) == 192 and len(notes) == 50 and len(rejected) == 3, "read evidence counts")
need(len({s["id"] for s in segments}) == len(segments), "unique accepted segment IDs")
need(len({s["path"] for s in notes}) == 50, "unique source notes")
accepted_ids = {s["id"] for s in segments}
for item in rejected:
    need(item["id"] not in accepted_ids, "rejected segment not accepted")
    need(item["model_read_complete"] is False and item["display_complete"] is False, "rejected zero credit")
selected = {f["path"]: f for f in selection["files"]}
fetched = {f["path"]: f for f in fetches["files"]}
notes_by_path = {n["path"]: n for n in notes}
need(len(selected) == len(fetched) == 50, "selection and normal fetch cardinality")
new_rows = []
raw = []
classes = {"implementation_candidate": 0, "test_or_test_support_source": 0}
for f in ids["files"]:
    path = f["path"]
    need(path not in previous_by_path, "new path not previously credited: " + path)
    need(path in selected and path in blobs and path in fetched, "source indexed: " + path)
    need(f["git_blob"] == blobs[path]["sha"] == selected[path]["git_blob"], "new exact tree/selection blob: " + path)
    data = (ROOT / "sources" / path).read_bytes()
    need(len(data) == f["bytes"] == blobs[path]["size"], "source size: " + path)
    need(digest(data) == f["sha256"] and blob(data) == f["git_blob"], "source hashes: " + path)
    need(len(data.decode("utf-8").splitlines()) == f["lines"], "source line count: " + path)
    need(f["normal_full_git_fetch"] and f["semantic_read_complete"] and f["read_credit"] == 1, "read flags: " + path)
    fp = fetched[path]
    need(fp["normal_tool_result"] and fp["structured_full_content_equal_to_materialized_source"], "normal fetch proof: " + path)
    need(fp["git_blob"] == f["git_blob"] and fp["sha256"] == f["sha256"] and fp["bytes"] == f["bytes"], "fetch identity: " + path)
    runs = sorted([s for s in segments if s["path"] == path], key=lambda s: s["start_line"])
    cursor = 1
    for s in runs:
        need(s["start_line"] == cursor and s["end_line"] >= cursor, "contiguous exact read: " + s["id"])
        need(s["display_complete"] and s["model_read_complete"], "full visible read: " + s["id"])
        need(s["git_blob"] == f["git_blob"] and s["total_file_lines"] == f["lines"] and s["source_bytes"] == f["bytes"], "segment source identity: " + s["id"])
        cursor = s["end_line"] + 1
    need(cursor == f["lines"] + 1, "full source interval: " + path)
    note = notes_by_path[path]
    need(bool(note["finding"]) and bool(note["references"]), "substantive source note: " + path)
    cls = "test_or_test_support_source" if "tests" in Path(path).stem or "test_support" in Path(path).stem else "implementation_candidate"
    classes[cls] += 1
    row = {"path": path, "bytes": f["bytes"], "sha256": f["sha256"], "git_blob": f["git_blob"],
           "lines": f["lines"], "class": cls, "hepta": True, "scope": "full_source_semantic_read_batch15_fixed_9b849",
           "read_ids": [s["id"] for s in runs], "read_ranges": [[s["start_line"], s["end_line"]] for s in runs],
           "semantic_note": note["finding"], "references": note["references"],
           "local_exact": True, "normal_full_git_fetch": True}
    new_rows.append(row)
    raw.append({"file": "sources/" + path, "repo_source_path": path, "bytes": f["bytes"],
                "sha256": f["sha256"], "git_blob": f["git_blob"], "normal_full_fetch": True,
                "full_content_equal": True, "proof": "SOURCE_FETCH_PROOF.json + local full bytes/hash check"})
need(sum(f["bytes"] for f in new_rows) == 1554765, "new bytes")
need(sum(f["lines"] for f in new_rows) == 40439, "new lines")
need(classes == {"implementation_candidate": 45, "test_or_test_support_source": 5}, "new fixed categories")
all_rows = sorted(previous + new_rows, key=lambda f: f["path"])
need(len({f["path"] for f in all_rows}) == len(all_rows) == 743, "candidate coverage 743 unique paths")
remaining = copy.deepcopy(prior["remaining_repository_class_counts"])
hepta = copy.deepcopy(prior["remaining_hepta_class_counts"])
directories = copy.deepcopy(prior["hepta_directory_counts"])
for cls, number in classes.items():
    remaining[cls] -= number
    hepta[cls] -= number
    d = directories["codex-rs/hepta-memory"]["unread"]
    d[cls] -= number
    need(d[cls] >= 0 and remaining[cls] >= 0 and hepta[cls] >= 0, "nonnegative category: " + cls)
    if d[cls] == 0:
        del d[cls]
need(sum(remaining.values()) == 12636 - 743, "remaining full tree cardinality")
coverage = {"schema": "hepta-fixed-tree-semantic-coverage-batch15-v1", "source_commit": COMMIT, "source_tree": TREE,
    "prior_coverage_git_blob": PRIOR_BLOB, "same_blob_inherited_count": 693,
    "prior_root_review_git_blob": parent["root_review_git_blob"], "new_full_read_count": 50,
    "new_full_lines": 40439, "new_full_bytes": 1554765, "new_class_counts": classes,
    "new_hepta_class_counts": classes, "new_full_read_files": new_rows,
    "current_reviewed_path_count": 743, "current_reviewed_files": all_rows,
    "root_formally_accepted_at_delivery": 693, "new_50_root_review_pending": True,
    "remaining_repository_class_counts": remaining, "remaining_hepta_class_counts": hepta,
    "hepta_directory_counts": directories,
    "scope": "693 ROOT-accepted paths retained with exact same blobs; 50 newly read sources have 192 complete segments and 3 rejected zero-credit displays. Candidate cumulative coverage 743 is pending ROOT delivery review. Counts inherit the prior fixed-tree taxonomy; no claim of whole-repository completion.",
    "repository_code_executed": False, "tests_executed": False, "ref_updated": False}
put("CURRENT_COVERAGE.json", coverage)
done = {f["path"] for f in all_rows}
next_files = [f for p, f in blobs.items() if p not in done and p.startswith("codex-rs/hepta-memory/") and
              ("/migrations/" in p or "/src/" in p or p.endswith("/TERMINAL_RECONCILIATION.md"))]
need(len(next_files) == 50, "next fixed 50 unread paths")
priority = ["TERMINAL_RECONCILIATION.md", "0005_local_lease_outbox.sql", "0011_kernel_operations.sql",
            "0012_kernel_operation_dispatch_claims.sql", "0016_atomic_semantic_commits.sql",
            "0004_local_compact_events.sql", "0007_local_lease_compact_binding.sql", "0010_logical_turn_registry.sql",
            "0002_memory_federation.sql", "0008_h7_trajectory_events.sql", "0009_h7_trajectory_observation_guard.sql"]
priority_index = {name: n for n, name in enumerate(priority)}
next_files.sort(key=lambda f: (priority_index.get(Path(f["path"]).name, 100), f["path"]))
put("NEXT_SCOPE_PLAN.json", {"schema": "hepta-static-next-batch16-selection-v1", "source_commit": COMMIT, "source_tree": TREE,
    "status": "FROZEN_SELECTION_ONLY_ZERO_SEMANTIC_CREDIT", "previous_paths_after_batch15_candidate": 743,
    "previous_paths_formally_root_accepted": 693, "batch15_root_review_pending": True,
    "file_count": 50, "total_bytes": sum(f["size"] for f in next_files),
    "priorities": ["Exact schema constraints for cross-generation lifecycle and capacity questions",
                   "Recovery/federation/H7/retrieval and production terminal/readback regression contracts",
                   "All remaining memory test/support sources; read every file before credit"],
    "source_semantics_unread": True,
    "files": [{"path": f["path"], "git_blob": f["sha"], "bytes": f["size"], "read_credit": 0} for f in next_files],
    "execution_forbidden": ["project source", "tests", "AST/import", "H/science", "Git ref"]})
patch_images = read_json(ROOT / "PROPOSED_PATCH_IMAGES.json")
need({f["repo_path"] for f in patch_images} == {"codex-rs/hepta-memory/src/local_lease_outbox.rs", "codex-rs/hepta-memory/src/production_writer.rs"}, "exact two-file static proposal")
diff = []
proposal_rows = []
for f in patch_images:
    path = f["repo_path"]
    original = (ROOT / "sources" / path).read_bytes()
    proposed = (ROOT / f["proposal_path"]).read_bytes()
    need(len(original) == f["preimage_bytes"] and digest(original) == f["preimage_sha256"], "proposal original identity")
    need(len(proposed) == f["proposed_bytes"] and digest(proposed) == f["proposed_sha256"], "proposal successor identity")
    diff.extend(difflib.unified_diff(original.decode().splitlines(keepends=True), proposed.decode().splitlines(keepends=True), fromfile="a/" + path, tofile="b/" + path))
    proposal_rows.append({**f, "preimage_git_blob": blob(original), "proposed_git_blob": blob(proposed),
                          "status": "STATIC_ONLY_NOT_APPLIED_COMPILED_OR_TESTED",
                          "change_scope": "one private guard; replay complete history then filter current responsibilities" if path.endswith("local_lease_outbox.rs") else "extend two existing handoff tests; unknown still blocks and settled permits release"})
patch = (ROOT / "PROPOSED_LEASE_TERMINALIZATION.patch").read_bytes()
need(patch == "".join(diff).encode(), "full exact diff regenerated from pre/post bytes")
need(len(patch) == 3455, "fixed proposal diff size")
put("PROPOSED_PATCH_MANIFEST.json", {"schema": "hepta-cross-generation-lease-terminalization-static-proposal-v1",
    "source_commit": COMMIT, "status": "NOT_APPLIED_OR_RUN", "changed_path_count": 2, "files": proposal_rows,
    "patch": {"file": "PROPOSED_LEASE_TERMINALIZATION.patch", "bytes": len(patch), "sha256": digest(patch), "git_blob": blob(patch)},
    "no_dependency_or_migration_change": True, "authority_and_admission_checks_unchanged": True,
    "unknown_outcome_guard_preserved": True, "just_test_required": True, "root_only_integration_and_execution": True})
put("RAW_SOURCE_REFERENCES.json", {"schema": "hepta-batch15-raw-source-references-v1", "count": 50,
                                  "total_bytes": 1554765, "files": raw,
                                  "note": "Already-existing original Git blobs. Local exact copies do not need duplicate publication."})
validation = {"schema": "hepta-static-batch15-metadata-validation-v1", "status": "PASS",
    "checks": checks, "source_commit": COMMIT, "source_tree": TREE,
    "inherited_exact_paths": 693, "new_source_paths": 50, "candidate_cumulative_paths": 743,
    "root_review_of_new_50_pending": True, "source_bytes": 1554765, "source_lines": 40439,
    "complete_read_segments": 192, "rejected_zero_credit_segments": 3,
    "next_unread_paths": len(next_files), "next_unread_bytes": sum(f["size"] for f in next_files),
    "patch_bytes": len(patch), "patch_applied": False, "repository_imports": False, "AST_or_compilation": False,
    "project_tests": False, "science_or_H": False, "Git_ref": False,
    "scope": "Metadata and byte verification only; not evidence of Rust test success, production deployment, or scientific validation."}
put("METADATA_VALIDATION.json", validation)
print(json.dumps(validation, ensure_ascii=False))

