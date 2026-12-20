"""Verify byte/range/set metadata only; never import or execute repository sources."""
import copy
import hashlib
import json
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parent
BASE = ROOT.parent
COMMIT = "9b849ab60cb26677831b3fcac409317093e9585e"
TREE = "87bc796d1993c52fb13ebd1a45edd7b0cc446af2"
PRIOR_BLOB = "7672f87a6309204e9044468919d83a4a00cca782"
REVIEW_BLOB = "b415c570dd4642e9e887ad89f20236d57d014a29"
CHECKS = 0

def need(value, message):
    global CHECKS
    CHECKS += 1
    if not value:
        raise ValueError(message)

def git_blob(data):
    return hashlib.sha1(b"blob " + str(len(data)).encode("ascii") + b"\0" + data).hexdigest()

def read_json(path, expected=None):
    data = path.read_bytes()
    if expected is not None:
        need(git_blob(data) == expected, "Git preimage " + str(path))
    return json.loads(data)

def write_bytes(name, data):
    path = ROOT / name
    if path.exists():
        need(path.read_bytes() == data, "existing output differs " + name)
    else:
        path.write_bytes(data)

def write_json(name, value):
    write_bytes(name, (json.dumps(value, ensure_ascii=False, indent=2) + "\n").encode("utf-8"))

prior = read_json(BASE / "batch_21_terminal_cell_training_consumers_9b849/CURRENT_COVERAGE.json", PRIOR_BLOB)
full = read_json(BASE / "batch_08_objective_artifact_plasticity_9b849/RECOVERY_INPUTS/FULL_TREE_9B849.json", "dd2065c4d76fe919e0f649046336ae1fd76b380a")
selection = read_json(ROOT / "SELECTION.json", "49d5932425b3988cc31da76155b16b147f7c6f64")
review = read_json(ROOT / "PRIOR_ROOT_REVIEW.actual.json", REVIEW_BLOB)
parent = read_json(ROOT / "PARENT_REVIEW_PRIOR_COVERAGE.json")
identities = read_json(ROOT / "SOURCE_IDENTITIES.json")
segments = read_json(ROOT / "READ_SEGMENTS.json")
rejected = read_json(ROOT / "REJECTED_READ_SEGMENTS.json")
notes = read_json(ROOT / "SOURCE_READ_NOTES.json")
fetches = read_json(ROOT / "SOURCE_FETCH_PROOF.json")
crossrefs = read_json(ROOT / "CROSS_CHAIN_REFERENCES.json")
cross_input = read_json(ROOT / "CROSS_REFERENCE_SOURCE_IDENTITIES.json")
findings = read_json(ROOT / "CROSS_CHAIN_FINDINGS.json")
next_selection = read_json(ROOT / "NEXT_SCOPE_SELECTION.json")
read_json(ROOT / "READ_PROGRESS_027.json", "dbe9c56efcfd99cb474c0aac0304a54b12a3328a")
need(full["complete"] and full["commit"] == COMMIT and full["root_tree"] == TREE, "fixed full tree")
for item in (prior, selection, identities, cross_input, findings):
    need(item["source_commit"] == COMMIT and item["source_tree"] == TREE, "fixed source metadata")
need(review["normal"] and review["checks"] == 1215 and review["cumulative_accepted_paths"] == 1043, "ROOT prior acceptance")
need(review["fixed_commit"] == COMMIT and review["fixed_tree"] == TREE, "ROOT accepted fixed identity")
need(parent["previous_coverage"] == 1043 and parent["prior_coverage_git_blob"] == PRIOR_BLOB and parent["root_review_git_blob"] == REVIEW_BLOB, "parent bindings")
need(identities["root_accepted_at_start"] == 993 and identities["root_accepted_at_freeze"] == 1043, "acceptance chronology")
tree = {e["path"]: e for e in full["entries"] if e["type"] == "blob"}
need(len(tree) == 12636, "fixed full file count")
old = prior["current_reviewed_files"]
old_map = {x["path"]: x for x in old}
need(len(old) == len(old_map) == 1043, "prior 1043 unique")
for row in old:
    entry = tree[row["path"]]
    need(row["git_blob"] == entry["sha"] and row["bytes"] == entry["size"], "unchanged inherited " + row["path"])
