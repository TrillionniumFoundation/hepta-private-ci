"""Only validate immutable audit metadata and bytes; no source imports, AST or tests."""
import copy
import difflib
import hashlib
import json
from pathlib import Path
ROOT = Path(__file__).resolve().parent
BASE = ROOT.parent
OLD = "9b849ab60cb26677831b3fcac409317093e9585e"
NEW = "dd25ea192c1be82044066706d38d894f74865ee6"
OLD_TREE = "87bc796d1993c52fb13ebd1a45edd7b0cc446af2"
NEW_TREE = "7dbed7e359f00a64af682449c248624fe734c2d7"
CHECKS = 0

def need(x, message):
    global CHECKS
    CHECKS += 1
    if not x:
        raise ValueError(message)

def git_blob(d):
    return hashlib.sha1(b"blob " + str(len(d)).encode() + b"\0" + d).hexdigest()

def read(path, git=None):
    d = path.read_bytes()
    if git is not None:
        need(git_blob(d) == git, "pinned metadata " + str(path))
    return json.loads(d)

def write(name, value, text=False):
    d = (value if text else json.dumps(value, ensure_ascii=False, indent=2) + "\n").encode()
    p = ROOT / name
    if p.exists():
        need(p.read_bytes() == d, "existing output differs " + name)
    else:
        p.write_bytes(d)

full = read(BASE / "batch_08_objective_artifact_plasticity_9b849/RECOVERY_INPUTS/FULL_TREE_9B849.json", "dd2065c4d76fe919e0f649046336ae1fd76b380a")
prior = read(BASE / "batch_22_shadow_training_owner_current_9b849/CURRENT_COVERAGE.json", "33435ab690abf410bef487a320d29f1899610c11")
review = read(ROOT / "ROOT_REVIEW_PRIOR.actual.json", "6c0c427403ac4417a4441f5f4d389a1697f78207")
commit = read(ROOT / "GIT_COMMIT.actual.json")
compare = read(ROOT / "COMPARE.actual.json")
frontier = read(ROOT / "OLD_TREE_FRONTIER.json")
proof = read(ROOT / "TREE_TRANSITION_PROOF.json")
identities = read(ROOT / "SOURCE_IDENTITIES.json")
segments = read(ROOT / "READ_SEGMENTS.json")
rejected = read(ROOT / "REJECTED_READ_SEGMENTS.json")
notes = read(ROOT / "SOURCE_READ_NOTES.json")
need(full["complete"] and full["commit"] == OLD and full["root_tree"] == OLD_TREE, "old complete tree")
need(prior["source_commit"] == OLD and prior["source_tree"] == OLD_TREE and prior["current_reviewed_path_count"] == 1093, "old coverage")
need(review["normal"] and review["checks"] == 993 and review["cumulative_accepted_paths"] == 1093 and review["fixed_commit"] == OLD and review["fixed_tree"] == OLD_TREE, "ROOT prior acceptance")
need(commit["sha"] == NEW and commit["tree"]["sha"] == NEW_TREE and commit["parents"][0]["sha"] == OLD, "new commit")
old_entries = {e["path"]: e for e in full["entries"]}
tree = copy.deepcopy(old_entries)
levels = ["", "codex-rs", "codex-rs/hepta-intelligence", "codex-rs/hepta-intelligence/src"]
paths = [levels[-1] + "/" + n for n in ["prompt_delivery.rs", "prompt_delivery_tests.rs", "prompt_pipeline.rs", "prompt_pipeline_tests.rs"]]
old_frontier = [e for e in full["entries"] if (str(Path(e["path"]).parent) if str(Path(e["path"]).parent) != "." else "") in levels]
need(frontier["entries"] == old_frontier and frontier["file_git"] == "dd2065c4d76fe919e0f649046336ae1fd76b380a", "old frontier exact")
sha = NEW_TREE
for i, prefix in enumerate(levels):
    obj = read(ROOT / ("TREE_" + str(i) + ".actual.json"))
    need(obj["sha"] == sha and not obj["truncated"], "new complete tree node")
    old_children = {e["path"].rsplit("/", 1)[-1]: e for e in old_frontier if (e["path"].rsplit("/", 1)[0] if "/" in e["path"] else "") == prefix}
    new_children = {e["path"]: e for e in obj["tree"]}
    need(len(new_children) == len(obj["tree"]) and set(new_children) == set(old_children), "no add/remove child")
    differences = []
    for name, e in new_children.items():
        old = old_children[name]
        need(e["type"] == old["type"] and e["mode"] == old["mode"], "mode/type unchanged")
        path = prefix + "/" + name if prefix else name
        if any(e.get(k) != old.get(k) for k in ("sha", "size")):
            differences.append(path)
        tree[path] = {k: v for k, v in e.items() if k != "url"}
        tree[path]["path"] = path
    expected = [levels[i + 1]] if i < 3 else paths
    need(sorted(differences) == sorted(expected), "exact changed frontier")
    saved = proof["levels"][i]
    old_sha = old_entries[prefix]["sha"] if prefix else OLD_TREE
    need(saved["old_tree"] == old_sha and saved["new_tree"] == sha and saved["entries"] == len(new_children) and sorted(x["path"] for x in saved["changed"]) == sorted(expected), "saved proof matches")
    if i < 3:
        sha = new_children[levels[i + 1].rsplit("/", 1)[-1]]["sha"]
