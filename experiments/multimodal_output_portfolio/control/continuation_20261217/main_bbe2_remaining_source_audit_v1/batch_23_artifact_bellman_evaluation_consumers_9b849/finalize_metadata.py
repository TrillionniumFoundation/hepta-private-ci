"""Byte, line-span and set metadata only; never import repository source."""
import copy
import hashlib
import json
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parent
BASE = ROOT.parent
COMMIT = "9b849ab60cb26677831b3fcac409317093e9585e"
TREE = "87bc796d1993c52fb13ebd1a45edd7b0cc446af2"
PRIOR = "33435ab690abf410bef487a320d29f1899610c11"
REVIEW = "6c0c427403ac4417a4441f5f4d389a1697f78207"
SELECTION = "17f469b78fb32237b2f7ad8b5aed414c8f98b585"
LIVE_COMMIT = "dd25ea192c1be82044066706d38d894f74865ee6"
LIVE_TREE = "7dbed7e359f00a64af682449c248624fe734c2d7"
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

prior = read_json(BASE / "batch_22_shadow_training_owner_current_9b849/CURRENT_COVERAGE.json", PRIOR)
full = read_json(BASE / "batch_08_objective_artifact_plasticity_9b849/RECOVERY_INPUTS/FULL_TREE_9B849.json", "dd2065c4d76fe919e0f649046336ae1fd76b380a")
selection = read_json(ROOT / "SELECTION.json", SELECTION)
review = read_json(ROOT / "PRIOR_ROOT_REVIEW.actual.json", REVIEW)
parent = read_json(ROOT / "PARENT_REVIEW_PRIOR_COVERAGE.json")
identities = read_json(ROOT / "SOURCE_IDENTITIES.json")
segments = read_json(ROOT / "READ_SEGMENTS.json")
rejected = read_json(ROOT / "REJECTED_READ_SEGMENTS.json")
notes = read_json(ROOT / "SOURCE_READ_NOTES.json")
fetches = read_json(ROOT / "SOURCE_FETCH_PROOF.json")
cross = read_json(ROOT / "CROSS_REFERENCE_IDENTITIES.json")
findings = read_json(ROOT / "CROSS_CHAIN_FINDINGS.json")
next_selection = read_json(ROOT / "NEXT_SCOPE_SELECTION.json")
progress = read_json(ROOT / "READ_PROGRESS_012.json", "ff076ad4131e90e92dc2df70cad076825fe76f97")
need(full["complete"] and full["commit"] == COMMIT and full["root_tree"] == TREE, "complete fixed tree")
for item in (prior, selection, identities, cross, findings):
    need(item["source_commit"] == COMMIT and item["source_tree"] == TREE, "fixed source metadata")
need(review["normal"] and review["checks"] == 993 and review["cumulative_accepted_paths"] == 1093, "ROOT accepted 1093")
need(review["fixed_commit"] == COMMIT and review["fixed_tree"] == TREE, "ROOT fixed source")
need(parent["previous_coverage"] == 1093 and parent["prior_coverage_git_blob"] == PRIOR and parent["root_review_git_blob"] == REVIEW, "prior bindings")
need(identities["root_accepted_at_start"] == identities["root_accepted_at_freeze"] == 1093, "fixed acceptance chronology")
need(progress["complete_files"] == 12, "historical progress remains partial")
tree = {e["path"]: e for e in full["entries"] if e["type"] == "blob"}
need(len(tree) == 12636, "full fixed file count")
old = prior["current_reviewed_files"]
old_map = {f["path"]: f for f in old}
need(len(old) == len(old_map) == 1093, "prior unique paths")
for f in old:
    entry = tree[f["path"]]
    need(f["git_blob"] == entry["sha"] and f["bytes"] == entry["size"], "inherited old identity " + f["path"])
