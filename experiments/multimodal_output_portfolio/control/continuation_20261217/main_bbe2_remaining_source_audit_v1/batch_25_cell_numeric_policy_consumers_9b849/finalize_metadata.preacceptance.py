"""Exact metadata validation only: no repository source import or execution."""
import copy
import hashlib
import json
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parent
BASE = ROOT.parent
COMMIT = "9b849ab60cb26677831b3fcac409317093e9585e"
TREE = "87bc796d1993c52fb13ebd1a45edd7b0cc446af2"
PRIOR = "8f1f49df4a57d78f69d9088e07024f59858f0161"
FORMAL_COVERAGE = "0f0b6aa713d134c9325aba3825a77ff115b5caf0"
FORMAL_REVIEW = "50ba98b0c411c6353b500b5776dbc04878a52e3f"
PRIOR_DELIVERY = "29078be992ec0f9adae94ccd57da4497a41a96fe"
SELECTION = "128964ecd0078bf08b013af891d89038b1987c60"
LIVE_COMMIT = "dd25ea192c1be82044066706d38d894f74865ee6"
LIVE_TREE = "7dbed7e359f00a64af682449c248624fe734c2d7"
LIVE_REVIEW = "56eaa4c30c85a927964bbd09b02c83390dfc5be8"
CHECKS = 0

def need(ok, message):
    global CHECKS
    CHECKS += 1
    if not ok:
        raise ValueError(message)

def git_blob(data):
    return hashlib.sha1(b"blob " + str(len(data)).encode("ascii") + b"\0" + data).hexdigest()

def read_json(path, pin=None):
    data = path.read_bytes()
    if pin is not None:
        need(git_blob(data) == pin, "pinned metadata " + str(path))
    return json.loads(data)

def write_bytes(name, data):
    path = ROOT / name
    if path.exists():
        need(path.read_bytes() == data, "refuse replacement " + name)
    else:
        path.write_bytes(data)

def write_json(name, value):
    write_bytes(name, (json.dumps(value, ensure_ascii=False, indent=2) + "\n").encode("utf-8"))

def source_class(path):
    p = Path(path)
    if "examples" in p.parts:
        return "example_source"
    if "tests" in p.parts or "tests" in p.stem or "test_support" in p.stem:
        return "test_or_test_support_source"
    return "implementation_candidate"

prior = read_json(BASE / "batch_24_control_plane_planner_ndu_9b849/CURRENT_COVERAGE.json", PRIOR)
formal = read_json(BASE / "batch_23_artifact_bellman_evaluation_consumers_9b849/CURRENT_COVERAGE.json", FORMAL_COVERAGE)
full = read_json(BASE / "batch_08_objective_artifact_plasticity_9b849/RECOVERY_INPUTS/FULL_TREE_9B849.json", "dd2065c4d76fe919e0f649046336ae1fd76b380a")
selection = read_json(ROOT / "SELECTION.json", SELECTION)
review = read_json(ROOT / "PRIOR_FORMAL_ROOT_REVIEW.actual.json", FORMAL_REVIEW)
prior_delivery = read_json(ROOT / "PRIOR_CANDIDATE_DELIVERY.actual.json", PRIOR_DELIVERY)
prior_validation = read_json(ROOT / "PRIOR_CANDIDATE_METADATA_VALIDATION.actual.json", "e4a35a240a18a6bb745e7be047af05228636c605")
parent = read_json(ROOT / "PRIOR_COVERAGE_STATUS.json")
identities = read_json(ROOT / "SOURCE_IDENTITIES.json")
segments = read_json(ROOT / "READ_SEGMENTS.json")
rejected = read_json(ROOT / "REJECTED_READ_SEGMENTS.json")
notes = read_json(ROOT / "SOURCE_READ_NOTES.json")
fetches = read_json(ROOT / "SOURCE_FETCH_PROOF.json")
findings = read_json(ROOT / "CROSS_CHAIN_FINDINGS.json")
next_selection = read_json(ROOT / "NEXT_SCOPE_SELECTION.json")
progress = [
    read_json(ROOT / "READ_PROGRESS_010.json", "121d6691823c50af1b0bbdf1d63cbf7c6ba11ed9"),
    read_json(ROOT / "READ_PROGRESS_020.json", "3524c5eee339b5190dd74f68385bae3954533685"),
    read_json(ROOT / "READ_PROGRESS_030.json", "502dac18c49d26ed1791b702a3eeecdaf8da5563"),
]
need(full["complete"] and full["commit"] == COMMIT and full["root_tree"] == TREE, "complete fixed tree")
for item in (prior, formal, selection, identities, findings, next_selection):
    need(item["source_commit"] == COMMIT and item["source_tree"] == TREE, "fixed metadata")
