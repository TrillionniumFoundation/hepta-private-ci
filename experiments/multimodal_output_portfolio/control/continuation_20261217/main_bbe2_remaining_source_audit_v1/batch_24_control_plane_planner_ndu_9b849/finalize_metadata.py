"""Exact metadata checks only. Never import or execute repository source."""
import copy
import hashlib
import json
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parent
BASE = ROOT.parent
COMMIT = "9b849ab60cb26677831b3fcac409317093e9585e"
TREE = "87bc796d1993c52fb13ebd1a45edd7b0cc446af2"
PRIOR = "0f0b6aa713d134c9325aba3825a77ff115b5caf0"
REVIEW = "50ba98b0c411c6353b500b5776dbc04878a52e3f"
SELECTION = "0c5e1cc4f0cd1f1c8e6d9ec80ac01a544d49845e"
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

prior = read_json(BASE / "batch_23_artifact_bellman_evaluation_consumers_9b849/CURRENT_COVERAGE.json", PRIOR)
full = read_json(BASE / "batch_08_objective_artifact_plasticity_9b849/RECOVERY_INPUTS/FULL_TREE_9B849.json", "dd2065c4d76fe919e0f649046336ae1fd76b380a")
selection = read_json(ROOT / "SELECTION.json", SELECTION)
review = read_json(ROOT / "PRIOR_ROOT_REVIEW.actual.json", REVIEW)
parent = read_json(ROOT / "PARENT_REVIEW_PRIOR_COVERAGE.json")
identities = read_json(ROOT / "SOURCE_IDENTITIES.json")
segments = read_json(ROOT / "READ_SEGMENTS.json")
rejected = read_json(ROOT / "REJECTED_READ_SEGMENTS.json")
notes = read_json(ROOT / "SOURCE_READ_NOTES.json")
fetches = read_json(ROOT / "SOURCE_FETCH_PROOF.json")
findings = read_json(ROOT / "CROSS_CHAIN_FINDINGS.json")
next_selection = read_json(ROOT / "NEXT_SCOPE_SELECTION.json")
progress10 = read_json(ROOT / "READ_PROGRESS_010.json", "ff8db87a32c13423222ca1b0ebf96699ecf64fd3")
progress30 = read_json(ROOT / "READ_PROGRESS_030.json", "43b6c03098d104dbd1468cd33bfafa52af71c13d")
progress40 = read_json(ROOT / "READ_PROGRESS_040.json")
need(full["complete"] and full["commit"] == COMMIT and full["root_tree"] == TREE, "complete fixed tree")
for item in (prior, selection, identities, findings, next_selection):
    need(item["source_commit"] == COMMIT and item["source_tree"] == TREE, "fixed source metadata")
need(review["normal"] and review["checks"] == 1104 and review["cumulative_accepted_paths"] == 1143, "ROOT accepted 1143")
need(review["fixed_commit"] == COMMIT and review["fixed_tree"] == TREE, "ROOT fixed source")
need(parent["previous_coverage"] == 1143 and parent["prior_coverage_git_blob"] == PRIOR and parent["root_review_git_blob"] == REVIEW, "prior bindings")
need(identities["root_accepted_at_start"] == 1093 and identities["root_accepted_at_freeze"] == 1143, "acceptance chronology")
need(progress10["complete_file_count"] == 10 and progress10["formal_prior"]["fixed_paths"] == 1093, "historical progress10 unchanged")
need(len(progress30["completed_source_notes"]) == 30 and len(progress40["completed_source_notes"]) == 40, "historical 30 and 40 notes")
tree = {e["path"]: e for e in full["entries"] if e["type"] == "blob"}
need(len(tree) == 12636, "complete fixed file count")
old = prior["current_reviewed_files"]
old_map = {f["path"]: f for f in old}
need(len(old) == len(old_map) == 1143, "prior unique paths")
for f in old:
    e = tree[f["path"]]
    need(f["git_blob"] == e["sha"] and f["bytes"] == e["size"], "inherited identity " + f["path"])