selected = {x["path"]: x for x in selection["files"]}
files = identities["files"]
need(len(files) == len(selected) == 50 and {x["path"] for x in files} == set(selected), "fixed 50")
need(not set(old_map).intersection(selected), "no inherited duplicates")
need(len(segments) == len({s["id"] for s in segments}) == 69, "69 complete segments")
need(rejected == [], "no rejected or truncated source segment")
need({s["id"] for s in segments} == {"b22r" + str(i).zfill(3) for i in range(1, 70)}, "exact segment IDs")
note_map = {n["path"]: n for n in notes}
fetch_map = {f["path"]: f for f in fetches["files"]}
need(len(notes) == len(note_map) == 50 and set(note_map) == set(selected), "50 notes")
need(len(fetches["files"]) == len(fetch_map) == 50 and set(fetch_map) == set(selected), "50 fetch proofs")
new = []
classes = Counter()
for f in files:
    path = f["path"]
    entry = tree[path]
    data = (ROOT / "sources" / path).read_bytes()
    lines = len(data.decode("utf-8").splitlines())
    need(len(data) == f["bytes"] == selected[path]["bytes"] == entry["size"], "source bytes " + path)
    need(git_blob(data) == f["git_blob"] == selected[path]["git_blob"] == entry["sha"], "source Git " + path)
    need(hashlib.sha256(data).hexdigest() == f["sha256"] and lines == f["lines"], "source SHA/lines " + path)
    need(f["semantic_read_complete"] and f["read_credit"] == 1 and f["local_exact"] and f["normal_full_git_fetch"], "source read flags")
    proof = fetch_map[path]
    need(proof["normal_tool_return"] and not proof["isError"] and proof["full_content_received"] and proof["full_content_equal_materialized_source"], "normal fetch")
    need(proof["git_blob"] == f["git_blob"] and proof["sha256"] == f["sha256"] and proof["bytes"] == f["bytes"], "fetch identity")
    own = sorted((s for s in segments if s["path"] == path), key=lambda s: s["start_line"])
    position = 1
    for s in own:
        need(s["display_complete"] and s["model_read_complete"] and s["read_credit"] == 1 and s["git_blob"] == f["git_blob"], "visible segment")
        need(s["start_line"] == position and s["end_line"] >= position and s["total_file_lines"] == lines and s["source_bytes"] == len(data), "contiguous segment")
        position = s["end_line"] + 1
    need(position == lines + 1 and f["accepted_segment_ids"] == [s["id"] for s in own], "complete file")
    note = note_map[path]
    need(note["git_blob"] == f["git_blob"] and note["semantic_read_complete"] and note["finding"] and note["references"], "semantic note")
    for r in note["references"]:
        need(1 <= r["start"] <= r["end"] <= lines, "semantic reference range")
    parsed = Path(path)
    cl = "example_source" if "examples" in parsed.parts else "test_or_test_support_source" if "tests" in parsed.parts or "tests" in parsed.stem or "test_support" in parsed.stem else "implementation_candidate"
    need(path.startswith("codex-rs/hepta-") and path.endswith(".rs"), "ordinary Hepta Rust path")
    classes[cl] += 1
    new.append({"path": path, "bytes": len(data), "sha256": f["sha256"], "git_blob": f["git_blob"], "lines": lines, "class": cl, "hepta": True, "scope": "full_source_semantic_read_batch22_fixed_9b849", "read_ids": [s["id"] for s in own], "read_ranges": [[s["start_line"], s["end_line"]] for s in own], "semantic_note": note["finding"], "references": note["references"], "local_exact": True, "normal_full_git_fetch": True})
need(sum(x["bytes"] for x in new) == 385992 and sum(x["lines"] for x in new) == 10918, "new totals")
need(dict(classes) == {"implementation_candidate": 22, "test_or_test_support_source": 28}, "class totals")
need(identities["semantic_read_complete"] and not identities["repository_code_executed"], "execution flags")

