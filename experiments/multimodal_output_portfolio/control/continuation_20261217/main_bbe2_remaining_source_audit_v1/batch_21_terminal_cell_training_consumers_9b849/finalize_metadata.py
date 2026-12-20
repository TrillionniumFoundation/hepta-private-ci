"""Validate audit metadata and exact source bytes only. No repository imports or execution."""
import copy
import hashlib
import json
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parent
BASE = ROOT.parent
COMMIT = "9b849ab60cb26677831b3fcac409317093e9585e"
TREE = "87bc796d1993c52fb13ebd1a45edd7b0cc446af2"
PRIOR_BLOB = "85f76951249456444dde2c68d5cd667422d2922c"
REVIEW_BLOB = "d92166904060ad11e89e7393031071db6889e47b"
CHECKS = 0

def need(condition, message):
    global CHECKS
    CHECKS += 1
    if not condition:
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
        if path.read_bytes() != data:
            raise ValueError("existing metadata differs " + name)
    else:
        path.write_bytes(data)

def write_json(name, value):
    write_bytes(name, (json.dumps(value, ensure_ascii=False, indent=2) + "\n").encode("utf-8"))

prior = read_json(BASE / "batch_20_native_agentd_learning_consumers_9b849/CURRENT_COVERAGE.json", PRIOR_BLOB)
full = read_json(BASE / "batch_08_objective_artifact_plasticity_9b849/RECOVERY_INPUTS/FULL_TREE_9B849.json", "dd2065c4d76fe919e0f649046336ae1fd76b380a")
selection = read_json(ROOT / "SELECTION.json", "341c0bd52f2fed54e30907642e81bc783f117e4a")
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
need(full["complete"] and full["commit"] == COMMIT and full["root_tree"] == TREE, "full tree identity")
need(prior["source_commit"] == COMMIT and prior["source_tree"] == TREE, "prior fixed identity")
need(selection["source_commit"] == COMMIT and selection["source_tree"] == TREE, "selection fixed identity")
need(identities["source_commit"] == COMMIT and identities["source_tree"] == TREE, "new fixed identity")
need(review["normal"] and review["checks"] == 1191 and review["cumulative_accepted_paths"] == 993, "ROOT actual acceptance")
need(parent["previous_coverage"] == 993 and parent["root_review_git_blob"] == REVIEW_BLOB and parent["prior_coverage_git_blob"] == PRIOR_BLOB, "parent identity")
need(identities["root_accepted_at_start"] == 943 and identities["root_accepted_at_freeze"] == 993, "acceptance chronology")
tree = {e["path"]: e for e in full["entries"] if e["type"] == "blob"}
need(len(tree) == 12636, "full file count")
old = prior["current_reviewed_files"]
need(len(old) == 993 and len({x["path"] for x in old}) == 993, "prior unique paths")
for row in old:
    entry = tree[row["path"]]
    need(row["git_blob"] == entry["sha"] and row["bytes"] == entry["size"], "unchanged inherited " + row["path"])
selected = {x["path"]: x for x in selection["files"]}
files = identities["files"]
need(len(files) == 50 and len(selected) == 50 and {x["path"] for x in files} == set(selected), "fixed 50")
need(not {x["path"] for x in old}.intersection(selected), "no inherited duplicates")
need(len(segments) == 122 and len({s["id"] for s in segments}) == 122, "122 complete unique segments")
need(len(rejected) == 2 and {r["id"] for r in rejected} == {"b21r065", "b21r066"}, "two rejected ranges")
for r in rejected:
    need(r["read_credit"] == 0 and not r["display_complete"] and not r["model_read_complete"], "truncation zero credit")
    need(r["path"] == "codex-rs/hepta-neuron/src/cell_tests.rs" and r["git_blob"] == selected[r["path"]]["git_blob"], "rejected source identity")
need([(r["start_line"], r["end_line"]) for r in rejected] == [(401, 600), (601, 845)], "rejected ranges exact")
segment_map = {s["id"]: s for s in segments}
need(not {"b21r065", "b21r066"}.intersection(segment_map), "no rejected accepted")
for segment_id, bounds in [("b21r067", (401, 550)), ("b21r068", (551, 700)), ("b21r069", (701, 845))]:
    s = segment_map[segment_id]
    need((s["start_line"], s["end_line"]) == bounds and s["path"] == rejected[0]["path"], "replacement exact")