selected = {f["path"]: f for f in selection["files"]}
files = identities["files"]
need(len(files) == len(selected) == 50 and {f["path"] for f in files} == set(selected), "fixed fifty")
need(not set(old_map).intersection(selected), "no duplicate inherited credit")
need(len(segments) == len({s["id"] for s in segments}) == 94, "94 complete visible segments")
need({s["id"] for s in segments} == {"b23r" + str(i).zfill(3) for i in range(1, 95)}, "exact segment identities")
need(rejected == [], "zero source truncated or rejected segments")
note_map = {n["path"]: n for n in notes}
fetch_map = {f["path"]: f for f in fetches["files"]}
need(len(notes) == len(note_map) == 50 and set(note_map) == set(selected), "fifty semantic notes")
need(len(fetches["files"]) == len(fetch_map) == 50 and set(fetch_map) == set(selected), "fifty normal fetch proofs")
new = []
classes = Counter()
for f in files:
    path = f["path"]
    entry = tree[path]
    data = (ROOT / "sources" / path).read_bytes()
    lines = len(data.decode("utf-8").splitlines())
    need(len(data) == f["bytes"] == selected[path]["bytes"] == entry["size"], "source size " + path)
    need(git_blob(data) == f["git_blob"] == selected[path]["git_blob"] == entry["sha"], "source Git " + path)
    need(hashlib.sha256(data).hexdigest() == f["sha256"] and lines == f["lines"], "source SHA/lines " + path)
    need(f["semantic_read_complete"] and f["read_credit"] == 1 and f["local_exact"] and f["normal_full_git_fetch"], "full read flags")
    proof = fetch_map[path]
    need(proof["normal_tool_return"] and not proof["isError"] and proof["full_content_received"] and proof["full_content_equal_materialized_source"], "normal original source fetch")
    need(proof["git_blob"] == f["git_blob"] and proof["bytes"] == f["bytes"] and proof["sha256"] == f["sha256"], "fetch identity")
    own = sorted((s for s in segments if s["path"] == path), key=lambda s: s["start_line"])
    position = 1
    for s in own:
        need(s["display_complete"] and s["model_read_complete"] and s["read_credit"] == 1 and s["git_blob"] == f["git_blob"], "complete semantic range")
        need(s["start_line"] == position and s["end_line"] >= position and s["total_file_lines"] == lines and s["source_bytes"] == len(data), "contiguous range")
        position = s["end_line"] + 1
    need(position == lines + 1 and f["accepted_segment_ids"] == [s["id"] for s in own], "full file range union")
    note = note_map[path]
    need(note["semantic_read_complete"] and note["git_blob"] == f["git_blob"] and note["finding"] and note["references"], "file semantic note")
    for r in note["references"]:
        need(1 <= r["start"] <= r["end"] <= lines, "note range")
    cl = source_class(path)
    need(path.startswith("codex-rs/hepta-") and path.endswith(".rs"), "ordinary Rust source")
    classes[cl] += 1
    new.append({"path": path, "bytes": len(data), "sha256": f["sha256"], "git_blob": f["git_blob"], "lines": lines, "class": cl, "hepta": True, "scope": "full_source_semantic_read_batch23_fixed_9b849", "read_ids": [s["id"] for s in own], "read_ranges": [[s["start_line"], s["end_line"]] for s in own], "semantic_note": note["finding"], "references": note["references"], "local_exact": True, "normal_full_git_fetch": True})
need(sum(f["bytes"] for f in new) == 498116 and sum(f["lines"] for f in new) == 14375, "new exact totals")
need(dict(classes) == {"test_or_test_support_source": 49, "example_source": 1}, "new classification")
need(identities["semantic_read_complete"] and not identities["repository_code_executed"], "execution boundary")
need(len(cross["files"]) == 1 and cross["new_coverage_credit"] == 0, "one zero-credit cross doc")
references = {f["path"]: f for f in new}
for f in cross["files"]:
    path = f["path"]
    data = (ROOT / f["local_file"]).read_bytes()
    need(path not in selected and git_blob(data) == f["git_blob"] == tree[path]["sha"], "cross identity")
    need(len(data) == f["bytes"] == tree[path]["size"] and f["full_text_read"] and f["normal_full_git_fetch_file"] and f["new_coverage_credit"] == 0, "cross scope")
    references[path] = dict(f, lines=len(data.decode("utf-8").splitlines()))
need(findings["new_functional_gaps"] == 1 and sum(bool(f["new_functional_gap"]) for f in findings["findings"]) == 1, "one static functional design")
need(findings["functional_gap_runtime_verifications"] == 0, "no native verification claim")
for finding in findings["findings"]:
    for r in finding["references"]:
        f = references[r["path"]]
        need(r["git_blob"] == f["git_blob"], "finding pinned reference")
        for lo, hi in r["ranges"]:
            need(1 <= lo <= hi <= f["lines"], "finding line range")

current = sorted(copy.deepcopy(old) + new, key=lambda f: f["path"])
need(len(current) == len({f["path"] for f in current}) == 1143, "candidate exact union")
repo_counts = copy.deepcopy(prior["remaining_repository_class_counts"])
hepta_counts = copy.deepcopy(prior["remaining_hepta_class_counts"])
directories = copy.deepcopy(prior["hepta_directory_counts"])
for cl, n in classes.items():
    repo_counts[cl] -= n
    hepta_counts[cl] -= n
    need(repo_counts[cl] >= 0 and hepta_counts[cl] >= 0, "nonnegative remaining classes")