selected = {f["path"]: f for f in selection["files"]}
files = identities["files"]
need(len(files) == len(selected) == 50 and {f["path"] for f in files} == set(selected), "fixed fifty")
need(not set(old_map).intersection(selected), "no duplicate inherited credit")
expected_ids = {"b24r" + str(i).zfill(3) for i in list(range(1, 68)) + list(range(72, 161))}
need(len(segments) == len({s["id"] for s in segments}) == 156 and {s["id"] for s in segments} == expected_ids, "156 exact complete segments")
need(len(rejected) == 4 and {s["id"] for s in rejected} == {"b24r068", "b24r069", "b24r070", "b24r071"}, "four rejected identities")
segment_map = {s["id"]: s for s in segments}
for r in rejected:
    need(r["read_credit"] == 0 and not r["display_complete"] and not r["model_read_complete"] and r["truncated"], "rejected zero credit")
    need(len(r["replacement_ids"]) == 1, "single full replacement")
    s = segment_map[r["replacement_ids"][0]]
    need(s["replacement_of"] == r["id"], "replacement relation")
    for k in ("path", "git_blob", "source_bytes", "total_file_lines", "start_line", "end_line"):
        need(s[k] == r[k], "replacement same exact range")
note_map = {n["path"]: n for n in notes}
fetch_map = {f["path"]: f for f in fetches["files"]}
need(len(notes) == len(note_map) == 50 and set(note_map) == set(selected), "fifty semantic notes")
need(len(fetches["files"]) == len(fetch_map) == 50 and set(fetch_map) == set(selected), "fifty fetch proofs")
new = []
classes = Counter()
for f in files:
    path = f["path"]
    e = tree[path]
    data = (ROOT / "sources" / path).read_bytes()
    lines = len(data.decode("utf-8").splitlines())
    need(len(data) == f["bytes"] == selected[path]["bytes"] == e["size"], "source bytes " + path)
    need(git_blob(data) == f["git_blob"] == selected[path]["git_blob"] == e["sha"], "source Git " + path)
    need(hashlib.sha256(data).hexdigest() == f["sha256"] and lines == f["lines"], "source SHA and lines")
    need(f["semantic_read_complete"] and f["read_credit"] == 1 and f["local_exact"] and f["normal_full_git_fetch"], "read flags")
    proof = fetch_map[path]
    need(proof["normal_tool_return"] and not proof["isError"] and proof["full_content_received"] and proof["full_content_equal_materialized_source"], "normal original full fetch")
    need(proof["git_blob"] == f["git_blob"] and proof["bytes"] == f["bytes"] and proof["sha256"] == f["sha256"], "fetch identity")
    own = sorted((s for s in segments if s["path"] == path), key=lambda s: s["start_line"])
    position = 1
    for s in own:
        need(s["display_complete"] and s["model_read_complete"] and not s["truncated"] and s["read_credit"] == 1 and s["git_blob"] == f["git_blob"], "complete semantic range")
        need(s["start_line"] == position and s["end_line"] >= position and s["total_file_lines"] == lines and s["source_bytes"] == len(data), "contiguous range")
        position = s["end_line"] + 1
    need(position == lines + 1 and f["accepted_segment_ids"] == [s["id"] for s in own], "full source range union")
    note = note_map[path]
    need(note["semantic_read_complete"] and note["git_blob"] == f["git_blob"] and note["finding"] and note["references"], "semantic note")
    for r in note["references"]:
        need(1 <= r["start"] <= r["end"] <= lines, "note reference range")
    cl = source_class(path)
    need(path.startswith("codex-rs/hepta-") and path.endswith(".rs"), "ordinary source")
    classes[cl] += 1
    new.append({"path": path, "bytes": len(data), "sha256": f["sha256"], "git_blob": f["git_blob"], "lines": lines, "class": cl, "hepta": True, "scope": "full_source_semantic_read_batch24_fixed_9b849", "read_ids": [s["id"] for s in own], "read_ranges": [[s["start_line"], s["end_line"]] for s in own], "semantic_note": note["finding"], "references": note["references"], "local_exact": True, "normal_full_git_fetch": True})