need(review["normal"] and review["checks"] == 1104 and review["cumulative_accepted_paths"] == 1143, "formal accepted1143")
need(review["fixed_commit"] == COMMIT and review["fixed_tree"] == TREE, "formal source")
need(parent["formal_fixed_paths"] == 1143 and parent["formal_fixed_root_review_git_blob"] == FORMAL_REVIEW, "formal prior")
need(parent["inherited_candidate_paths"] == 1193 and parent["inherited_candidate_coverage_git_blob"] == PRIOR, "candidate prior")
need(parent["inherited_pending_root_paths"] == 50 and not parent["batch24_root_acceptance_observed"], "pending prior not promoted")
need(identities["root_accepted_at_start"] == identities["root_accepted_at_freeze"] == 1143, "acceptance chronology")
for p, n in zip(progress, (10, 20, 30), strict=True):
    need(p["complete_file_count"] == n and len(p["complete_file_notes"]) == n, "historical source progress")
    need(p["formal_prior"]["fixed_paths"] == 1143 and p["formal_prior"]["batch24_acceptance_pending"], "historical pending status")
tree = {e["path"]: e for e in full["entries"] if e["type"] == "blob"}
need(len(tree) == 12636, "full fixed files")
old = prior["current_reviewed_files"]
old_map = {f["path"]: f for f in old}
formal_map = {f["path"]: f for f in formal["current_reviewed_files"]}
need(len(old) == len(old_map) == 1193 and len(formal_map) == 1143, "candidate and formal unique counts")
need(set(formal_map).issubset(old_map) and len(set(old_map) - set(formal_map)) == 50, "candidate exact expansion")
for f in old:
    e = tree[f["path"]]
    need(f["git_blob"] == e["sha"] and f["bytes"] == e["size"], "inherited candidate identity")
for path, f in formal_map.items():
    need(f["git_blob"] == old_map[path]["git_blob"] and f["bytes"] == old_map[path]["bytes"], "formal unchanged")
need(prior_delivery["source_commit"] == COMMIT and prior_delivery["source_tree"] == TREE, "prior delivery source")
need(any(f["file"] == "CURRENT_COVERAGE.json" and f["git_blob"] == PRIOR for f in prior_delivery["payload_files"]), "prior immutable coverage identity")
need(prior_validation["status"] == "PASS" and prior_validation["candidate_union"] == 1193 and prior_validation["prior_root_accepted"] == 1143, "prior metadata not ROOT receipt")
selected = {f["path"]: f for f in selection["files"]}
files = identities["files"]
need(len(files) == len(selected) == 50 and {f["path"] for f in files} == set(selected), "exact fixed fifty")
need(not set(old_map).intersection(selected), "no repeated candidate path")
expected_ids = {"b25r" + str(i).zfill(3) for i in list(range(1, 93)) + list(range(98, 118))}
need(len(segments) == len({s["id"] for s in segments}) == 112 and {s["id"] for s in segments} == expected_ids, "112 exact complete ranges")
need(len(rejected) == 5 and {s["id"] for s in rejected} == {"b25r" + str(i).zfill(3) for i in range(93, 98)}, "five rejected")
segment_map = {s["id"]: s for s in segments}
for r in rejected:
    need(r["read_credit"] == 0 and not r["display_complete"] and not r["model_read_complete"] and r["truncated"], "truncated zero credit")
    need(len(r["replacement_ids"]) == 1, "one replacement")
    s = segment_map[r["replacement_ids"][0]]
    need(s["replacement_of"] == r["id"], "replacement relation")
    for k in ("path", "git_blob", "source_bytes", "total_file_lines", "start_line", "end_line"):
        need(s[k] == r[k], "replacement exact original range")
