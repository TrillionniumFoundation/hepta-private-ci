"""Static audit metadata finalizer. Original project source is data only.
No project import/AST/compiler/tests/H/science/ref writes. Produces new audit metadata.
"""
import copy
import hashlib
import json
from pathlib import Path

ROOT = Path("/workspace/library-files/.scratch/hepta-private-ci-722d298732ac/main_bbe2_remaining_source_audit_v1/batch_14_features_appserver_cognitive_9b849")
PRIOR = ROOT.parent / "batch_13_media_extensions_native_memory_9b849/CURRENT_COVERAGE.json"
TREE = ROOT.parent / "batch_08_objective_artifact_plasticity_9b849/RECOVERY_INPUTS/FULL_TREE_9B849.json"
COMMIT = "9b849ab60cb26677831b3fcac409317093e9585e"
TREE_SHA = "87bc796d1993c52fb13ebd1a45edd7b0cc446af2"
checks = []

def pin(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest(),
            "git_blob": hashlib.sha1(b"blob " + str(len(raw)).encode() + b"\0" + raw).hexdigest()}

def need(ok, name):
    if not ok:
        raise AssertionError(name)
    checks.append(name)

def save(name, value):
    (ROOT / name).write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n")

prior_raw = PRIOR.read_bytes()
need(pin(prior_raw)["git_blob"] == "fc53382787c8ec6a0af41757d511c5e90a8d5ee7", "exact prior coverage blob")
prior = json.loads(prior_raw)
need(prior["source_commit"] == COMMIT and prior["source_tree"] == TREE_SHA, "fixed inherited source identity")
tree_raw = TREE.read_bytes()
need(pin(tree_raw)["git_blob"] == "dd2065c4d76fe919e0f649046336ae1fd76b380a"
     and pin(tree_raw)["sha256"] == "dd49c962b3c7f1f80765ae54e50ac9d4dbc5cb5bf75d6b920e2d24f858860ace",
     "exact inherited complete tree")
tree_doc = json.loads(tree_raw)
need(tree_doc["complete"] is True and tree_doc["commit"] == COMMIT and tree_doc["root_tree"] == TREE_SHA,
     "complete tree identity")
tree = {x["path"]: x for x in tree_doc["entries"]}
need(len(tree) == len(tree_doc["entries"]), "unique tree entries")
old = prior["current_reviewed_files"]
need(len(old) == 644 == len({x["path"] for x in old}), "644 unique inherited paths")
for x in old:
    need(tree[x["path"]]["sha"] == x["git_blob"] and tree[x["path"]]["size"] == x["bytes"],
         "inherited exact tree match: " + x["path"])
selection_raw = (ROOT / "SELECTION.json").read_bytes()
need(pin(selection_raw)["git_blob"] == "a13efcd1555170936295d58231241f314f36b922", "exact Batch13 next-scope selection")
selection = json.loads(selection_raw)
sources = selection["files"]
need(len(sources) == 49 == len({x["path"] for x in sources}), "49 unique selected paths")
notes = json.loads((ROOT / "SOURCE_READ_NOTES.json").read_text())
segments = json.loads((ROOT / "READ_SEGMENTS.json").read_text())
rejected = json.loads((ROOT / "REJECTED_READ_SEGMENTS.json").read_text())
need(len(notes) == 49 == len({x["path"] for x in notes}), "49 independent whole-source semantic notes")
need(len(segments) == 103 == len({x["id"] for x in segments}), "103 unique complete accepted read segments")
need(len(rejected) == 2 and {x["id"] for x in rejected} == {"b14r010", "b14r075"}
     and all(x["model_read_complete"] is False and x["display_complete"] is False for x in rejected),
     "both truncated reads remain rejected with zero credit")
