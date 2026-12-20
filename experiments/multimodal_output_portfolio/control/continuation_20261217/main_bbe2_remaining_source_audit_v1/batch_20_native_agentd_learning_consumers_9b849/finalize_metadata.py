"""Validate audit metadata and exact original bytes only; no repository imports or execution."""
import copy
import hashlib
import json
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parent
BASE = ROOT.parent
COMMIT = "9b849ab60cb26677831b3fcac409317093e9585e"
TREE = "87bc796d1993c52fb13ebd1a45edd7b0cc446af2"
PRIOR_BLOB = "f3bc2e2f181308f1d00fee090db6bf5ca5daef9e"
REVIEW_BLOB = "5658dec400e6c43cc55337f7e4da0b37694b7bde"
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

def write_json(name, value):
    path = ROOT / name
    data = (json.dumps(value, ensure_ascii=False, indent=2) + "\n").encode("utf-8")
    if path.exists():
        need(path.read_bytes() == data, "existing generated metadata differs " + name)
    else:
        path.write_bytes(data)

prior = read_json(BASE / "batch_19_head_updates_checkpoint_recovery_9b849/CURRENT_COVERAGE.json", PRIOR_BLOB)
full = read_json(BASE / "batch_08_objective_artifact_plasticity_9b849/RECOVERY_INPUTS/FULL_TREE_9B849.json", "dd2065c4d76fe919e0f649046336ae1fd76b380a")
selection = read_json(ROOT / "SELECTION.json", "1dddc3d49d7cd932ab6eeda65b376398c4ea5bc3")
review = read_json(ROOT / "PRIOR_ROOT_REVIEW.actual.json", REVIEW_BLOB)
identities = read_json(ROOT / "SOURCE_IDENTITIES.json")
segments = read_json(ROOT / "READ_SEGMENTS.json")
notes = read_json(ROOT / "SOURCE_READ_NOTES.json")
rejected = read_json(ROOT / "REJECTED_READ_SEGMENTS.json")
fetches = read_json(ROOT / "SOURCE_FETCH_PROOF.json")
cross = read_json(ROOT / "CROSS_CHAIN_FINDINGS.json")
crossrefs = read_json(ROOT / "CROSS_CHAIN_REFERENCES.json")
parent = read_json(ROOT / "PARENT_REVIEW_PRIOR_COVERAGE.json")
next_selection = read_json(ROOT / "NEXT_SCOPE_SELECTION.json")
need(full["complete"] and full["commit"] == COMMIT and full["root_tree"] == TREE, "full tree identity")
need(prior["source_commit"] == COMMIT and prior["source_tree"] == TREE, "prior fixed identity")
need(selection["source_commit"] == COMMIT and selection["source_tree"] == TREE, "selection fixed identity")
need(identities["source_commit"] == COMMIT and identities["source_tree"] == TREE, "new fixed identity")
need(review["normal"] and review["checks"] == 951 and review["cumulative_accepted_paths"] == 943, "ROOT actual acceptance")
need(parent["previous_coverage"] == 943 and parent["root_review_git_blob"] == REVIEW_BLOB, "parent identity")
need(identities["root_accepted_at_freeze"] == 943 and identities["root_accepted_at_start"] == 893, "acceptance chronology")
tree = {e["path"]:e for e in full["entries"] if e["type"] == "blob"}
need(len(tree) == 12636, "full file count")
old = prior["current_reviewed_files"]
need(len(old) == 943 and len({x["path"] for x in old}) == 943, "prior unique paths")
for row in old:
    e = tree[row["path"]]
    need(row["git_blob"] == e["sha"] and row["bytes"] == e["size"], "unchanged inherited " + row["path"])