note_map = {n["path"]: n for n in notes}
fetch_map = {f["path"]: f for f in fetches["files"]}
need(len(notes) == len(note_map) == 50 and set(note_map) == set(selected), "fifty notes")
need(len(fetches["files"]) == len(fetch_map) == 50 and set(fetch_map) == set(selected), "fifty fetch proofs")
new = []
classes = Counter()
for f in files:
    path = f["path"]
    e = tree[path]
    data = (ROOT / "sources" / path).read_bytes()
    lines = len(data.decode("utf-8").splitlines())
    need(len(data) == f["bytes"] == selected[path]["bytes"] == e["size"], "source bytes")
    need(git_blob(data) == f["git_blob"] == selected[path]["git_blob"] == e["sha"], "source Git")
    need(hashlib.sha256(data).hexdigest() == f["sha256"] and lines == f["lines"], "source SHA/lines")
    need(f["semantic_read_complete"] and f["read_credit"] == 1 and f["local_exact"] and f["normal_full_git_fetch"], "source completion")
    proof = fetch_map[path]
    need(proof["normal_tool_return"] and not proof["isError"] and proof["full_content_received"] and proof["full_content_equal_materialized_source"], "normal full fetch")
    need(proof["git_blob"] == f["git_blob"] and proof["bytes"] == f["bytes"] and proof["sha256"] == f["sha256"], "fetch identity")
    own = sorted((s for s in segments if s["path"] == path), key=lambda s: s["start_line"])
    position = 1
    for s in own:
        need(s["display_complete"] and s["model_read_complete"] and not s["truncated"] and s["read_credit"] == 1 and s["git_blob"] == f["git_blob"], "complete range")
        need(s["start_line"] == position and s["end_line"] >= position and s["total_file_lines"] == lines and s["source_bytes"] == len(data), "contiguous range")
        position = s["end_line"] + 1
    need(position == lines + 1 and f["accepted_segment_ids"] == [s["id"] for s in own], "full range union")
    note = note_map[path]
    need(note["semantic_read_complete"] and note["git_blob"] == f["git_blob"] and note["finding"] and note["references"], "semantic note")
    for r in note["references"]:
        need(1 <= r["start"] <= r["end"] <= lines, "note source range")
    cl = source_class(path)
    need(path.startswith("codex-rs/hepta-") and path.endswith(".rs"), "ordinary source")
    classes[cl] += 1
    new.append({"path": path, "bytes": len(data), "sha256": f["sha256"], "git_blob": f["git_blob"], "lines": lines, "class": cl, "hepta": True, "scope": "full_source_semantic_read_batch25_fixed_9b849", "read_ids": [s["id"] for s in own], "read_ranges": [[s["start_line"], s["end_line"]] for s in own], "semantic_note": note["finding"], "references": note["references"], "local_exact": True, "normal_full_git_fetch": True})
need(sum(f["bytes"] for f in new) == 492474 and sum(f["lines"] for f in new) == 13943, "source exact totals")
need(dict(classes) == {"implementation_candidate": 30, "test_or_test_support_source": 20}, "class totals")
need(findings["new_functional_gaps"] == 1 and sum(bool(f["new_functional_gap"]) for f in findings["findings"]) == 1, "one static gap")
need(findings["functional_gap_runtime_verifications"] == 0 and not findings["repository_source_modified"] and not findings["tests_executed"], "static findings only")
refs = {f["path"]: f for f in new}
for finding in findings["findings"] + findings["unresolved_not_counted_as_defects"]:
    for r in finding["references"]:
        f = refs[r["path"]]
        need(r["git_blob"] == f["git_blob"], "finding identity")
        for lo, hi in r["ranges"]:
            need(1 <= lo <= hi <= f["lines"], "finding range")

current = sorted(copy.deepcopy(old) + new, key=lambda f: f["path"])
need(len(current) == len({f["path"] for f in current}) == 1243, "candidate exact union")
repo_counts = copy.deepcopy(prior["remaining_repository_class_counts"])
hepta_counts = copy.deepcopy(prior["remaining_hepta_class_counts"])
directories = copy.deepcopy(prior["hepta_directory_counts"])
for cl, n in classes.items():
    repo_counts[cl] -= n
    hepta_counts[cl] -= n
    need(repo_counts[cl] >= 0 and hepta_counts[cl] >= 0, "nonnegative remainders")
for f in new:
    rem = directories["/".join(f["path"].split("/")[:2])]["unread"]
    rem[f["class"]] -= 1
    need(rem[f["class"]] >= 0, "directory remainder")
for counts in directories.values():
    counts["unread"] = {k: v for k, v in counts["unread"].items() if v}