for f in new:
    remaining = directories["/".join(f["path"].split("/")[:2])]["unread"]
    remaining[f["class"]] -= 1
    need(remaining[f["class"]] >= 0, "nonnegative directory remainder")
for counts in directories.values():
    counts["unread"] = {k: v for k, v in counts["unread"].items() if v}
need(sum(repo_counts.values()) == 11493, "remaining file total")
need((repo_counts["implementation_candidate"], repo_counts["test_or_test_support_source"], repo_counts["example_source"]) == (3574, 1719, 43), "remaining repository source classes")
need((hepta_counts["implementation_candidate"], hepta_counts["test_or_test_support_source"], hepta_counts["example_source"]) == (313, 290, 10), "remaining Hepta source classes")
coverage = {"schema": "hepta-full-source-coverage-batch23-v1", "source_commit": COMMIT, "source_tree": TREE, "prior_coverage_git_blob": PRIOR, "same_blob_inherited_count": 1093, "prior_root_review_git_blob": REVIEW, "new_full_read_count": 50, "new_full_lines": 14375, "new_full_bytes": 498116, "new_class_counts": dict(classes), "new_hepta_class_counts": dict(classes), "new_full_read_files": new, "current_reviewed_path_count": 1143, "current_reviewed_files": current, "root_formally_accepted_at_delivery": 1093, "new_50_root_review_pending": True, "remaining_repository_class_counts": repo_counts, "remaining_hepta_class_counts": hepta_counts, "hepta_directory_counts": directories, "scope": "50 ordinary files fully read, exact union with ROOT accepted 1093 fixed9b849. One additional Cargo manifest cross-reference gives zero credit. Not whole-repository completion. dd25 accepted1095 and candidate1145 transfer remain separate.", "repository_code_executed": False, "tests_executed": False, "ref_updated": False}
write_json("CURRENT_COVERAGE.json", coverage)
raw = {"schema": "hepta-batch23-raw-source-references-v1", "repository": "TrillionniumFoundation/hepta-private-ci", "source_commit": COMMIT, "source_tree": TREE, "files": [{"path": f["path"], "local_path": str(ROOT / "sources" / f["path"]), "git_blob": f["git_blob"], "bytes": f["bytes"], "sha256": f["sha256"], "lines": f["lines"], "proof": "normal original Git fullfetch and exact local bytes; complete visible semantic ranges recorded separately"} for f in files], "file_count": 50, "total_bytes": 498116, "total_lines": 14375, "new_source_blobs_created": False}
write_json("RAW_SOURCE_REFERENCES.json", raw)

live_review = read_json(ROOT / "LIVE_DD25_ROOT_REVIEW.actual.json", "ed7a2a3849c679a78664614a9dfa4a502ab26f38")
live_cov = read_json(BASE / "main_dd25_four_prompt_delta_v1/CURRENT_COVERAGE_DD25_CANDIDATE.json", "f31ccfd1b3a8a6ed917efcffad083ffa677c7423")
delta = read_json(ROOT / "DD25_TREE_TRANSITION_PROOF.actual.json", "290d327d44097f7da1f6ca7942a703872cadd311")
need(live_review["normal"] and live_review["new_source_accepted_paths"] == 1095 and live_review["checks"] == 4032, "ROOT accepted live1095")
need(live_review["old_commit"] == COMMIT and live_review["new_commit"] == LIVE_COMMIT and live_review["new_tree"] == LIVE_TREE, "live review versions")
need(delta["old_commit"] == COMMIT and delta["old_tree"] == TREE and delta["new_commit"] == LIVE_COMMIT and delta["new_tree"] == LIVE_TREE, "tree transition identity")
need(delta["changed_leaf_blobs"] == 4 and delta["new_or_removed_paths"] == 0 and len(delta["levels"]) == 4, "complete accepted transition frontier")
changed = {x["path"] for level in delta["levels"] for x in level["changed"] if x["new"]["type"] == "blob"}
need(len(changed) == 4 and not changed.intersection(selected), "none of fifty changed")
live_old = {f["path"]: f for f in live_cov["current_reviewed_files"]}
need(len(live_old) == 1095 and not set(live_old).intersection(selected), "live fifty distinct")
for path, f in live_old.items():
    if path not in changed:
        need(f["git_blob"] == tree[path]["sha"], "live unchanged inherited identity")