need(not {x["id"] for x in segments} & {x["id"] for x in rejected}, "no rejected read counted")
by_note = {x["path"]: x for x in notes}
old_paths = {x["path"] for x in old}
need(set(by_note) == {x["path"] for x in sources} and not old_paths & set(by_note), "exact novel 49-file note scope")
identity_old = json.loads((ROOT / "SOURCE_IDENTITIES.json").read_text())
expected_id = {x["path"]: x for x in identity_old["files"]}
new, identities = [], []
classes, hepta_classes = {}, {}
dirs = copy.deepcopy(prior["hepta_directory_counts"])
for x in sources:
    path = x["path"]
    raw = (ROOT / "sources" / path).read_bytes()
    item = pin(raw)
    text = raw.decode("utf-8")
    lines = text.count("\n") + int(bool(text) and not text.endswith("\n"))
    need(item["git_blob"] == x["git_blob"] == tree[path]["sha"], "source exact Git/tree: " + path)
    need(item["bytes"] == x["bytes"] == tree[path]["size"], "source exact bytes/tree: " + path)
    need(item["sha256"] == expected_id[path]["sha256"] and lines == expected_id[path]["lines"],
         "source saved SHA/line count: " + path)
    need(expected_id[path]["normal_full_git_fetch"] is True, "original normal full Git fetch: " + path)
    selected_reads = [r for r in segments if r["path"] == path]
    covered = set()
    for r in selected_reads:
        need(r["display_complete"] is True and r["model_read_complete"] is True
             and r["semantic_credit_pending_model_read"] is False
             and r["git_blob"] == item["git_blob"] and r["source_bytes"] == item["bytes"]
             and r["total_file_lines"] == lines and 1 <= r["start_line"] <= r["end_line"] <= lines,
             "accepted exact complete segment: " + r["id"])
        covered.update(range(r["start_line"], r["end_line"] + 1))
    need(covered == set(range(1, lines + 1)), "full untruncated line coverage: " + path)
    is_test = "/tests/" in path or Path(path).stem in {"tests", "test_support"} or Path(path).stem.endswith("_tests")
    category = "test_or_test_support_source" if is_test else "implementation_candidate"
    hepta = path.startswith("codex-rs/hepta-")
    rec = {"path": path, **item, "lines": lines, "class": category, "hepta": hepta,
           "scope": "full_source_semantic_read_batch14_fixed_9b849",
           "read_ids": [r["id"] for r in selected_reads],
           "read_ranges": [[r["start_line"], r["end_line"]] for r in selected_reads],
           "semantic_note": by_note[path]["finding"], "references": by_note[path]["references"],
           "local_exact": True, "normal_full_git_fetch": True}
    new.append(rec)
    identities.append({k: v for k, v in rec.items() if k not in {"semantic_note", "references"}})
    classes[category] = classes.get(category, 0) + 1
    if hepta:
        hepta_classes[category] = hepta_classes.get(category, 0) + 1
        prefix = "/".join(path.split("/")[:2])
        need(dirs[prefix]["unread"].get(category, 0) > 0, "positive inherited Hepta remainder: " + path)
        dirs[prefix]["unread"][category] -= 1
        if dirs[prefix]["unread"][category] == 0:
            del dirs[prefix]["unread"][category]
need(sum(x["bytes"] for x in new) == 948297 and sum(x["lines"] for x in new) == 25835, "948297 bytes and 25835 lines")
need(classes == {"implementation_candidate": 38, "test_or_test_support_source": 11}, "38 implementation and 11 test paths")
need(hepta_classes == {"implementation_candidate": 24, "test_or_test_support_source": 7}, "24 Hepta implementation and 7 tests")
remaining = copy.deepcopy(prior["remaining_repository_class_counts"])
remaining_hepta = copy.deepcopy(prior["remaining_hepta_class_counts"])
for k, v in classes.items():
    remaining[k] -= v
for k, v in hepta_classes.items():
    remaining_hepta[k] -= v
need(all(x >= 0 for x in remaining.values()) and all(x >= 0 for x in remaining_hepta.values()), "nonnegative inherited remainders")
need(remaining["implementation_candidate"] == 3718 and remaining["test_or_test_support_source"] == 1993
     and remaining_hepta["implementation_candidate"] == 457 and remaining_hepta["test_or_test_support_source"] == 564,
     "exact remaining class totals")
