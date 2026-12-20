"""Metadata-only verifier; never imports or executes repository source."""
import copy
import hashlib
import json
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parent
BASE = ROOT.parent
COMMIT = "9b849ab60cb26677831b3fcac409317093e9585e"
TREE = "87bc796d1993c52fb13ebd1a45edd7b0cc446af2"
PRIOR = "55dd7221e9ee9155ceaee42310a2b66a5066ef35"
PRIOR_REVIEW = "e414a5f34520e7f8700cd40f30e42d28ffc3c84c"
LIVE_REVIEW = "7878c398ef3622fdaea97c879093e6e87fa9bade"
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
        need(git_blob(data) == pin, "pinned metadata: " + str(path))
    return json.loads(data)

def source_class(path):
    p = Path(path)
    if path == "codex-rs/hepta-infer-worker-host/src/bin/test_final_use_issuer.rs":
        return "test_or_test_support_source"
    if "examples" in p.parts:
        return "example_source"
    if "tests" in p.parts or "tests" in p.stem or "test_support" in p.stem:
        return "test_or_test_support_source"
    return "implementation_candidate"

prior = read_json(BASE / "batch_25_cell_numeric_policy_consumers_9b849/CURRENT_COVERAGE.json", PRIOR)
full = read_json(BASE / "batch_08_objective_artifact_plasticity_9b849/RECOVERY_INPUTS/FULL_TREE_9B849.json", "dd2065c4d76fe919e0f649046336ae1fd76b380a")
selection = read_json(ROOT / "SELECTION.json", "cea60e0b1c3cc26ed2a66b0b3710d7a04ac25c20")
review = read_json(ROOT / "PRIOR_FORMAL_ROOT_REVIEW.actual.json", PRIOR_REVIEW)
live_review = read_json(ROOT / "LIVE_DD25_FORMAL_ROOT_REVIEW.actual.json", LIVE_REVIEW)
parent = read_json(ROOT / "PRIOR_COVERAGE_STATUS.json")
identities = read_json(ROOT / "SOURCE_IDENTITIES.json")
segments = read_json(ROOT / "READ_SEGMENTS.json")
rejected = read_json(ROOT / "REJECTED_READ_SEGMENTS.json")
notes = read_json(ROOT / "SOURCE_READ_NOTES.json")
fetches = read_json(ROOT / "SOURCE_FETCH_PROOF.json")
findings = read_json(ROOT / "CROSS_CHAIN_FINDINGS.json")
coverage = read_json(ROOT / "CURRENT_COVERAGE.json")
mapping = read_json(ROOT / "LIVE_DD25_SAME_BLOB_TRANSFER_CANDIDATE.json")
next_plan = read_json(ROOT / "NEXT_SCOPE_PLAN.json")
next_selection = read_json(ROOT / "NEXT_SCOPE_SELECTION.json")
need(full["complete"] and full["commit"] == COMMIT and full["root_tree"] == TREE, "fixed complete tree")
tree = {e["path"]: e for e in full["entries"] if e["type"] == "blob"}
need(len(tree) == 12636, "fixed file count")
for doc in (prior, selection, identities, findings, coverage, next_plan, next_selection):
    need(doc["source_commit"] == COMMIT and doc["source_tree"] == TREE, "fixed metadata source")
need(review["normal"] and review["checks"] == 1305 and review["cumulative_accepted_paths"] == 1243, "ROOT accepted B25")
need(review["fixed_commit"] == COMMIT and review["fixed_tree"] == TREE, "ROOT source")
need(parent["formal_fixed_paths"] == 1243 and parent["formal_fixed_root_review_git_blob"] == PRIOR_REVIEW, "formal parent")
need(parent["formal_fixed_coverage_git_blob"] == PRIOR and parent["candidate_fixed_after"] == 1293 and parent["new_50_root_review_pending"], "candidate separation")
old = prior["current_reviewed_files"]
old_map = {f["path"]: f for f in old}
need(len(old) == len(old_map) == 1243, "unique prior1243")
for f in old:
    e = tree[f["path"]]
    need(f["git_blob"] == e["sha"] and f["bytes"] == e["size"], "prior original identity")