cross_rows = cross_input["files"]
need(len(cross_rows) == len({x["path"] for x in cross_rows}) == 3 and len(crossrefs["references"]) == 7, "three old files seven ranges")
for f in cross_rows:
    path = f["path"]
    data = (ROOT / "cross_reference_sources" / path).read_bytes()
    need(path in old_map and path not in selected and f["git_blob"] == old_map[path]["git_blob"] == tree[path]["sha"] == git_blob(data), "cross old source Git")
    need(len(data) == f["bytes"] == tree[path]["size"] and hashlib.sha256(data).hexdigest() == f["sha256"] and len(data.decode("utf-8").splitlines()) == f["lines"], "cross source identity")
    need(f["new_coverage_credit"] == 0 and f["normal_full_git_fetch"], "cross zero credit")
cross_map = {x["path"]: x for x in cross_rows}
for r in crossrefs["references"]:
    f = cross_map[r["path"]]
    need(r["git_blob"] == f["git_blob"] and r["read_credit"] == 0 and r["display_complete"] and r["model_read_complete"], "cross visible")
    need(r["total_file_lines"] == f["lines"] and 1 <= r["start"] <= r["end"] <= f["lines"], "cross range")
references = {x["path"]: x for x in new + cross_rows}
need(findings["new_functional_gaps"] == 1 and sum(bool(x["new_functional_gap"]) for x in findings["findings"]) == 1, "one new functional finding")
for finding in findings["findings"]:
    for r in finding["references"]:
        f = references[r["path"]]
        need(r["git_blob"] == f["git_blob"], "finding identity")
        for lo, hi in r["ranges"]:
            need(1 <= lo <= hi <= f["lines"], "finding range")
current = sorted(copy.deepcopy(old) + new, key=lambda x: x["path"])
need(len(current) == len({x["path"] for x in current}) == 1093, "exact candidate union")
repo_counts = copy.deepcopy(prior["remaining_repository_class_counts"])
hepta_counts = copy.deepcopy(prior["remaining_hepta_class_counts"])
directories = copy.deepcopy(prior["hepta_directory_counts"])
for cl, amount in classes.items():
    repo_counts[cl] -= amount
    hepta_counts[cl] -= amount
    need(repo_counts[cl] >= 0 and hepta_counts[cl] >= 0, "remaining classes nonnegative")
for f in new:
    unread = directories["/".join(f["path"].split("/")[:2])]["unread"]
    unread[f["class"]] -= 1
    need(unread[f["class"]] >= 0, "remaining directory nonnegative")
for counts in directories.values():
    counts["unread"] = {k: v for k, v in counts["unread"].items() if v}