selected = {x["path"]:x for x in selection["files"]}
files = identities["files"]
need(len(files) == 50 and len(selected) == 50 and {x["path"] for x in files} == set(selected), "fixed 50")
need(len(segments) == 119 and len({s["id"] for s in segments}) == 119, "119 complete unique segments")
need(len(rejected) == 1 and rejected[0]["id"] == "b20r040", "one rejected segment")
need(rejected[0]["read_credit"] == 0 and not rejected[0]["display_complete"] and not rejected[0]["model_read_complete"], "truncation credit zero")
need((rejected[0]["start_line"],rejected[0]["end_line"]) == (1,250), "rejected range")
segment_map = {s["id"]:s for s in segments}
need("b20r040" not in segment_map and {"b20r041","b20r042"}.issubset(segment_map), "replacement identities")
need((segment_map["b20r041"]["start_line"],segment_map["b20r041"]["end_line"]) == (1,125), "first replacement")
need((segment_map["b20r042"]["start_line"],segment_map["b20r042"]["end_line"]) == (126,250), "second replacement")
need(segment_map["b20r081"]["end_line"] == 1411 and segment_map["b20r081"]["requested_end_line"] == 1600 and segment_map["b20r081"]["eof_bounded_display"], "actual EOF display bound")
note_map = {n["path"]:n for n in notes}
fetch_map = {f["path"]:f for f in fetches["files"]}
need(len(notes) == 50 and len(note_map) == 50 and set(note_map) == set(selected) and set(fetch_map) == set(selected), "notes and fetch coverage")
need(not {x["path"] for x in old}.intersection(selected), "no inherited duplicates")
new = []
classes = Counter()
for f in files:
    p = f["path"]
    e = tree[p]
    b = (ROOT / "sources" / p).read_bytes()
    text = b.decode("utf-8")
    need(len(b) == e["size"] == f["bytes"] == selected[p]["bytes"], "size " + p)
    need(git_blob(b) == e["sha"] == f["git_blob"] == selected[p]["git_blob"], "Git bytes " + p)
    need(hashlib.sha256(b).hexdigest() == f["sha256"], "SHA256 " + p)
    need(len(text.splitlines()) == f["lines"], "lines " + p)
    need(f["semantic_read_complete"] and f["read_credit"] == 1 and f["local_exact"] and f["normal_full_git_fetch"], "read flags " + p)
    proof = fetch_map[p]
    need(proof["normal_tool_return"] and not proof["isError"] and proof["full_content_received"] and proof["full_content_equal_materialized_source"], "normal fetch " + p)
    need(proof["git_blob"] == f["git_blob"] and proof["sha256"] == f["sha256"] and proof["bytes"] == f["bytes"], "fetch identity " + p)
    own = sorted((s for s in segments if s["path"] == p), key=lambda s:s["start_line"])
    position = 1
    for s in own:
        need(s["display_complete"] and s["model_read_complete"] and s["read_credit"] == 1 and s["git_blob"] == f["git_blob"], "complete visible " + s["id"])
        need(s["start_line"] == position and s["end_line"] >= position and s["total_file_lines"] == f["lines"] and s["source_bytes"] == f["bytes"], "contiguous " + s["id"])
        position = s["end_line"] + 1
    need(position == f["lines"] + 1 and f["accepted_segment_ids"] == [s["id"] for s in own], "whole file " + p)
    n = note_map[p]
    need(n["git_blob"] == f["git_blob"] and n["semantic_read_complete"] and bool(n["finding"]) and bool(n["references"]), "semantic note " + p)
    for r in n["references"]:
        need(1 <= r["start"] <= r["end"] <= f["lines"], "note range " + p)
    if "examples" in Path(p).parts:
        cl = "example_source"
    elif "tests" in Path(p).parts or "tests" in Path(p).stem or "test_support" in Path(p).stem:
        cl = "test_or_test_support_source"
    else:
        cl = "implementation_candidate"
    need(p.endswith(".rs"), "ordinary source " + p)
    classes[cl] += 1
    new.append({"path":p,"bytes":len(b),"sha256":f["sha256"],"git_blob":f["git_blob"],"lines":f["lines"],"class":cl,"hepta":True,"scope":"full_source_semantic_read_batch20_fixed_9b849","read_ids":[s["id"] for s in own],"read_ranges":[[s["start_line"],s["end_line"]] for s in own],"semantic_note":n["finding"],"references":n["references"],"local_exact":True,"normal_full_git_fetch":True})