need(sum(repo_counts.values()) == 11393, "remaining total")
need((repo_counts["implementation_candidate"], repo_counts["test_or_test_support_source"], repo_counts["example_source"]) == (3509, 1684, 43), "repository source remaining")
need((hepta_counts["implementation_candidate"], hepta_counts["test_or_test_support_source"], hepta_counts["example_source"]) == (248, 255, 10), "Hepta source remaining")
coverage = {"schema": "hepta-full-source-coverage-batch25-v1", "source_commit": COMMIT, "source_tree": TREE, "prior_coverage_git_blob": PRIOR, "same_blob_inherited_count": 1193, "formal_prior_coverage_git_blob": FORMAL_COVERAGE, "prior_root_review_git_blob": FORMAL_REVIEW, "formal_inherited_count": 1143, "inherited_pending_root_count": 50, "new_full_read_count": 50, "new_full_lines": 13943, "new_full_bytes": 492474, "new_class_counts": dict(classes), "new_hepta_class_counts": dict(classes), "new_full_read_files": new, "current_reviewed_path_count": 1243, "current_reviewed_files": current, "root_formally_accepted_at_delivery": 1143, "batch24_root_review_pending": True, "new_50_root_review_pending": True, "remaining_repository_class_counts": repo_counts, "remaining_hepta_class_counts": hepta_counts, "hepta_directory_counts": directories, "scope": "50 ordinary source files fully read; exact union with frozen B24 candidate1193, retaining formal ROOT1143 and pending B24 fifty. 112 complete visible ranges; five truncated ranges zero credit and exactly replaced. Not whole-repository completion. Live dd25 formal1145 and candidate1245 are separate.", "repository_code_executed": False, "tests_executed": False, "ref_updated": False}
write_json("CURRENT_COVERAGE.json", coverage)
write_json("RAW_SOURCE_REFERENCES.json", {"schema": "hepta-batch25-raw-source-references-v1", "repository": "TrillionniumFoundation/hepta-private-ci", "source_commit": COMMIT, "source_tree": TREE, "files": [{"path": f["path"], "local_path": str(ROOT / "sources" / f["path"]), "git_blob": f["git_blob"], "bytes": f["bytes"], "sha256": f["sha256"], "lines": f["lines"], "proof": "normal original Git fullfetch and exact local bytes; separate complete semantic read ledger"} for f in files], "file_count": 50, "total_bytes": 492474, "total_lines": 13943, "new_source_blobs_created": False})

live_review = read_json(ROOT / "LIVE_DD25_FORMAL_ROOT_REVIEW.actual.json", LIVE_REVIEW)
live_cov = read_json(BASE / "main_dd25_four_prompt_delta_v1/CURRENT_COVERAGE_DD25_CANDIDATE.json", "f31ccfd1b3a8a6ed917efcffad083ffa677c7423")
transfer23 = read_json(ROOT / "BATCH23_DD25_TRANSFER.actual.json", "3e1e6a1cf82ea4873f03cea4166a20ca212a3ef6")
transfer24 = read_json(ROOT / "BATCH24_DD25_CANDIDATE_TRANSFER.actual.json", "c51d106777498092f07429c107b18996b5b9fe0e")
delta = read_json(ROOT / "DD25_TREE_TRANSITION_PROOF.actual.json", "290d327d44097f7da1f6ca7942a703872cadd311")
need(live_review["normal"] and live_review["checks"] == 164 and live_review["current_accepted_live_paths"] == 1145, "formal live1145")
need(live_review["source_commit"] == LIVE_COMMIT and live_review["source_tree"] == LIVE_TREE, "live review version")
need(delta["old_commit"] == COMMIT and delta["old_tree"] == TREE and delta["new_commit"] == LIVE_COMMIT and delta["new_tree"] == LIVE_TREE, "transition versions")
need(delta["changed_leaf_blobs"] == 4 and delta["new_or_removed_paths"] == 0 and len(delta["levels"]) == 4, "transition frontier")
changed = {x["path"] for level in delta["levels"] for x in level["changed"] if x["new"]["type"] == "blob"}
need(len(changed) == 4 and not changed.intersection(selected), "new fifty not changed")
live_old = {f["path"]: f for f in live_cov["current_reviewed_files"]}
need(len(live_old) == 1095, "initial live1095")
need(len(transfer23["paths"]) == 50 and transfer23["live_candidate_after_batch23"] == 1145, "prior accepted transfer")
for f in transfer23["paths"]:
    path = f["path"]
    need(path in formal_map and path not in live_old and path not in changed, "accepted transfer path")
    need(f["old_git_blob"] == f["new_git_blob"] == tree[path]["sha"] == old_map[path]["git_blob"], "accepted transfer identity")
    live_old[path] = old_map[path]