selected = {f["path"]: f for f in selection["files"]}
files = identities["files"]
file_map = {f["path"]: f for f in files}
need(len(files) == len(file_map) == len(selected) == 50 and set(file_map) == set(selected), "fixed fifty")
need(not set(file_map).intersection(old_map), "new files disjoint")
need(len(segments) == 103 and len({s["id"] for s in segments}) == 103, "unique complete segments")
need({s["id"] for s in segments} == {"b26r" + str(i).zfill(3) for i in range(1,106) if i not in (76,77)}, "exact accepted sequence")
need({r["id"] for r in rejected} == {"b26r076","b26r077"} and len(rejected) == 2, "two rejected")
segment_map = {s["id"]: s for s in segments}
for r in rejected:
    need(r["read_credit"] == 0 and not r["display_complete"] and not r["model_read_complete"] and r["truncated"], "rejected zero credit")
    covered = set()
    for rid in r["replacement_ids"]:
        s = segment_map[rid]
        need(s["path"] == r["path"] and s["git_blob"] == r["git_blob"] and r["id"] in s["replacement_of"], "replacement identity")
        covered.update(range(s["start_line"], s["end_line"] + 1))
    need(set(range(r["start_line"], r["end_line"] + 1)).issubset(covered), "full rejected interval replaced")
note_map = {n["path"]: n for n in notes}
fetch_map = {f["path"]: f for f in fetches["files"]}
need(len(notes) == len(note_map) == len(fetch_map) == 50 and set(note_map) == set(file_map) == set(fetch_map), "all notes/fetches")
new = coverage["new_full_read_files"]
new_map = {f["path"]: f for f in new}
need(len(new) == len(new_map) == 50 and set(new_map) == set(file_map), "new coverage identity set")
classes = Counter()
total_lines = total_bytes = 0
for f in files:
    path = f["path"]
    e = tree[path]
    data = (ROOT / "sources" / path).read_bytes()
    text = data.decode("utf-8")
    lines = text.splitlines()
    need(len(data) == f["bytes"] == selected[path]["bytes"] == e["size"], "source bytes")
    need(git_blob(data) == f["git_blob"] == selected[path]["git_blob"] == e["sha"], "source Git")
    need(hashlib.sha256(data).hexdigest() == f["sha256"] and len(lines) == f["lines"], "source SHA/line count")
    need(f["semantic_read_complete"] and f["read_credit"] == 1 and f["local_exact"] and f["normal_full_git_fetch"], "source read completion")
    need(f["local_path"] == str(ROOT / "sources" / path), "final source path")
    proof = fetch_map[path]
    need(proof["normal_full_git_fetch"] and proof["read_credit"] == 0, "fetch alone zero reading credit")
    need(all(proof[k] == f[k] for k in ("git_blob","bytes","sha256","lines")), "fetch original identity")
    own = sorted((s for s in segments if s["path"] == path), key=lambda s:s["start_line"])
    position = 1
    for s in own:
        need(s["display_complete"] and s["model_read_complete"] and not s["truncated"] and s["read_credit"] == 1, "visible range")
        need(s["git_blob"] == f["git_blob"] and s["start_line"] == position and s["end_line"] >= position, "contiguous source range")
        need(s["end_line"] <= len(lines) and s["line_count"] == s["end_line"] - s["start_line"] + 1, "source range bounds")
        piece = ("\n".join(lines[s["start_line"] - 1:s["end_line"]]) + "\n").encode("utf-8")
        need(len(piece) == s["segment_bytes"] and hashlib.sha256(piece).hexdigest() == s["segment_sha256"], "exact displayed segment")
        position = s["end_line"] + 1
    need(position == len(lines) + 1 and f["accepted_segment_ids"] == [s["id"] for s in own], "full-file range union")
    n = note_map[path]
    need(n["git_blob"] == f["git_blob"] and n["bytes"] == f["bytes"] and n["lines"] == f["lines"], "note identity")
    need(n["read_segments"] == f["accepted_segment_ids"] and n["role"] and n["semantics"] and n["limits"], "note read scope")
    nf = new_map[path]
    need(all(nf[k] == f[k] for k in ("git_blob","bytes","sha256","lines")), "new coverage exact")
    need(nf["read_ids"] == f["accepted_segment_ids"] and nf["read_ranges"] == [[s["start_line"],s["end_line"]] for s in own], "new coverage read mapping")
    for ref in nf["references"]:
        need(1 <= ref["start"] <= ref["end"] <= len(lines), "note reference bounds")
    cl = source_class(path)
    need(cl == f["class"] == nf["class"], "consistent path classification")
    classes[cl] += 1
    total_lines += len(lines)
    total_bytes += len(data)