need(len(compare["files"]) == 4 and {x["filename"] for x in compare["files"]} == set(paths) and all(x["status"] == "modified" for x in compare["files"]), "compare four")
need(compare["base"] == OLD and compare["head"] == NEW and compare["ahead_by"] == compare["total_commits"] == 4 and compare["behind_by"] == 0, "compare commits")
need(sum(e["type"] == "blob" for e in tree.values()) == 12636, "new full file count")
need(identities["new_commit"] == NEW and identities["new_tree"] == NEW_TREE, "source metadata version")
rows = identities["files"]
need(len(rows) == 8 and {(x["role"], x["path"]) for x in rows} == {(r, p) for r in ("old", "new") for p in paths}, "eight copies")
for f in rows:
    d = Path(f["local_path"]).read_bytes()
    e = (tree if f["role"] == "new" else old_entries)[f["path"]]
    need(ROOT in Path(f["local_path"]).parents and len(d) == f["bytes"] == e["size"], "local source bytes")
    need(git_blob(d) == f["git_blob"] == e["sha"] and hashlib.sha256(d).hexdigest() == f["sha256"], "source identity")
    need(len(d.decode().splitlines()) == f["lines"], "source lines")
    need(f["normal_git_fetch"] and f["local_exact"] and f["semantic_read_complete"] == (f["role"] == "new") and f["new_read_credit"] == (1 if f["role"] == "new" else 0), "read role")
need(len(segments) == 11 and len({x["id"] for x in segments}) == 11 and not rejected, "eleven complete segments")
need({x["id"] for x in segments} == {"d25r" + str(i).zfill(3) for i in range(1, 12)}, "exact segments")
note_map = {n["path"]: n for n in notes}
need(len(notes) == 4 and set(note_map) == set(paths), "four notes")
new = []
for f in (x for x in rows if x["role"] == "new"):
    own = sorted((x for x in segments if x["path"] == f["path"]), key=lambda x: x["start"])
    position = 1
    for s in own:
        need(s["start"] == position and s["end"] >= position and s["total_file_lines"] == f["lines"], "contiguous new source")
        need(s["git_blob"] == f["git_blob"] and s["display_complete"] and s["model_read_complete"] and s["read_credit"] == 1, "visible source")
        position = s["end"] + 1
    need(position == f["lines"] + 1, "entire new file")
    n = note_map[f["path"]]
    need(n["git_blob"] == f["git_blob"] and n["semantic_read_complete"] and n["summary"], "semantic note")
    for r in n["references"]:
        need(1 <= r["start"] <= r["end"] <= f["lines"], "note reference")
    new.append({"path": f["path"], "bytes": f["bytes"], "sha256": f["sha256"], "git_blob": f["git_blob"], "lines": f["lines"], "class": "test_or_test_support_source" if f["path"].endswith("_tests.rs") else "implementation_candidate", "hepta": True, "scope": "full_source_semantic_read_dd25_four_prompt_delta_v1", "read_ids": [s["id"] for s in own], "read_ranges": [[s["start"], s["end"]] for s in own], "semantic_note": n["summary"], "references": n["references"], "local_exact": True, "normal_full_git_fetch": True})
need(sum(x["bytes"] for x in new) == 73404 and sum(x["lines"] for x in new) == 1944, "four totals")
old = prior["current_reviewed_files"]
old_map = {x["path"]: x for x in old}
need(len(old) == len(old_map) == 1093, "old accepted unique")
inherited = []
transfers = []
for f in old:
    path = f["path"]
    need(f["git_blob"] == old_entries[path]["sha"] and f["bytes"] == old_entries[path]["size"], "old coverage identity")
    same = f["git_blob"] == tree[path]["sha"]
    if same:
        inherited.append(copy.deepcopy(f))
    else:
        need(path in paths and not path.endswith("_tests.rs"), "only two covered implementations changed")
    transfers.append({"path": path, "old_git_blob": f["git_blob"], "new_git_blob": tree[path]["sha"], "same_blob": same, "disposition": "inherit_original_semantic_record_zero_new_read" if same else "old_credit_not_transferred_new_blob_full_read_required"})
need(len(inherited) == 1091, "1091 identical inherited")
new_paths = [f for f in new if f["path"] not in old_map]
need(len(new_paths) == 2 and all(f["path"].endswith("_tests.rs") for f in new_paths), "two newly covered paths")
current = sorted(inherited + new, key=lambda x: x["path"])
need(len(current) == len({x["path"] for x in current}) == 1095, "new candidate unique union")
repo_counts = copy.deepcopy(prior["remaining_repository_class_counts"])
hepta_counts = copy.deepcopy(prior["remaining_hepta_class_counts"])
directories = copy.deepcopy(prior["hepta_directory_counts"])
for f in new_paths:
    repo_counts[f["class"]] -= 1
    hepta_counts[f["class"]] -= 1
    directories["codex-rs/hepta-intelligence"]["unread"][f["class"]] -= 1