need(sum(x["bytes"] for x in new) == 749409 and sum(x["lines"] for x in new) == 20529, "batch totals")
need(dict(classes) == {"example_source":4,"test_or_test_support_source":39,"implementation_candidate":7}, "class totals")
need(identities["semantic_read_complete"] and not identities["repository_code_executed"], "execution flags")
reference_map = {x["path"]:x for x in old + new}
cross_source_rows = []
for p in sorted({r["path"] for r in crossrefs["references"]}):
    f = reference_map[p]
    b = (ROOT / "cross_reference_sources" / p).read_bytes()
    count = len(b.decode("utf-8").splitlines())
    need(p not in selected and git_blob(b) == f["git_blob"] == tree[p]["sha"] and len(b) == f["bytes"] == tree[p]["size"], "old cross-reference original bytes " + p)
    cross_source_rows.append({"path":p,"local_path":str(ROOT/"cross_reference_sources"/p),"git_blob":f["git_blob"],"bytes":len(b),"sha256":hashlib.sha256(b).hexdigest(),"lines":count,"normal_full_git_fetch":True,"full_fetch_not_full_new_read":True,"new_coverage_credit":0})
cross_source_map = {x["path"]:x for x in cross_source_rows}
need(len(cross_source_rows) == 2 and len(crossrefs["references"]) == 8, "two old files eight narrow ranges")
def reference_lines(p):
    if p in cross_source_map:
        return cross_source_map[p]["lines"]
    return reference_map[p]["lines"]
for finding in cross["findings"]:
    for reference in finding["references"]:
        f = reference_map[reference["path"]]
        need(reference["git_blob"] == f["git_blob"], "finding source identity")
        for lo, hi in reference["ranges"]:
            need(1 <= lo <= hi <= reference_lines(reference["path"]), "finding exact range")
for reference in crossrefs["references"]:
    f = reference_map[reference["path"]]
    need(reference["git_blob"] == f["git_blob"] and reference["read_credit"] == 0 and reference["display_complete"] and reference["model_read_complete"], "cross-reference zero credit")
    need(1 <= reference["start"] <= reference["end"] <= reference_lines(reference["path"]), "cross-reference range")
    need(reference["total_file_lines"] == reference_lines(reference["path"]), "cross-reference exact line count")
write_json("CROSS_REFERENCE_SOURCE_IDENTITIES.json", {"schema":"hepta-batch20-cross-source-identities-v1","files":cross_source_rows,"new_semantic_coverage":0,"scope":"Full fetched bytes are data; only eight narrow ranges reread; previously accepted files."})
current = sorted(copy.deepcopy(old) + new, key=lambda x:x["path"])
need(len(current) == 993 and len({x["path"] for x in current}) == 993, "candidate union 993")
repo_counts = copy.deepcopy(prior["remaining_repository_class_counts"])
hepta_counts = copy.deepcopy(prior["remaining_hepta_class_counts"])
directories = copy.deepcopy(prior["hepta_directory_counts"])
for cl, amount in classes.items():
    repo_counts[cl] -= amount
    hepta_counts[cl] -= amount
    need(repo_counts[cl] >= 0 and hepta_counts[cl] >= 0, "nonnegative remaining")
for f in new:
    directory = "/".join(f["path"].split("/")[:2])
    unread = directories[directory]["unread"]
    unread[f["class"]] -= 1
    need(unread[f["class"]] >= 0, "directory remaining")
for counts in directories.values():
    counts["unread"] = {k:v for k,v in counts["unread"].items() if v}