need(sum(f["bytes"] for f in new) == 728233 and sum(f["lines"] for f in new) == 20931, "new exact totals")
need(dict(classes) == {"implementation_candidate": 35, "test_or_test_support_source": 15}, "new classifications")
need(identities["semantic_read_complete"] and not identities["repository_code_executed"], "source execution boundary")
references = {f["path"]: f for f in new}
need(findings["new_functional_gaps"] == 2 and sum(bool(f["new_functional_gap"]) for f in findings["findings"]) == 2, "two static functional designs")
need(findings["functional_gap_runtime_verifications"] == 0, "no runtime verification")
for finding in findings["findings"]:
    for r in finding["references"]:
        f = references[r["path"]]
        need(r["git_blob"] == f["git_blob"], "finding exact source")
        for lo, hi in r["ranges"]:
            need(1 <= lo <= hi <= f["lines"], "finding reference range")
current = sorted(copy.deepcopy(old) + new, key=lambda f: f["path"])
need(len(current) == len({f["path"] for f in current}) == 1193, "candidate exact union")
repo_counts = copy.deepcopy(prior["remaining_repository_class_counts"])
hepta_counts = copy.deepcopy(prior["remaining_hepta_class_counts"])
directories = copy.deepcopy(prior["hepta_directory_counts"])
for cl, n in classes.items():
    repo_counts[cl] -= n
    hepta_counts[cl] -= n
    need(repo_counts[cl] >= 0 and hepta_counts[cl] >= 0, "nonnegative class remainder")
for f in new:
    rem = directories["/".join(f["path"].split("/")[:2])]["unread"]
    rem[f["class"]] -= 1
    need(rem[f["class"]] >= 0, "nonnegative directory remainder")
for counts in directories.values():
    counts["unread"] = {k: v for k, v in counts["unread"].items() if v}
need(sum(repo_counts.values()) == 11443, "remaining total")
need((repo_counts["implementation_candidate"], repo_counts["test_or_test_support_source"], repo_counts["example_source"]) == (3539, 1704, 43), "repository source remainders")
need((hepta_counts["implementation_candidate"], hepta_counts["test_or_test_support_source"], hepta_counts["example_source"]) == (278, 275, 10), "Hepta source remainders")
coverage = {"schema": "hepta-full-source-coverage-batch24-v1", "source_commit": COMMIT, "source_tree": TREE, "prior_coverage_git_blob": PRIOR, "same_blob_inherited_count": 1143, "prior_root_review_git_blob": REVIEW, "new_full_read_count": 50, "new_full_lines": 20931, "new_full_bytes": 728233, "new_class_counts": dict(classes), "new_hepta_class_counts": dict(classes), "new_full_read_files": new, "current_reviewed_path_count": 1193, "current_reviewed_files": current, "root_formally_accepted_at_delivery": 1143, "new_50_root_review_pending": True, "remaining_repository_class_counts": repo_counts, "remaining_hepta_class_counts": hepta_counts, "hepta_directory_counts": directories, "scope": "50 ordinary source files fully read, exact union with ROOT accepted 1143 fixed9b849. 156 complete visible ranges; four rejected ranges have zero credit and exact replacements. Not whole-repository completion. dd25 accepted1145 and candidate1195 transfer remain separate.", "repository_code_executed": False, "tests_executed": False, "ref_updated": False}
write_json("CURRENT_COVERAGE.json", coverage)
write_json("RAW_SOURCE_REFERENCES.json", {"schema": "hepta-batch24-raw-source-references-v1", "repository": "TrillionniumFoundation/hepta-private-ci", "source_commit": COMMIT, "source_tree": TREE, "files": [{"path": f["path"], "local_path": str(ROOT / "sources" / f["path"]), "git_blob": f["git_blob"], "bytes": f["bytes"], "sha256": f["sha256"], "lines": f["lines"], "proof": "normal original Git fullfetch and exact local bytes; complete visible semantic ranges recorded separately"} for f in files], "file_count": 50, "total_bytes": 728233, "total_lines": 20931, "new_source_blobs_created": False})