need(len(live_old) == 1145, "formal live union")
need(len(transfer24["paths"]) == 50 and transfer24["live_candidate_after_batch24"] == 1195 and transfer24["old_candidate_after_batch24"] == 1193, "pending B24 transfer")
need({f["path"] for f in transfer24["paths"]} == set(old_map) - set(formal_map), "B24 exact pending fifty")
for f in transfer24["paths"]:
    path = f["path"]
    need(path not in live_old and path not in changed and f["live_credit_pending_root"], "pending transfer status")
    need(f["old_git_blob"] == f["new_git_blob"] == tree[path]["sha"] == old_map[path]["git_blob"], "pending transfer identity")
    live_old[path] = old_map[path]
need(len(live_old) == 1195 and not set(live_old).intersection(selected), "live candidate prior and disjointness")
for path, f in live_old.items():
    if path not in changed:
        need(f["git_blob"] == tree[path]["sha"], "inherited live same identity")
need(len(set(live_old).union(selected)) == 1245, "live candidate union")
mapping = {"schema": "hepta-batch25-dd25-same-blob-transfer-candidate-v1", "status": "candidate mapping only; B24 and B25 ROOT acceptance required", "old_source_commit": COMMIT, "old_source_tree": TREE, "new_source_commit": LIVE_COMMIT, "new_source_tree": LIVE_TREE, "formal_old_prior": 1143, "formal_live_prior": 1145, "inherited_old_candidate_prior": 1193, "inherited_live_candidate_prior": 1195, "old_candidate_after_batch25": 1243, "live_candidate_after_batch25": 1245, "formal_live_root_review_git_blob": LIVE_REVIEW, "initial_live_coverage_git_blob": "f31ccfd1b3a8a6ed917efcffad083ffa677c7423", "accepted_batch23_transfer_git_blob": "3e1e6a1cf82ea4873f03cea4166a20ca212a3ef6", "pending_batch24_transfer_git_blob": "c51d106777498092f07429c107b18996b5b9fe0e", "complete_tree_transition_proof_git_blob": "290d327d44097f7da1f6ca7942a703872cadd311", "changed_paths_excluded": sorted(changed), "paths": [{"path": f["path"], "old_git_blob": f["git_blob"], "new_git_blob": f["git_blob"], "bytes": f["bytes"], "sha256": f["sha256"], "lines": f["lines"], "fixed_batch25_full_read": True, "live_credit_pending_root": True} for f in new], "exact_new_path_count": 50, "source_or_ref_modified": False, "basis": "Explicit original/current same-blob proof and disjoint fifty. Previous candidate B24 identities retained without promotion to formal ROOT acceptance."}
write_json("LIVE_DD25_SAME_BLOB_TRANSFER_CANDIDATE.json", mapping)

final_progress = read_json(ROOT / "READ_PROGRESS_050.json")
need(final_progress["complete_file_count"] == 50 and final_progress["complete_file_notes"] == notes, "final progress notes")
need(final_progress["accepted_segments"] == segments and final_progress["rejected_segments"] == rejected, "final progress ranges")
supplement = read_json(ROOT / "SUPPLEMENTAL_CONSUMER_READS.json")
need(supplement["new_full_file_credit"] == 0 and len(supplement["normal_full_fetches"]) == 4, "supplement no full-file credit")
supplement_map = {f["path"]: f for f in supplement["normal_full_fetches"]}
for f in supplement_map.values():
    need(f["path"] in formal_map and f["git_blob"] == formal_map[f["path"]]["git_blob"], "previously covered supplement")
    need(f["bytes"] == tree[f["path"]]["size"] and f["normal_fullfetch"] and f["new_semantic_credit"] == 0, "supplement exact identity")