need(sum(repo_counts.values()) == 11543, "remaining all paths")
need((repo_counts["implementation_candidate"], repo_counts["test_or_test_support_source"], repo_counts["example_source"]) == (3574, 1768, 44), "remaining repo classes")
need((hepta_counts["implementation_candidate"], hepta_counts["test_or_test_support_source"], hepta_counts["example_source"]) == (313, 339, 11), "remaining Hepta classes")
coverage = {"schema": "hepta-full-source-coverage-batch22-v1", "source_commit": COMMIT, "source_tree": TREE, "prior_coverage_git_blob": PRIOR_BLOB, "same_blob_inherited_count": 1043, "prior_root_review_git_blob": REVIEW_BLOB, "new_full_read_count": 50, "new_full_lines": 10918, "new_full_bytes": 385992, "new_class_counts": dict(classes), "new_hepta_class_counts": dict(classes), "new_full_read_files": new, "current_reviewed_path_count": 1093, "current_reviewed_files": current, "root_formally_accepted_at_delivery": 1043, "new_50_root_review_pending": True, "remaining_repository_class_counts": repo_counts, "remaining_hepta_class_counts": hepta_counts, "hepta_directory_counts": directories, "scope": "50 ordinary files fully read; exact union with accepted 1043. Three prior-source cross references add zero coverage. Not whole-repository completion; live dd25 delta is a separate unread follow-up.", "repository_code_executed": False, "tests_executed": False, "ref_updated": False}
write_json("CURRENT_COVERAGE.json", coverage)
raw = {"schema": "hepta-batch22-raw-source-references-v1", "repository": "TrillionniumFoundation/hepta-private-ci", "source_commit": COMMIT, "source_tree": TREE, "files": [{"path": f["path"], "local_path": str(ROOT / "sources" / f["path"]), "git_blob": f["git_blob"], "bytes": f["bytes"], "sha256": f["sha256"], "lines": f["lines"], "proof": "normal original Git fullfetch and exact local bytes; semantic complete visible ranges recorded separately"} for f in files], "file_count": 50, "total_bytes": 385992, "total_lines": 10918, "new_source_blobs_created": False}
write_json("RAW_SOURCE_REFERENCES.json", raw)
paths = next_selection["paths"]
need(len(paths) == len(set(paths)) == 50, "next unique 50")
seen = {x["path"] for x in current}
next_rows = []
for path in paths:
    need(path not in seen and path in tree and path.endswith(".rs"), "next ordinary unread " + path)
    entry = tree[path]
    next_rows.append({"path": path, "git_blob": entry["sha"], "bytes": entry["size"], "read_credit": 0})
need(sum(r["bytes"] for r in next_rows) == 498116 == next_selection["total_bytes"], "next exact bytes")
next_plan = {"schema": "hepta-batch23-fixed-next-scope-v1", "source_commit": COMMIT, "source_tree": TREE, "status": "identity preparation only; unread; ROOT live-main four-file delta has priority before this menu", "previous_paths_after_batch22_candidate": 1093, "previous_paths_formally_root_accepted": 1043, "batch22_root_review_pending": True, "file_count": 50, "total_bytes": 498116, "priorities": next_selection["priorities"], "source_semantics_unread": True, "files": next_rows, "execution_forbidden": ["project/tests/science/models/H/native/ref changes", "cryptanalysis or offensive reproduction"]}
write_json("NEXT_SCOPE_PLAN.json", next_plan)
matrix = ["# Batch22 全文阅读矩阵", "", "固定 9b849 原源，50 件完整语义阅读。项目/测试/科学未执行；路径分类不改变 fixture/production 的实际范围。", "", "| 文件 / 原 blob | 字节 / 行 | 完整可见段 | 语义摘要 |", "|---|---:|---|---|"]
for f in new:
    note = f["semantic_note"].replace("|", "/").replace("\n", " ")
    matrix.append("| " + f["path"] + " · " + f["git_blob"] + " | " + str(f["bytes"]) + " / " + str(f["lines"]) + " | " + ", ".join(f["read_ids"]) + " | " + note + " |")
write_bytes("SOURCE_REVIEW_MATRIX_ZH.md", ("\n".join(matrix) + "\n").encode("utf-8"))
result = {"schema": "hepta-batch22-metadata-validation-v1", "status": "PASS", "checks": CHECKS, "source_commit": COMMIT, "source_tree": TREE, "prior_root_accepted": 1043, "new_files": 50, "candidate_union": 1093, "bytes": 385992, "lines": 10918, "accepted_visible_segments": 69, "truncated_segments": 0, "truncated_credit": 0, "old_cross_reference_files": 3, "old_cross_reference_ranges": 7, "old_cross_reference_credit": 0, "new_classes": dict(classes), "remaining_repository_class_counts": repo_counts, "remaining_hepta_class_counts": hepta_counts, "next_unread_files": 50, "next_unread_bytes": 498116, "scope": "stdlib metadata byte/hash/range/set checks only; execution produces no semantic credit", "project_source_executed": False, "project_tests_executed": False, "model_or_science_executed": False, "H_called": False, "git_refs_updated": False}
write_json("METADATA_VALIDATION.json", result)
print(json.dumps(result, ensure_ascii=False, separators=(",", ":")))