current = sorted(copy.deepcopy(old) + new, key=lambda x: x["path"])
need(len(current) == 693 == len({x["path"] for x in current}), "693 unique accumulated full-source paths")
need(sum(remaining.values()) + len(current) == 12636, "12636 complete frozen tree file accounting")
coverage = {"schema": "hepta-fixed-tree-semantic-coverage-batch14-v1", "source_commit": COMMIT, "source_tree": TREE_SHA,
            "prior_coverage_git_blob": pin(prior_raw)["git_blob"], "same_blob_inherited_count": 644,
            "new_full_read_count": 49, "new_full_lines": 25835, "new_full_bytes": 948297,
            "new_class_counts": classes, "new_hepta_class_counts": hepta_classes,
            "new_full_read_files": new, "current_reviewed_path_count": 693, "current_reviewed_files": current,
            "remaining_repository_class_counts": remaining, "remaining_hepta_class_counts": remaining_hepta,
            "hepta_directory_counts": dirs,
            "scope": "644 prior full semantic paths preserved and rechecked against exact same complete tree plus 49 newly fully read paths. 103 complete read segments; truncated b14r010/b14r075 retained with no credit and replaced. Class counts are incremental inherited fixed-tree categories, not a new census. Supplemental Cargo/BUILD/lock contexts are patch prerequisites with zero additional coverage credit. Original project files, feature gates and access controls unchanged. Static proposal is not applied or compiled.",
            "repository_code_executed": False, "tests_executed": False, "ref_updated": False}
save("CURRENT_COVERAGE.json", coverage)
save("SOURCE_IDENTITIES.json", {"schema": "hepta-static-source-identities-batch14-v1",
     "source_commit": COMMIT, "source_tree": TREE_SHA,
     "prior_coverage_git_blob": pin(prior_raw)["git_blob"], "next_scope_git_blob": pin(selection_raw)["git_blob"],
     "file_count": 49, "total_bytes": 948297, "total_lines": 25835, "files": identities})
current_paths = {x["path"] for x in current}
unread_memory = [x for x in tree_doc["entries"] if x["type"] == "blob"
                 and x["path"].startswith("codex-rs/hepta-memory/src/")
                 and x["path"].endswith(".rs") and x["path"] not in current_paths
                 and not Path(x["path"]).stem.endswith("_tests")
                 and Path(x["path"]).stem != "cognitive_test_support"]
need(len(unread_memory) == 45, "45 remaining hepta-memory implementation candidates")
chosen_tests = ["cognitive_store_tests.rs", "cognitive_store_bootstrap_crash_tests.rs",
                "production_cognitive_source_target_tests.rs", "production_cognitive_readback_tests.rs",
                "cognitive_retrieval_adapter_tests.rs"]
follow = unread_memory + [tree["codex-rs/hepta-memory/src/" + p] for p in chosen_tests]
need(len(follow) == 50 == len({x["path"] for x in follow})
     and all(x["path"] not in current_paths for x in follow), "50 exact unread next-scope paths")
save("NEXT_SCOPE_PLAN.json", {"schema": "hepta-static-next-audit-set-v1", "source_commit": COMMIT,
     "source_tree": TREE_SHA, "status": "proposed_static_followup_no_source_read_credit",
     "previous_paths_after_batch14": 693, "file_count": 50,
     "total_bytes": sum(x["size"] for x in follow),
     "priorities": ["Concrete SQLite owner producer/write/recovery chain under proposed cognitive facade",
                    "Actual H7 runtime/feedback, trajectory and neuron proposal consumers",
                    "Source/retrieval admission and existing regression test linkage"],
     "source_semantics_unread": True,
     "files": [{"path": x["path"], "git_blob": x["sha"], "bytes": x["size"], "read_credit": 0} for x in follow],
     "execution_forbidden": ["H", "cloud", "science", "project import", "AST", "compilation", "tests", "Git ref writes"]})
save("METADATA_VALIDATION.json", {"schema": "hepta-static-audit-batch14-metadata-validation-v1",
     "status": "PASS", "check_count": len(checks), "checks": checks,
     "source_count": 49, "source_bytes": 948297, "source_lines": 25835,
     "inherited_paths": 644, "new_paths": 49, "total_paths": 693,
     "accepted_read_segments": 103, "rejected_read_segments": 2,
     "tree_metadata_pin": pin(tree_raw), "prior_coverage_pin": pin(prior_raw),
     "metadata_only": True, "repository_code_executed": False, "tests_compiled": False,
     "tests_executed": False, "h_or_cloud_called": False, "scientific_package_modified": False, "ref_updated": False})
print(json.dumps({"status": "PASS", "checks": len(checks), "new_sources": 49, "cumulative_paths": 693,
                  "source_bytes": 948297, "source_lines": 25835, "next_count": len(follow),
                  "next_bytes": sum(x["size"] for x in follow), "metadata_only": True}))