need(total_lines == 16835 and total_bytes == 597992, "exact source totals")
need(dict(classes) == {"implementation_candidate":8,"test_or_test_support_source":42}, "path classes")
need(findings["new_functional_gaps"] == 1 and sum(f["new_functional_gap"] for f in findings["findings"]) == 1, "one functional finding")
for f in findings["findings"] + findings["unresolved_not_counted_as_defects"]:
    for r in f["references"]:
        src = file_map[r["path"]]
        need(r["git_blob"] == src["git_blob"], "finding original identity")
        for lo,hi in r["ranges"]:
            need(1 <= lo <= hi <= src["lines"], "finding source bounds")
need(not findings["tests_executed"] and not findings["repository_source_modified"] and findings["functional_gap_runtime_verifications"] == 0, "findings static")
cur = coverage["current_reviewed_files"]
cur_map = {f["path"]:f for f in cur}
need(len(cur) == len(cur_map) == 1293 and set(cur_map) == set(old_map) | set(file_map), "exact1293 union")
need(all(cur_map[p] == f for p,f in old_map.items()), "unchanged accepted records")
need(all(cur_map[p] == f for p,f in new_map.items()), "exact new records")
need(coverage["root_formally_accepted_at_delivery"] == 1243 and coverage["new_50_root_review_pending"] and not coverage["batch25_root_review_pending"], "ROOT pending distinction")
repo_counts = copy.deepcopy(prior["remaining_repository_class_counts"])
hepta_counts = copy.deepcopy(prior["remaining_hepta_class_counts"])
directories = copy.deepcopy(prior["hepta_directory_counts"])
for cl,n in classes.items():
    repo_counts[cl] -= n
    hepta_counts[cl] -= n
for f in new:
    directories["/".join(f["path"].split("/")[:2])]["unread"][f["class"]] -= 1
for d in directories.values():
    d["unread"] = {k:v for k,v in d["unread"].items() if v}
need(coverage["remaining_repository_class_counts"] == repo_counts and coverage["remaining_hepta_class_counts"] == hepta_counts, "exact remainder classes")
need(coverage["hepta_directory_counts"] == directories and all(v >= 0 for d in directories.values() for v in d["unread"].values()), "directory remainders")
need(sum(repo_counts.values()) == 11343 and hepta_counts["implementation_candidate"] == 240 and hepta_counts["test_or_test_support_source"] == 213, "remaining counts")
delta = read_json(ROOT / "DD25_TREE_TRANSITION_PROOF.actual.json","290d327d44097f7da1f6ca7942a703872cadd311")
initial_live = read_json(BASE / "main_dd25_four_prompt_delta_v1/CURRENT_COVERAGE_DD25_CANDIDATE.json","f31ccfd1b3a8a6ed917efcffad083ffa677c7423")
need(delta["old_commit"] == COMMIT and delta["old_tree"] == TREE and delta["changed_leaf_blobs"] == 4 and delta["new_or_removed_paths"] == 0, "exact delta frontier")
changed = {x["path"]:x for level in delta["levels"] for x in level["changed"] if x["new"]["type"] == "blob"}
need(len(changed) == 4 and not set(changed).intersection(file_map), "new fifty unchanged at dd25")
live_old = {p:f for p,f in old_map.items() if p not in changed}
initial_map = {f["path"]:f for f in initial_live["current_reviewed_files"]}
for p,c in changed.items():
    f = initial_map[p]
    need(f["git_blob"] == c["new"]["sha"] and f["bytes"] == c["new"]["size"], "explicit changed source original accepted delta")
    live_old[p] = f