note_map = {n["path"]: n for n in notes}
fetch_map = {f["path"]: f for f in fetches["files"]}
need(len(notes) == 50 and len(note_map) == 50 and set(note_map) == set(selected), "notes coverage")
need(len(fetches["files"]) == 50 and set(fetch_map) == set(selected), "normal fetch coverage")
new = []
classes = Counter()
for f in files:
    path = f["path"]
    entry = tree[path]
    data = (ROOT / "sources" / path).read_bytes()
    count = len(data.decode("utf-8").splitlines())
    need(len(data) == entry["size"] == f["bytes"] == selected[path]["bytes"], "source size " + path)
    need(git_blob(data) == entry["sha"] == f["git_blob"] == selected[path]["git_blob"], "source Git " + path)
    need(hashlib.sha256(data).hexdigest() == f["sha256"] and count == f["lines"], "source SHA/lines " + path)
    need(f["semantic_read_complete"] and f["read_credit"] == 1 and f["local_exact"] and f["normal_full_git_fetch"], "read flags " + path)
    proof = fetch_map[path]
    need(proof["normal_tool_return"] and not proof["isError"] and proof["full_content_received"] and proof["full_content_equal_materialized_source"], "normal fetch " + path)
    need(proof["git_blob"] == f["git_blob"] and proof["sha256"] == f["sha256"] and proof["bytes"] == f["bytes"], "fetch identity " + path)
    own = sorted((s for s in segments if s["path"] == path), key=lambda s: s["start_line"])
    position = 1
    for s in own:
        need(s["display_complete"] and s["model_read_complete"] and s["read_credit"] == 1 and s["git_blob"] == f["git_blob"], "visible " + s["id"])
        need(s["start_line"] == position and s["end_line"] >= position and s["total_file_lines"] == count and s["source_bytes"] == len(data), "contiguous " + s["id"])
        position = s["end_line"] + 1
    need(position == count + 1 and f["accepted_segment_ids"] == [s["id"] for s in own], "whole file " + path)
    note = note_map[path]
    need(note["git_blob"] == f["git_blob"] and note["semantic_read_complete"] and bool(note["finding"]) and bool(note["references"]), "semantic note " + path)
    for r in note["references"]:
        need(1 <= r["start"] <= r["end"] <= count, "note range " + path)
    parts = Path(path)
    if "examples" in parts.parts:
        classification = "example_source"
    elif "tests" in parts.parts or "tests" in parts.stem or "test_support" in parts.stem:
        classification = "test_or_test_support_source"
    else:
        classification = "implementation_candidate"
    need(path.endswith(".rs") and path.startswith("codex-rs/hepta-"), "ordinary Hepta source")
    classes[classification] += 1
    new.append({"path": path, "bytes": len(data), "sha256": f["sha256"], "git_blob": f["git_blob"], "lines": count, "class": classification, "hepta": True, "scope": "full_source_semantic_read_batch21_fixed_9b849", "read_ids": [s["id"] for s in own], "read_ranges": [[s["start_line"], s["end_line"]] for s in own], "semantic_note": note["finding"], "references": note["references"], "local_exact": True, "normal_full_git_fetch": True})
need(sum(x["bytes"] for x in new) == 677629 and sum(x["lines"] for x in new) == 19069, "batch totals")
need(dict(classes) == {"test_or_test_support_source": 45, "implementation_candidate": 5}, "path-class totals")
need(identities["semantic_read_complete"] and not identities["repository_code_executed"], "execution flags")
old_map = {x["path"]: x for x in old}
cross_rows = cross_input["files"]
need(len(cross_rows) == 6 and len({x["path"] for x in cross_rows}) == 6 and len(crossrefs["references"]) == 17, "six old files seventeen ranges")
for f in cross_rows:
    path = f["path"]
    data = (ROOT / "cross_reference_sources" / path).read_bytes()
    need(path in old_map and path not in selected and f["git_blob"] == old_map[path]["git_blob"] == tree[path]["sha"] == git_blob(data), "old cross source Git")
    need(len(data) == f["bytes"] == tree[path]["size"] and hashlib.sha256(data).hexdigest() == f["sha256"] and len(data.decode("utf-8").splitlines()) == f["lines"], "old cross source bytes")
    need(f["new_coverage_credit"] == 0 and f["normal_full_git_fetch"], "old cross flags")
cross_map = {x["path"]: x for x in cross_rows}
for r in crossrefs["references"]:
    f = cross_map[r["path"]]
    need(r["git_blob"] == f["git_blob"] and r["read_credit"] == 0 and r["display_complete"] and r["model_read_complete"], "cross zero-credit visible")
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
need(len(current) == 1043 and len({x["path"] for x in current}) == 1043, "candidate union 1043")
repo_counts = copy.deepcopy(prior["remaining_repository_class_counts"])
hepta_counts = copy.deepcopy(prior["remaining_hepta_class_counts"])
directories = copy.deepcopy(prior["hepta_directory_counts"])
for cl, amount in classes.items():
    repo_counts[cl] -= amount
    hepta_counts[cl] -= amount
    need(repo_counts[cl] >= 0 and hepta_counts[cl] >= 0, "remaining nonnegative")
for f in new:
    unread = directories["/".join(f["path"].split("/")[:2])]["unread"]
    unread[f["class"]] -= 1
    need(unread[f["class"]] >= 0, "directory nonnegative")
for counts in directories.values():
    counts["unread"] = {k: v for k, v in counts["unread"].items() if v}