for r in supplement["visible_excerpts"]:
    f = supplement_map[r["path"]]
    need(r["git_blob"] == f["git_blob"] and r["display_complete"] and r["new_coverage_credit"] == 0, "supplement visible scope")
    need(1 <= r["start_line"] <= r["end_line"] <= f["lines"], "supplement excerpt range")
    need(len(r["source_excerpt"].splitlines()) == r["end_line"] - r["start_line"] + 1, "supplement excerpt lines")
paths = next_selection["paths"]
need(len(paths) == len(set(paths)) == 50, "next fifty unique")
seen = {f["path"] for f in current}
next_rows = []
next_classes = Counter()
for path in paths:
    need(path not in seen and path in tree and path.endswith(".rs"), "next unread path")
    entry = tree[path]
    next_rows.append({"path": path, "git_blob": entry["sha"], "bytes": entry["size"], "read_credit": 0})
    next_classes[source_class(path)] += 1
need(sum(f["bytes"] for f in next_rows) == 597992 == next_selection["total_bytes"], "next bytes")
need(dict(next_classes) == {"implementation_candidate": 9, "test_or_test_support_source": 41}, "next classes")
need(not changed.intersection(paths), "next excludes changed live leaves")
next_plan = {"schema": "hepta-batch26-fixed-next-scope-v1", "source_commit": COMMIT, "source_tree": TREE, "status": "identity preparation only; source semantics unread", "previous_paths_after_batch25_candidate": 1243, "previous_paths_formally_root_accepted": 1143, "pending_prior_batches": [24, 25], "file_count": 50, "total_bytes": 597992, "class_counts": dict(next_classes), "priorities": next_selection["priorities"], "source_semantics_unread": True, "files": next_rows, "execution_forbidden": ["project/tests/science/models/H/native/ref changes", "cryptanalysis or offensive reproduction"]}
write_json("NEXT_SCOPE_PLAN.json", next_plan)
matrix = ["# Batch25 全文阅读矩阵", "", "固定 9b849 原源，50 件完整语义阅读，112 个完整可见段；5 个截断段零信用并已补全。没有项目/测试/科学运行。", "", "| 文件 / 原 blob | 字节 / 行 | 完整段 | 语义摘要 |", "|---|---:|---|---|"]
for f in new:
    note = f["semantic_note"].replace("|", "/").replace("\n", " ")
    matrix.append("| " + f["path"] + " · " + f["git_blob"] + " | " + str(f["bytes"]) + " / " + str(f["lines"]) + " | " + ", ".join(f["read_ids"]) + " | " + note + " |")
write_bytes("SOURCE_REVIEW_MATRIX_ZH.md", ("\n".join(matrix) + "\n").encode("utf-8"))
result = {"schema": "hepta-batch25-metadata-validation-v1", "status": "PASS", "checks": CHECKS, "source_commit": COMMIT, "source_tree": TREE, "prior_root_formally_accepted": 1143, "inherited_candidate_paths": 1193, "inherited_pending_root_paths": 50, "new_files": 50, "candidate_union": 1243, "bytes": 492474, "lines": 13943, "accepted_visible_segments": 112, "truncated_source_segments": 5, "truncated_source_credit": 0, "complete_replacement_segments": 5, "new_classes": dict(classes), "remaining_repository_class_counts": repo_counts, "remaining_hepta_class_counts": hepta_counts, "live_formal_accepted_prior": 1145, "live_inherited_candidate_paths": 1195, "live_same_blob_candidate_union": 1245, "live_mapping_paths": 50, "next_unread_files": 50, "next_unread_bytes": 597992, "supplement_new_full_file_credit": 0, "scope": "stdlib metadata byte/hash/line/range/set checks only; execution adds no semantic credit", "project_source_executed": False, "project_tests_executed": False, "model_or_science_executed": False, "H_called": False, "git_refs_updated": False}
write_json("METADATA_VALIDATION.json", result)
outputs = []
for name in ("CURRENT_COVERAGE.json", "RAW_SOURCE_REFERENCES.json", "LIVE_DD25_SAME_BLOB_TRANSFER_CANDIDATE.json", "NEXT_SCOPE_PLAN.json", "SOURCE_REVIEW_MATRIX_ZH.md", "METADATA_VALIDATION.json"):
    data = (ROOT / name).read_bytes()
    outputs.append({"file": name, "bytes": len(data), "sha256": hashlib.sha256(data).hexdigest(), "git_blob": git_blob(data)})
print(json.dumps({"validation": result, "outputs": outputs}, ensure_ascii=False, separators=(",", ":")))