need(live_review["normal"] and live_review["checks"] == 166 and live_review["current_accepted_live_paths"] == 1245 and live_review["old_fixed_accepted_paths"] == 1243, "formal live ROOT1245")
need(live_review["source_commit"] == delta["new_commit"] and live_review["source_tree"] == delta["new_tree"] and len(live_old) == 1245, "exact accepted live reconstruction")
need(not set(live_old).intersection(file_map) and len(set(live_old) | set(file_map)) == 1295, "live candidate1295")
need(mapping["formal_live_prior"] == 1245 and mapping["live_candidate_after_batch26"] == 1295 and mapping["formal_old_prior"] == 1243 and mapping["old_candidate_after_batch26"] == 1293, "mapping counts")
need(mapping["changed_paths_excluded"] == sorted(changed) and len(mapping["paths"]) == 50, "mapping frontier")
for f in mapping["paths"]:
    orig = file_map[f["path"]]
    need(f["old_git_blob"] == f["new_git_blob"] == orig["git_blob"] and f["live_credit_pending_root"], "mapping exact pending identity")
supp = read_json(ROOT / "SUPPLEMENTAL_INPUTS.json")
need(supp["global_source_coverage_added"] == 0 and len(supp["files"]) == 3, "supplement zero credit")
for f in supp["files"]:
    data = f["content"].encode("utf-8")
    e = tree[f["path"]]
    need(git_blob(data) == f["git_blob"] == e["sha"] and len(data) == f["bytes"] == e["size"], "supplement exact original")
    need(hashlib.sha256(data).hexdigest() == f["sha256"] and f["normal_full_git_fetch"] and f["full_visible_read"], "supplement bytes/read")
    need(f["source_coverage_added"] == 0 and f["path"] not in cur_map, "supplement not credited")
for name,n in (("PROGRESS_016.json",17),("PROGRESS_036.json",36),("PROGRESS_042.json",42)):
    p = read_json(ROOT / name)
    need(p["full_read_file_count"] == len(p["full_read_notes"]) == n and not p["pending_segments"], "historical progress")
p = read_json(ROOT / "PROGRESS_050.json")
need(p["complete_files"] == 50 and p["source_notes"] == notes and not p["pending_segments"], "final notes snapshot")
need([s["id"] for s in p["accepted_segments"]] == [s["id"] for s in segments] and len(p["rejected_segments"]) == 2, "snapshot/source ledger")
nx = next_plan["files"]
need(len(nx) == len({f["path"] for f in nx}) == 50 and [f["path"] for f in nx] == next_selection["paths"], "next fifty")
nc = Counter()
for f in nx:
    e = tree[f["path"]]
    need(f["path"] not in cur_map and f["path"] not in changed, "next unread exact path")
    need(f["git_blob"] == e["sha"] and f["bytes"] == e["size"] and f["read_credit"] == 0, "next original identity")
    nc[source_class(f["path"])] += 1
need(sum(f["bytes"] for f in nx) == next_plan["total_bytes"] == 1038143 and dict(nc) == next_plan["class_counts"], "next byte/classes")
need(next_plan["source_semantics_unread"] and next_plan["previous_paths_formally_root_accepted"] == 1243 and next_plan["pending_prior_batches"] == [26], "next no premature credit")
result = {"schema":"hepta-batch26-metadata-validation-v1","status":"PASS","checks":CHECKS,"source_commit":COMMIT,"source_tree":TREE,"prior_root_accepted":1243,"candidate_union":1293,"new_files":50,"source_bytes":597992,"source_lines":16835,"accepted_visible_segments":103,"rejected_segments":2,"rejected_credit":0,"replacement_segments":3,"supplemental_inputs":3,"supplemental_credit":0,"new_classes":dict(classes),"live_prior_accepted":1245,"live_candidate_union":1295,"live_mapping_files":50,"remaining_repository_class_counts":repo_counts,"remaining_hepta_class_counts":hepta_counts,"next_files":50,"next_bytes":1038143,"scope":"metadata bytes, hashes, line ranges and exact sets only; no semantic credit generated by execution","project_source_executed":False,"project_tests_executed":False,"model_or_science_executed":False,"H_called":False,"ref_updated":False}
out = (json.dumps(result,ensure_ascii=False,indent=2)+"\n").encode("utf-8")
target = ROOT / "METADATA_VALIDATION.json"
if target.exists():
    need(target.read_bytes() == out, "refuse differing validation overwrite")
else:
    target.write_bytes(out)
print(json.dumps({"validation":result,"output":{"file":"METADATA_VALIDATION.json","bytes":len(out),"sha256":hashlib.sha256(out).hexdigest(),"git_blob":git_blob(out)}},ensure_ascii=False))