live_review = read_json(ROOT / "LIVE_DD25_PRIOR_ROOT_REVIEW.actual.json", LIVE_REVIEW)
live_cov = read_json(BASE / "main_dd25_four_prompt_delta_v1/CURRENT_COVERAGE_DD25_CANDIDATE.json", "f31ccfd1b3a8a6ed917efcffad083ffa677c7423")
prior_transfer = read_json(ROOT / "BATCH23_DD25_TRANSFER.actual.json", "3e1e6a1cf82ea4873f03cea4166a20ca212a3ef6")
delta = read_json(ROOT / "DD25_TREE_TRANSITION_PROOF.actual.json", "290d327d44097f7da1f6ca7942a703872cadd311")
need(live_review["normal"] and live_review["checks"] == 164 and live_review["current_accepted_live_paths"] == 1145, "ROOT accepted live1145")
need(live_review["source_commit"] == LIVE_COMMIT and live_review["source_tree"] == LIVE_TREE, "live review versions")
need(delta["old_commit"] == COMMIT and delta["old_tree"] == TREE and delta["new_commit"] == LIVE_COMMIT and delta["new_tree"] == LIVE_TREE, "transition versions")
need(delta["changed_leaf_blobs"] == 4 and delta["new_or_removed_paths"] == 0 and len(delta["levels"]) == 4, "complete accepted transition frontier")
changed = {x["path"] for level in delta["levels"] for x in level["changed"] if x["new"]["type"] == "blob"}
need(len(changed) == 4 and not changed.intersection(selected), "none of fifty changed")
live_old = {f["path"]: f for f in live_cov["current_reviewed_files"]}
need(len(live_old) == 1095, "prior live1095")
previous_new = {f["path"]: f for f in prior["new_full_read_files"]}
transfer_rows = prior_transfer["paths"]
need(len(transfer_rows) == 50 and {f["path"] for f in transfer_rows} == set(previous_new), "accepted B23 exact fifty transfer")
need(prior_transfer["live_candidate_after_batch23"] == 1145 and prior_transfer["old_candidate_after_batch23"] == 1143, "accepted previous transfer totals")
for f in transfer_rows:
    path = f["path"]
    need(path not in live_old and path not in changed and f["old_git_blob"] == f["new_git_blob"] == tree[path]["sha"] == previous_new[path]["git_blob"], "prior transfer identity and uniqueness")
    live_old[path] = previous_new[path]
need(len(live_old) == 1145 and not set(live_old).intersection(selected), "live fifty disjoint")
for path, f in live_old.items():
    if path not in changed:
        need(f["git_blob"] == tree[path]["sha"], "live unchanged inherited identity")
mapping = {"schema": "hepta-batch24-dd25-same-blob-transfer-candidate-v1", "status": "candidate mapping only; ROOT acceptance required", "old_source_commit": COMMIT, "old_source_tree": TREE, "new_source_commit": LIVE_COMMIT, "new_source_tree": LIVE_TREE, "accepted_old_prior": 1143, "accepted_live_prior": 1145, "old_candidate_after_batch24": 1193, "live_candidate_after_batch24": 1195, "accepted_live_root_review_git_blob": LIVE_REVIEW, "accepted_live_initial_coverage_git_blob": "f31ccfd1b3a8a6ed917efcffad083ffa677c7423", "accepted_live_batch23_transfer_git_blob": "3e1e6a1cf82ea4873f03cea4166a20ca212a3ef6", "complete_tree_transition_proof_git_blob": "290d327d44097f7da1f6ca7942a703872cadd311", "changed_paths_excluded": sorted(changed), "paths": [{"path": f["path"], "old_git_blob": f["git_blob"], "new_git_blob": f["git_blob"], "bytes": f["bytes"], "sha256": f["sha256"], "lines": f["lines"], "fixed_batch24_full_read": True, "live_credit_pending_root": True} for f in new], "exact_new_path_count": 50, "source_or_ref_modified": False, "basis": "ROOT accepted complete four-level Git tree transition and prior B23 same-blob transfer. Explicit disjoint fifty mapping; no changed blob inherited automatically."}
need(len(set(live_old).union(selected)) == 1195, "live candidate exact union")
write_json("LIVE_DD25_SAME_BLOB_TRANSFER_CANDIDATE.json", mapping)