need(sum(repo_counts.values()) == 12636 - 993, "remaining total")
need((repo_counts["implementation_candidate"],repo_counts["test_or_test_support_source"],repo_counts["example_source"]) == (3601,1841,44), "remaining repo source classes")
need((hepta_counts["implementation_candidate"],hepta_counts["test_or_test_support_source"],hepta_counts["example_source"]) == (340,412,11), "remaining Hepta source classes")
coverage = {"schema":"hepta-full-source-coverage-batch20-v1","source_commit":COMMIT,"source_tree":TREE,"prior_coverage_git_blob":PRIOR_BLOB,"same_blob_inherited_count":943,"prior_root_review_git_blob":REVIEW_BLOB,"new_full_read_count":50,"new_full_lines":20529,"new_full_bytes":749409,"new_class_counts":dict(classes),"new_hepta_class_counts":dict(classes),"new_full_read_files":new,"current_reviewed_path_count":993,"current_reviewed_files":current,"root_formally_accepted_at_delivery":943,"new_50_root_review_pending":True,"remaining_repository_class_counts":repo_counts,"remaining_hepta_class_counts":hepta_counts,"hepta_directory_counts":directories,"scope":"All 50 ordinary files fully read; candidate union with unchanged prior 943. No whole-repository completion claim.","repository_code_executed":False,"tests_executed":False,"ref_updated":False}
write_json("CURRENT_COVERAGE.json", coverage)
raw = {"schema":"hepta-batch20-raw-source-references-v1","repository":"TrillionniumFoundation/hepta-private-ci","source_commit":COMMIT,"source_tree":TREE,"files":[{"path":f["path"],"local_path":str(ROOT/"sources"/f["path"]),"git_blob":f["git_blob"],"bytes":f["bytes"],"sha256":f["sha256"],"lines":f["lines"],"proof":"normal original Git fullfetch + exact local bytes; semantic full visible ranges separately recorded"} for f in files],"file_count":50,"total_bytes":749409,"total_lines":20529,"new_source_blobs_created":False}
write_json("RAW_SOURCE_REFERENCES.json", raw)
paths = next_selection["paths"]
need(len(paths) == 50 and len(set(paths)) == 50, "next unique 50")
seen = {x["path"] for x in current}
next_rows = []
for p in paths:
    need(p not in seen and p in tree and p.endswith(".rs"), "next ordinary unread " + p)
    e = tree[p]
    next_rows.append({"path":p,"git_blob":e["sha"],"bytes":e["size"],"read_credit":0})
need(sum(r["bytes"] for r in next_rows) == 677629 == next_selection["total_bytes"], "next bytes")
next_plan = {"schema":"hepta-batch21-fixed-next-scope-v1","source_commit":COMMIT,"source_tree":TREE,"status":"identity preparation only; unread; no project execution","previous_paths_after_batch20_candidate":993,"previous_paths_formally_root_accepted":943,"batch20_root_review_pending":True,"file_count":50,"total_bytes":677629,"priorities":next_selection["priorities"],"source_semantics_unread":True,"files":next_rows,"execution_forbidden":["project/tests/science/models/H/ref changes","cryptanalysis or offensive reproduction"]}
write_json("NEXT_SCOPE_PLAN.json", next_plan)
matrix = ["# Batch20 全文阅读矩阵","","固定 9b849 源；全部 50 件已完整语义阅读，未运行。细节见 SOURCE_READ_NOTES.json。","","| 文件 / 原 blob | 字节 / 行 | 可见完整段 | 语义摘要 |","|---|---:|---|---|"]
for f in new:
    note = f["semantic_note"].replace("|","/").replace("\n"," ")
    matrix.append("| "+f["path"]+" · "+f["git_blob"]+" | "+str(f["bytes"])+" / "+str(f["lines"])+" | "+", ".join(f["read_ids"])+" | "+note+" |")
matrix_path = ROOT/"SOURCE_REVIEW_MATRIX_ZH.md"
matrix_data = ("\n".join(matrix)+"\n").encode("utf-8")
if matrix_path.exists():
    need(matrix_path.read_bytes() == matrix_data, "existing matrix differs")
else:
    matrix_path.write_bytes(matrix_data)
result = {"schema":"hepta-batch20-metadata-validation-v1","status":"PASS","checks":CHECKS,"source_commit":COMMIT,"source_tree":TREE,"prior_root_accepted":943,"new_files":50,"candidate_union":993,"bytes":749409,"lines":20529,"accepted_visible_segments":119,"truncated_segments":1,"truncated_credit":0,"old_cross_reference_files":2,"old_cross_reference_ranges":8,"old_cross_reference_credit":0,"new_classes":dict(classes),"remaining_repository_class_counts":repo_counts,"remaining_hepta_class_counts":hepta_counts,"next_unread_files":50,"next_unread_bytes":677629,"scope":"stdlib metadata byte/hash/range/set checks only; no semantic reading credit from execution","project_source_executed":False,"project_tests_executed":False,"model_or_science_executed":False,"H_called":False,"git_refs_updated":False}
write_json("METADATA_VALIDATION.json", result)
print(json.dumps(result,ensure_ascii=False,separators=(",",":")))