mapping = {"schema": "hepta-batch23-dd25-same-blob-transfer-candidate-v1", "status": "candidate mapping only; ROOT acceptance required", "old_source_commit": COMMIT, "old_source_tree": TREE, "new_source_commit": LIVE_COMMIT, "new_source_tree": LIVE_TREE, "accepted_old_prior": 1093, "accepted_live_prior": 1095, "old_candidate_after_batch23": 1143, "live_candidate_after_batch23": 1145, "accepted_live_root_review_git_blob": "ed7a2a3849c679a78664614a9dfa4a502ab26f38", "accepted_live_coverage_git_blob": "f31ccfd1b3a8a6ed917efcffad083ffa677c7423", "complete_tree_transition_proof_git_blob": "290d327d44097f7da1f6ca7942a703872cadd311", "changed_paths_excluded": sorted(changed), "paths": [{"path": f["path"], "old_git_blob": f["git_blob"], "new_git_blob": f["git_blob"], "bytes": f["bytes"], "sha256": f["sha256"], "lines": f["lines"], "fixed_batch23_full_read": True, "live_credit_pending_root": True} for f in new], "exact_new_path_count": 50, "source_or_ref_modified": False, "basis": "ROOT accepted complete four-level Git tree transition; all nonchanged leaf subtrees retain byte identity. Explicit disjoint fifty mapping, no changed old blob inherited blindly."}
need(len(set(live_old).union(selected)) == 1145, "live candidate exact union")
write_json("LIVE_DD25_SAME_BLOB_TRANSFER_CANDIDATE.json", mapping)

paths = next_selection["paths"]
need(len(paths) == len(set(paths)) == 50, "next fifty unique")
seen = {f["path"] for f in current}
next_rows = []
next_classes = Counter()
for path in paths:
    need(path not in seen and path in tree and path.endswith(".rs"), "next unread source " + path)
    entry = tree[path]
    next_rows.append({"path": path, "git_blob": entry["sha"], "bytes": entry["size"], "read_credit": 0})
    next_classes[source_class(path)] += 1
need(sum(f["bytes"] for f in next_rows) == 728233 == next_selection["total_bytes"], "next exact bytes")
need(dict(next_classes) == {"implementation_candidate": 35, "test_or_test_support_source": 15}, "next classes")
next_plan = {"schema": "hepta-batch24-fixed-next-scope-v1", "source_commit": COMMIT, "source_tree": TREE, "status": "identity preparation only; source semantics unread", "previous_paths_after_batch23_candidate": 1143, "previous_paths_formally_root_accepted": 1093, "batch23_root_review_pending": True, "file_count": 50, "total_bytes": 728233, "class_counts": dict(next_classes), "priorities": next_selection["priorities"], "source_semantics_unread": True, "files": next_rows, "execution_forbidden": ["project/tests/science/models/H/native/ref changes", "cryptanalysis or offensive reproduction"]}
write_json("NEXT_SCOPE_PLAN.json", next_plan)
matrix = ["# Batch23 全文阅读矩阵", "", "固定 9b849 原源，50 件完整语义阅读，94 个完整可见段。没有项目/测试/科学运行。", "", "| 文件 / 原 blob | 字节 / 行 | 完整段 | 语义摘要 |", "|---|---:|---|---|"]
for f in new:
    note = f["semantic_note"].replace("|", "/").replace("\n", " ")
    matrix.append("| " + f["path"] + " · " + f["git_blob"] + " | " + str(f["bytes"]) + " / " + str(f["lines"]) + " | " + ", ".join(f["read_ids"]) + " | " + note + " |")
write_bytes("SOURCE_REVIEW_MATRIX_ZH.md", ("\n".join(matrix) + "\n").encode("utf-8"))
result = {"schema": "hepta-batch23-metadata-validation-v1", "status": "PASS", "checks": CHECKS, "source_commit": COMMIT, "source_tree": TREE, "prior_root_accepted": 1093, "new_files": 50, "candidate_union": 1143, "bytes": 498116, "lines": 14375, "accepted_visible_segments": 94, "truncated_source_segments": 0, "truncated_source_credit": 0, "cross_reference_files": 1, "cross_reference_credit": 0, "new_classes": dict(classes), "remaining_repository_class_counts": repo_counts, "remaining_hepta_class_counts": hepta_counts, "live_accepted_prior": 1095, "live_same_blob_candidate_union": 1145, "live_mapping_paths": 50, "next_unread_files": 50, "next_unread_bytes": 728233, "scope": "stdlib metadata byte/hash/line/range/set checks only; no semantic credit from execution", "project_source_executed": False, "project_tests_executed": False, "model_or_science_executed": False, "H_called": False, "git_refs_updated": False}
write_json("METADATA_VALIDATION.json", result)
print(json.dumps(result, ensure_ascii=False, separators=(",", ":")))