paths = next_selection["paths"]
need(len(paths) == len(set(paths)) == 50, "next unique fifty")
seen = {f["path"] for f in current}
next_rows = []
next_classes = Counter()
for path in paths:
    need(path not in seen and path in tree and path.endswith(".rs"), "next unread source " + path)
    entry = tree[path]
    next_rows.append({"path": path, "git_blob": entry["sha"], "bytes": entry["size"], "read_credit": 0})
    next_classes[source_class(path)] += 1
need(sum(f["bytes"] for f in next_rows) == 492474 == next_selection["total_bytes"], "next exact bytes")
need(dict(next_classes) == {"implementation_candidate": 30, "test_or_test_support_source": 20}, "next classes")
next_plan = {"schema": "hepta-batch25-fixed-next-scope-v1", "source_commit": COMMIT, "source_tree": TREE, "status": "identity preparation only; source semantics unread", "previous_paths_after_batch24_candidate": 1193, "previous_paths_formally_root_accepted": 1143, "batch24_root_review_pending": True, "file_count": 50, "total_bytes": 492474, "class_counts": dict(next_classes), "priorities": next_selection["priorities"], "source_semantics_unread": True, "files": next_rows, "execution_forbidden": ["project/tests/science/models/H/native/ref changes", "cryptanalysis or offensive reproduction"]}
write_json("NEXT_SCOPE_PLAN.json", next_plan)
matrix = ["# Batch24 全文阅读矩阵", "", "固定 9b849 原源，50 件完整语义阅读，156 个完整可见段；4 个截断段零信用并已补全。没有项目/测试/科学运行。", "", "| 文件 / 原 blob | 字节 / 行 | 完整段 | 语义摘要 |", "|---|---:|---|---|"]
for f in new:
    note = f["semantic_note"].replace("|", "/").replace("\n", " ")
    matrix.append("| " + f["path"] + " · " + f["git_blob"] + " | " + str(f["bytes"]) + " / " + str(f["lines"]) + " | " + ", ".join(f["read_ids"]) + " | " + note + " |")
write_bytes("SOURCE_REVIEW_MATRIX_ZH.md", ("\n".join(matrix) + "\n").encode("utf-8"))
result = {"schema": "hepta-batch24-metadata-validation-v1", "status": "PASS", "checks": CHECKS, "source_commit": COMMIT, "source_tree": TREE, "prior_root_accepted": 1143, "new_files": 50, "candidate_union": 1193, "bytes": 728233, "lines": 20931, "accepted_visible_segments": 156, "truncated_source_segments": 4, "truncated_source_credit": 0, "complete_replacement_segments": 4, "new_classes": dict(classes), "remaining_repository_class_counts": repo_counts, "remaining_hepta_class_counts": hepta_counts, "live_accepted_prior": 1145, "live_same_blob_candidate_union": 1195, "live_mapping_paths": 50, "next_unread_files": 50, "next_unread_bytes": 492474, "scope": "stdlib metadata byte/hash/line/range/set checks only; no semantic credit from execution", "project_source_executed": False, "project_tests_executed": False, "model_or_science_executed": False, "H_called": False, "git_refs_updated": False}
write_json("METADATA_VALIDATION.json", result)
print(json.dumps(result, ensure_ascii=False, separators=(",", ":")))