need(sum(repo_counts.values()) == 11541 and repo_counts["implementation_candidate"] == 3574 and repo_counts["test_or_test_support_source"] == 1766, "remaining repo")
need(hepta_counts["implementation_candidate"] == 313 and hepta_counts["test_or_test_support_source"] == 337, "remaining Hepta")
coverage = {"schema": "hepta-dd25-coverage-candidate-v1", "source_commit": NEW, "source_tree": NEW_TREE, "prior_source_commit": OLD, "prior_source_tree": OLD_TREE, "prior_coverage_git_blob": "33435ab690abf410bef487a320d29f1899610c11", "prior_root_review_git_blob": "6c0c427403ac4417a4441f5f4d389a1697f78207", "prior_formal_fixed_paths": 1093, "same_blob_inherited_count": 1091, "refreshed_changed_existing_paths": 2, "new_unique_paths": 2, "new_full_read_count": 4, "new_full_bytes": 73404, "new_full_lines": 1944, "new_full_read_files": new, "current_reviewed_path_count": 1095, "current_reviewed_files": current, "root_review_pending": True, "root_formal_fixed_9b849_unchanged": 1093, "remaining_repository_class_counts": repo_counts, "remaining_hepta_class_counts": hepta_counts, "hepta_directory_counts": directories, "whole_repository_audit_complete": False, "scope": "Full same-blob transfer from accepted old set plus four independently full-read new blobs. Two refreshed implementation paths, two first-covered tests; old fixed coverage not edited or backfilled.", "project_source_executed": False, "tests_executed": False, "H_called": False, "git_refs_updated": False}
write("CURRENT_COVERAGE_DD25_CANDIDATE.json", coverage)
transfer = {"schema": "hepta-dd25-exact-coverage-transfer-v1", "old_commit": OLD, "old_tree": OLD_TREE, "new_commit": NEW, "new_tree": NEW_TREE, "formal_old_paths": 1093, "unchanged_transfer_count": 1091, "changed_old_covered_paths": 2, "newly_full_read_blobs": 4, "net_new_unique_paths": 2, "candidate_paths": 1095, "prior_paths": transfers, "changed_new_blobs": [{"path": f["path"], "old_git_blob": old_entries[f["path"]]["sha"], "new_git_blob": f["git_blob"], "old_formally_covered": f["path"] in old_map, "new_full_read": True, "new_path_credit": 0 if f["path"] in old_map else 1, "read_ids": f["read_ids"]} for f in new], "root_review_pending": True, "old_snapshot_unchanged": True, "old_unread_tests_not_backfilled": True}
write("COVERAGE_TRANSFER.json", transfer)
patch = []
for path in paths:
    a = (ROOT / "old_sources" / path).read_text().splitlines(keepends=True)
    b = (ROOT / "sources" / path).read_text().splitlines(keepends=True)
    patch.extend(difflib.unified_diff(a, b, fromfile="a/" + path, tofile="b/" + path))
write("SOURCE_DIFFS.patch", "".join(patch), text=True)
plan = read(BASE / "batch_22_shadow_training_owner_current_9b849/NEXT_SCOPE_PLAN.json", "17f469b78fb32237b2f7ad8b5aed414c8f98b585")
need(len(plan["files"]) == 50 and sum(x["bytes"] for x in plan["files"]) == 498116, "unchanged next menu")
for f in plan["files"]:
    need(f["path"] not in {x["path"] for x in current} and tree[f["path"]]["sha"] == old_entries[f["path"]]["sha"] == f["git_blob"] and tree[f["path"]]["size"] == f["bytes"], "next unread same blob")
result = {"schema": "hepta-dd25-metadata-validation-v1", "status": "PASS", "checks": CHECKS, "old_commit": OLD, "new_commit": NEW, "new_tree": NEW_TREE, "tree_frontier_nodes": 4, "frontier_child_entries": 268, "unchanged_child_entries": 261, "changed_leaf_blobs": 4, "new_files_read": 4, "new_bytes": 73404, "new_lines": 1944, "full_visible_segments": 11, "truncated_credit": 0, "formal_old_paths": 1093, "same_blob_transfer_paths": 1091, "refreshed_paths": 2, "new_unique_paths": 2, "candidate_live_paths": 1095, "old_fixed_paths_unchanged": 1093, "next_50_same_blob": True, "project_or_test_execution": False, "H_or_science": False, "git_ref_mutation": False, "scope": "Only stdlib file/hash/tree/range/set metadata and exact byte diff generation; no semantic credit created by execution"}
write("METADATA_VALIDATION.json", result)
print(json.dumps(result, ensure_ascii=False, separators=(",", ":")))
