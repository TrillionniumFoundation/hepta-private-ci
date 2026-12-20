"""Validate audit metadata and original bytes only; never import repository code."""
import copy
import hashlib
import json
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parent
BASE = ROOT.parent
COMMIT = "9b849ab60cb26677831b3fcac409317093e9585e"
TREE = "87bc796d1993c52fb13ebd1a45edd7b0cc446af2"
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

def write_json(name, obj):
    (ROOT / name).write_text(json.dumps(obj, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

prior = read_json(BASE / "batch_16_memory_schema_recovery_training_tests_9b849/CURRENT_COVERAGE.json", "df7b1adfb6fbbf5bf0877fd690c7afae6da0969a")
full = read_json(BASE / "batch_08_objective_artifact_plasticity_9b849/RECOVERY_INPUTS/FULL_TREE_9B849.json", "dd2065c4d76fe919e0f649046336ae1fd76b380a")
selection = read_json(ROOT / "SELECTION.json", "a0baa0cde2e321a101b85744acdb1e5a7d68942c")
review = read_json(ROOT / "PRIOR_ROOT_REVIEW.actual.json", "32085a107b1ae1eaccd89c9dfa57c3b2bc88033b")
identities = read_json(ROOT / "SOURCE_IDENTITIES.json")
segments = read_json(ROOT / "READ_SEGMENTS.json")
notes = read_json(ROOT / "SOURCE_READ_NOTES.json")
rejected = read_json(ROOT / "REJECTED_READ_SEGMENTS.json")
fetches = read_json(ROOT / "SOURCE_FETCH_PROOF.json")
cross = read_json(ROOT / "CROSS_CHAIN_FINDINGS.json")
parent = read_json(ROOT / "PARENT_REVIEW_PRIOR_COVERAGE.json")
next_selection = read_json(ROOT / "NEXT_SCOPE_SELECTION.json")
need(full["complete"] and full["commit"] == COMMIT and full["root_tree"] == TREE, "full tree identity")
need(prior["source_commit"] == COMMIT and prior["source_tree"] == TREE, "prior source identity")
need(selection["source_commit"] == COMMIT and identities["source_commit"] == COMMIT and identities["source_tree"] == TREE, "new source identity")
need(review["normal"] and review["checks"] == 941 and review["cumulative_accepted_paths"] == 793, "ROOT actual acceptance")
need(parent["previous_coverage"] == 793 and parent["root_review_git_blob"] == "32085a107b1ae1eaccd89c9dfa57c3b2bc88033b", "parent identity")
tree = {e["path"]: e for e in full["entries"] if e["type"] == "blob"}
need(len(tree) == 12636, "full file count")
old = prior["current_reviewed_files"]
need(len(old) == 793 and len({x["path"] for x in old}) == 793, "prior unique paths")
for row in old:
    e = tree[row["path"]]
    need(row["git_blob"] == e["sha"] and row["bytes"] == e["size"], "prior unchanged " + row["path"])
selected = {x["path"]: x for x in selection["files"]}
files = identities["files"]
need(len(files) == 50 and len(selected) == 50 and {x["path"] for x in files} == set(selected), "selected 50")
need(len(segments) == 140 and len({s["id"] for s in segments}) == 140, "read 140 unique")
need(len(rejected) == 1 and rejected[0]["id"] == "b17r059", "rejected source segment")
need(rejected[0]["read_credit"] == 0 and not rejected[0]["display_complete"] and not rejected[0]["model_read_complete"], "no truncated credit")
need("b17r059" not in {s["id"] for s in segments} and "b17r060" in {s["id"] for s in segments}, "replacement segment")
note_map = {n["path"]: n for n in notes}
fetch_map = {f["path"]: f for f in fetches["files"]}
need(len(notes) == 50 and set(note_map) == set(selected) and set(fetch_map) == set(selected), "note/fetch coverage")
old_paths = {x["path"] for x in old}
need(not old_paths.intersection(selected), "no inherited duplicate")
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
    need(len(text.splitlines()) == f["lines"], "line count " + p)
    need(f["semantic_read_complete"] and f["read_credit"] == 1 and f["local_exact"] and f["normal_full_git_fetch"], "full read flags " + p)
    proof = fetch_map[p]
    need(proof["normal_tool_return"] and not proof["isError"] and proof["full_content_received"] and proof["full_content_equal_materialized_source"], "normal fetch " + p)
    need(proof["git_blob"] == f["git_blob"] and proof["sha256"] == f["sha256"] and proof["bytes"] == f["bytes"], "fetch identity " + p)
    own = sorted((s for s in segments if s["path"] == p), key=lambda s: s["start_line"])
    position = 1
    for s in own:
        need(s["display_complete"] and s["model_read_complete"] and s["git_blob"] == f["git_blob"], "visible range " + s["id"])
        need(s["start_line"] == position and s["end_line"] >= position and s["total_file_lines"] == f["lines"] and s["source_bytes"] == f["bytes"], "continuous range " + s["id"])
        position = s["end_line"] + 1
    need(position == f["lines"] + 1 and f["accepted_segment_ids"] == [s["id"] for s in own], "whole file EOF " + p)
    n = note_map[p]
    need(bool(n["finding"]) and bool(n["references"]), "substantive note " + p)
    cl = "test_or_test_support_source" if "tests" in Path(p).stem or "test_support" in Path(p).stem else "implementation_candidate"
    need(p.endswith(".rs"), "classification scope " + p)
    classes[cl] += 1
    new.append({"path":p,"bytes":len(b),"sha256":f["sha256"],"git_blob":f["git_blob"],"lines":f["lines"],"class":cl,"hepta":True,"scope":"full_source_semantic_read_batch17_fixed_9b849","read_ids":[s["id"] for s in own],"read_ranges":[[s["start_line"],s["end_line"]] for s in own],"semantic_note":n["finding"],"references":n["references"],"local_exact":True,"normal_full_git_fetch":True})
need(sum(x["bytes"] for x in new) == 937346 and sum(x["lines"] for x in new) == 25565, "batch totals")
need(dict(classes) == {"implementation_candidate":39,"test_or_test_support_source":11}, "class totals")
need(identities["semantic_read_complete"] and not identities["repository_code_executed"], "semantic/execution flags")
file_map = {f["path"]:f for f in files}
for finding in cross["findings"]:
    for reference in finding["references"] + finding.get("related_projection_references", []):
        f = file_map[reference["path"]]
        need(reference["git_blob"] == f["git_blob"], "finding source identity")
        for lo, hi in reference["ranges"]:
            need(1 <= lo <= hi <= f["lines"], "finding source range")
current = sorted(copy.deepcopy(old) + new, key=lambda x:x["path"])
need(len(current) == 843 and len({x["path"] for x in current}) == 843, "candidate 843")
repo_counts = copy.deepcopy(prior["remaining_repository_class_counts"])
hepta_counts = copy.deepcopy(prior["remaining_hepta_class_counts"])
directories = copy.deepcopy(prior["hepta_directory_counts"])
for cl, amount in classes.items():
    repo_counts[cl] -= amount
    hepta_counts[cl] -= amount
    need(repo_counts[cl] >= 0 and hepta_counts[cl] >= 0, "nonnegative remaining class")
for f in new:
    directory = "/".join(f["path"].split("/")[:2])
    unread = directories[directory]["unread"]
    unread[f["class"]] -= 1
    need(unread[f["class"]] >= 0, "nonnegative directory class")
for counts in directories.values():
    counts["unread"] = {k:v for k,v in counts["unread"].items() if v}
need(sum(repo_counts.values()) == 12636 - 843, "remaining file total")
coverage = {"schema":"hepta-full-source-coverage-batch17-v1","source_commit":COMMIT,"source_tree":TREE,"prior_coverage_git_blob":"df7b1adfb6fbbf5bf0877fd690c7afae6da0969a","same_blob_inherited_count":793,"prior_root_review_git_blob":"32085a107b1ae1eaccd89c9dfa57c3b2bc88033b","new_full_read_count":50,"new_full_lines":25565,"new_full_bytes":937346,"new_class_counts":dict(classes),"new_hepta_class_counts":dict(classes),"new_full_read_files":new,"current_reviewed_path_count":843,"current_reviewed_files":current,"root_formally_accepted_at_delivery":793,"new_50_root_review_pending":True,"remaining_repository_class_counts":repo_counts,"remaining_hepta_class_counts":hepta_counts,"hepta_directory_counts":directories,"scope":"All 50 ordinary source files completely read; candidate union with unchanged prior 793. No entire-repository completion claim.","repository_code_executed":False,"tests_executed":False,"ref_updated":False}
write_json("CURRENT_COVERAGE.json", coverage)
raw = {"schema":"hepta-batch17-raw-source-references-v1","repository":"TrillionniumFoundation/hepta-private-ci","source_commit":COMMIT,"source_tree":TREE,"files":[{"path":f["path"],"local_path":str(ROOT/"sources"/f["path"]),"git_blob":f["git_blob"],"bytes":f["bytes"],"sha256":f["sha256"],"lines":f["lines"],"proof":"normal original Git fullfetch + local exact bytes; complete visible semantic segments separately recorded"} for f in files],"file_count":50,"total_bytes":937346,"total_lines":25565,"new_source_blobs_created":False}
write_json("RAW_SOURCE_REFERENCES.json", raw)
paths = next_selection["paths"]
need(len(paths) == 50 and len(set(paths)) == 50, "next unique 50")
seen = {x["path"] for x in current}
next_rows = []
for p in paths:
    need(p not in seen and p in tree, "next unread existing " + p)
    need(p.endswith((".rs",".sql")), "next ordinary source " + p)
    e = tree[p]
    next_rows.append({"path":p,"git_blob":e["sha"],"bytes":e["size"],"read_credit":0})
next_plan = {"schema":"hepta-batch18-fixed-next-scope-v1","source_commit":COMMIT,"source_tree":TREE,"status":"identity preparation only; unread; no project execution","previous_paths_after_batch17_candidate":843,"previous_paths_formally_root_accepted":793,"batch17_root_review_pending":True,"file_count":50,"total_bytes":sum(r["bytes"] for r in next_rows),"priorities":["worker/model/stem/sequence and real sample consumer regression contracts","Compact schema, durable/fenced/public recovery and capacity boundaries","supervisor normal process/timeout/restart resource and output lifecycle","ledger protocol, segment and original-operation witness consumers"],"source_semantics_unread":True,"files":next_rows,"execution_forbidden":["project/tests/science/models/H/ref changes","cryptanalysis or offensive reproduction"]}
write_json("NEXT_SCOPE_PLAN.json", next_plan)
matrix = ["# Batch17 全文阅读矩阵","","固定 9b849 源；全部语义笔记见 SOURCE_READ_NOTES.json。以下 50 件均完整阅读，未运行。","","| 文件 / 原 blob | 字节 / 行 | 可见完整段 | 语义摘要 |","|---|---:|---|---|"]
for f in new:
    note = f["semantic_note"].replace("|","/").replace("\n"," ")
    matrix.append("| "+f["path"]+"<br>"+f["git_blob"]+" | "+str(f["bytes"])+" / "+str(f["lines"])+" | "+", ".join(f["read_ids"])+" | "+note+" |")
(ROOT/"SOURCE_REVIEW_MATRIX_ZH.md").write_text("\n".join(matrix)+"\n",encoding="utf-8")
result = {"schema":"hepta-batch17-metadata-validation-v1","status":"PASS","checks":CHECKS,"source_commit":COMMIT,"source_tree":TREE,"prior_root_accepted":793,"new_files":50,"candidate_union":843,"bytes":937346,"lines":25565,"accepted_visible_segments":140,"truncated_segments":1,"truncated_credit":0,"new_classes":dict(classes),"remaining_repository_class_counts":repo_counts,"remaining_hepta_class_counts":hepta_counts,"next_unread_files":50,"next_unread_bytes":next_plan["total_bytes"],"scope":"stdlib metadata and byte/hash/range/set checks only","project_source_executed":False,"project_tests_executed":False,"model_or_science_executed":False,"H_called":False,"git_refs_updated":False}
write_json("METADATA_VALIDATION.json",result)
print(json.dumps(result,ensure_ascii=False,separators=(",",":")))