need(sum(repo_counts.values()) == 11593, "remaining total")
need((repo_counts["implementation_candidate"], repo_counts["test_or_test_support_source"], repo_counts["example_source"]) == (3596, 1796, 44), "remaining repository classes")
need((hepta_counts["implementation_candidate"], hepta_counts["test_or_test_support_source"], hepta_counts["example_source"]) == (335, 367, 11), "remaining Hepta classes")
coverage = {"schema": "hepta-full-source-coverage-batch21-v1", "source_commit": COMMIT, "source_tree": TREE, "prior_coverage_git_blob": PRIOR_BLOB, "same_blob_inherited_count": 993, "prior_root_review_git_blob": REVIEW_BLOB, "new_full_read_count": 50, "new_full_lines": 19069, "new_full_bytes": 677629, "new_class_counts": dict(classes), "new_hepta_class_counts": dict(classes), "new_full_read_files": new, "current_reviewed_path_count": 1043, "current_reviewed_files": current, "root_formally_accepted_at_delivery": 993, "new_50_root_review_pending": True, "remaining_repository_class_counts": repo_counts, "remaining_hepta_class_counts": hepta_counts, "hepta_directory_counts": directories, "scope": "50 ordinary files fully read; exact union with inherited 993. Six prior-source cross references add zero coverage. Not whole-repository completion.", "repository_code_executed": False, "tests_executed": False, "ref_updated": False}
write_json("CURRENT_COVERAGE.json", coverage)
raw = {"schema": "hepta-batch21-raw-source-references-v1", "repository": "TrillionniumFoundation/hepta-private-ci", "source_commit": COMMIT, "source_tree": TREE, "files": [{"path": f["path"], "local_path": str(ROOT / "sources" / f["path"]), "git_blob": f["git_blob"], "bytes": f["bytes"], "sha256": f["sha256"], "lines": f["lines"], "proof": "normal original Git fullfetch and exact local bytes; semantic complete visible ranges recorded separately"} for f in files], "file_count": 50, "total_bytes": 677629, "total_lines": 19069, "new_source_blobs_created": False}
write_json("RAW_SOURCE_REFERENCES.json", raw)
paths = next_selection["paths"]
need(len(paths) == 50 and len(set(paths)) == 50, "next unique 50")
seen = {x["path"] for x in current}
next_rows = []
for path in paths:
    need(path not in seen and path in tree and path.endswith(".rs"), "next ordinary unread " + path)
    entry = tree[path]
    next_rows.append({"path": path, "git_blob": entry["sha"], "bytes": entry["size"], "read_credit": 0})
need(sum(r["bytes"] for r in next_rows) == 385992 == next_selection["total_bytes"], "next exact bytes")
next_plan = {"schema": "hepta-batch22-fixed-next-scope-v1", "source_commit": COMMIT, "source_tree": TREE, "status": "identity preparation only; unread; no project execution", "previous_paths_after_batch21_candidate": 1043, "previous_paths_formally_root_accepted": 993, "batch21_root_review_pending": True, "file_count": 50, "total_bytes": 385992, "priorities": next_selection["priorities"], "source_semantics_unread": True, "files": next_rows, "execution_forbidden": ["project/tests/science/models/H/native/ref changes", "cryptanalysis or offensive reproduction"]}
write_json("NEXT_SCOPE_PLAN.json", next_plan)
matrix = ["# Batch21 全文阅读矩阵", "", "固定 9b849 源，50 件完整语义阅读；测试和模型未执行。路径分类保持历史算法，具体 fixture/production 范围以摘要为准。", "", "| 文件 / 原 blob | 字节 / 行 | 完整可见段 | 语义摘要 |", "|---|---:|---|---|"]
for f in new:
    note = f["semantic_note"].replace("|", "/").replace("\n", " ")
    matrix.append("| " + f["path"] + " · " + f["git_blob"] + " | " + str(f["bytes"]) + " / " + str(f["lines"]) + " | " + ", ".join(f["read_ids"]) + " | " + note + " |")
write_bytes("SOURCE_REVIEW_MATRIX_ZH.md", ("\n".join(matrix) + "\n").encode("utf-8"))
result = {"schema": "hepta-batch21-metadata-validation-v1", "status": "PASS", "checks": CHECKS, "source_commit": COMMIT, "source_tree": TREE, "prior_root_accepted": 993, "new_files": 50, "candidate_union": 1043, "bytes": 677629, "lines": 19069, "accepted_visible_segments": 122, "truncated_segments": 2, "truncated_credit": 0, "old_cross_reference_files": 6, "old_cross_reference_ranges": 17, "old_cross_reference_credit": 0, "new_classes": dict(classes), "remaining_repository_class_counts": repo_counts, "remaining_hepta_class_counts": hepta_counts, "next_unread_files": 50, "next_unread_bytes": 385992, "scope": "stdlib metadata byte/hash/range/set checks only; no semantic credit produced by execution", "project_source_executed": False, "project_tests_executed": False, "model_or_science_executed": False, "H_called": False, "git_refs_updated": False}
write_json("METADATA_VALIDATION.json", result)
print(json.dumps(result, ensure_ascii=False, separators=(",", ":")))
