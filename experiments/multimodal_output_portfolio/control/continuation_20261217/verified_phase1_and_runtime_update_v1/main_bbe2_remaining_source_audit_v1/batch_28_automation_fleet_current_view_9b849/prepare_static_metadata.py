"""Metadata only: hash data files and exact source/read-span coverage; never import source."""
import collections
import copy
import hashlib
import json
import pathlib
import re

ROOT = pathlib.Path(__file__).resolve().parent
AUDIT = ROOT.parent
PRIOR = AUDIT / "batch_27_taskflow_memory_actual_consumers_9b849"
TREE = AUDIT / "batch_08_objective_artifact_plasticity_9b849/RECOVERY_INPUTS/FULL_TREE_9B849.json"
CHECKS = 0


def need(condition, label):
    global CHECKS
    CHECKS += 1
    if not condition:
        raise ValueError(label)


def identity(data):
    return {"bytes": len(data), "sha256": hashlib.sha256(data).hexdigest(),
            "git_blob": hashlib.sha1(b"blob " + str(len(data)).encode("ascii") + b"\0" + data).hexdigest()}


def read_pinned(path, git_blob):
    data = path.read_bytes()
    need(identity(data)["git_blob"] == git_blob, "pinned input " + str(path))
    return data


def encode(value):
    return (json.dumps(value, ensure_ascii=False, indent=2) + "\n").encode("utf-8")


def plain(value):
    return " ".join(value) if isinstance(value, list) else value


def exclusive(name, data):
    path = ROOT / name
    path.parent.mkdir(parents=True, exist_ok=True)
    try:
        with path.open("xb") as handle:
            handle.write(data)
    except FileExistsError:
        if path.read_bytes() != data:
            raise ValueError("existing output differs: " + name)
    if path.read_bytes() != data:
        raise ValueError("output byte readback: " + name)
    return {"file": name, **identity(data)}


tree_bytes = read_pinned(TREE, "dd2065c4d76fe919e0f649046336ae1fd76b380a")
tree = json.loads(tree_bytes)
tree_map = {r["path"]: r for r in tree["entries"] if r["type"] == "blob"}
prior_bytes = read_pinned(PRIOR / "CURRENT_COVERAGE.json", "c00eb19f27fa6af192f0fc75ce39bddec12feb70")
prior = json.loads(prior_bytes)
root_receipt = read_pinned(PRIOR / "ROOT_REVIEW.json", "37b904952082f153e32ce13033632e38f1dd4e06")
dd_receipt = read_pinned(PRIOR / "ROOT_DD25_TRANSFER_REVIEW.json", "bb32ca0ebda091f654427f5d760503ab381df378")
dd_coverage = read_pinned(PRIOR / "ROOT_CURRENT_COVERAGE_DD25.json", "40adca274e21da6da911c95148499de862354b09")
plan_bytes = read_pinned(ROOT / "INHERITED_SCOPE_PLAN.json", "8dfcc7c26b8b3d33b14eaad19d3691e40b380864")
plan = json.loads(plan_bytes)
notes_bytes = read_pinned(ROOT / "INTERIM_COMPLETE_READ_NOTES.json", "ecbf2f6ab5ded38cd1fc6630779ad29524b3f18a")
notes = json.loads(notes_bytes)
ledger_bytes = read_pinned(ROOT / "INTERIM_COMPLETE_SEGMENTS.json", "c3b33e98f7fa19fff51e88f59f23ea6fd791fd21")
ledger = json.loads(ledger_bytes)
segments, rejected, replacements = ledger["accepted"], ledger["rejected"], ledger["replacements"]
acquisition = json.loads((ROOT / "SOURCE_ACQUISITION_INITIAL.json").read_bytes())
acq_map = {r["path"]: r for r in acquisition["files"]}
plan_map = {r["path"]: r for r in plan["files"]}
prior_map = {r["path"]: r for r in prior["current_reviewed_files"]}
need(len(tree_map) == 12636, "fixed complete blob count")
need(len(prior_map) == len(prior["current_reviewed_files"]) == 1343, "accepted B27 exact set")
need(json.loads(root_receipt)["cumulative_accepted_paths"] == 1343, "formal fixed receipt")
need(json.loads(dd_receipt)["current_accepted_live_paths"] == 1345, "formal DD25 receipt")
need(len(notes) == len(plan_map) == len(acq_map) == 50, "50 exact sources")
need(len(segments) == 96 and len(rejected) == 3, "read segment totals")
need(len({r["id"] for r in segments}) == 96, "unique accepted read IDs")
for row in prior["current_reviewed_files"]:
    old = tree_map.get(row["path"])
    need(old is not None and old["sha"] == row["git_blob"], "inherited fixed blob " + row["path"])
    if "bytes" in row:
        need(old["size"] == row["bytes"], "inherited fixed size " + row["path"])

records = []
for note in sorted(notes, key=lambda r: r["path"]):
    path = note["path"]
    raw_path = ROOT / "sources" / path
    data = raw_path.read_bytes()
    text = data.decode("utf-8")
    ident = identity(data)
    source = acq_map[path]
    fixed = tree_map[path]
    need(path not in prior_map, "new path " + path)
    need(plan_map[path]["git_blob"] == ident["git_blob"] and plan_map[path]["bytes"] == ident["bytes"], "fixed plan " + path)
    need(fixed["sha"] == ident["git_blob"] and fixed["size"] == ident["bytes"], "fixed tree " + path)
    need(all(source[k] == ident[k] for k in ("bytes", "sha256", "git_blob")), "original bytes " + path)
    need(source["normal_full_git_fetch"] is True, "original Git fetch " + path)
    lines = text.split("\n")
    if text.endswith("\n"):
        lines.pop()
    need(len(lines) == source["lines"] == note["lines"], "source lines " + path)
    reads = sorted((r for r in segments if r["path"] == path), key=lambda r: r["start_line"])
    next_line = 1
    for row in reads:
        need(row["start_line"] == next_line, "contiguous " + row["id"])
        need(row["read_credit"] == 1 and row["display_complete"] is True and row["complete_display_pending"] is False, "visible read " + row["id"])
        part = ("\n".join(lines[row["start_line"] - 1:row["end_line"]]) + "\n").encode("utf-8")
        part_id = identity(part)
        need(row["git_blob"] == ident["git_blob"] and row["range_bytes"] == part_id["bytes"] and row["range_sha256"] == part_id["sha256"], "exact range " + row["id"])
        next_line = row["end_line"] + 1
    need(next_line == len(lines) + 1, "complete EOF " + path)
    need(note["read_segments"] == [r["id"] for r in reads], "semantic note references " + path)
    records.append({"path": path, **ident, "lines": len(lines), "class": source["class"], "hepta": True,
                    "read_credit": 1, "scope": "full_source_semantic_read_batch28_fixed_9b849",
                    "read_ids": [r["id"] for r in reads], "read_ranges": [[r["start_line"], r["end_line"]] for r in reads],
                    "semantic_note": note["role"] + "; " + plain(note["semantics"]), "limitations": plain(note["limits"]),
                    "references": note["line_refs"], "normal_full_git_fetch": True, "semantic_read_complete": True,
                    "local_path": str(raw_path), "local_exact": True})
segment_map = {r["id"]: r for r in segments}
for row in rejected:
    need(row["read_credit"] == 0 and row["display_complete"] is False, "zero credit " + row["id"])
    repl = [segment_map[k] for k in replacements[row["id"]]]
    need(repl[0]["start_line"] == row["start_line"] and repl[-1]["end_line"] == row["end_line"], "replacement complete range " + row["id"])
    need(all(r["path"] == row["path"] and r["git_blob"] == row["git_blob"] for r in repl), "replacement same source " + row["id"])
    for previous, current in zip(repl, repl[1:]):
        need(previous["end_line"] + 1 == current["start_line"], "replacement contiguous " + row["id"])
need(sum(r["bytes"] for r in records) == 683505, "complete byte total")
need(sum(r["lines"] for r in records) == 20069, "complete line total")
classes = dict(collections.Counter(r["class"] for r in records))
need(classes == {"test_or_test_support_source": 34, "implementation_candidate": 16}, "source classes")
union = sorted(prior["current_reviewed_files"] + records, key=lambda r: r["path"])
need(len(union) == len({r["path"] for r in union}) == 1393, "exact candidate union")
remaining_repo = copy.deepcopy(prior["remaining_repository_class_counts"])
remaining_hepta = copy.deepcopy(prior["remaining_hepta_class_counts"])
directories = copy.deepcopy(prior["hepta_directory_counts"])
for row in records:
    category = row["class"]
    remaining_repo[category] -= 1
    remaining_hepta[category] -= 1
    directory = "/".join(row["path"].split("/")[:2])
    need(directories[directory]["unread"][category] > 0, "unread category " + row["path"])
    directories[directory]["unread"][category] -= 1
    if directories[directory]["unread"][category] == 0:
        del directories[directory]["unread"][category]
need(sum(remaining_repo.values()) == 12636 - 1393, "remaining exact blob count")

baseline = {"fixed": 1343, "dd25": 1345, "root_review": "37b904952082f153e32ce13033632e38f1dd4e06",
            "root_dd25_transfer_review": "bb32ca0ebda091f654427f5d760503ab381df378", "root_current_coverage_dd25": "40adca274e21da6da911c95148499de862354b09",
            "metadata_checks": 1539, "transfer_checks": 218, "fixed_coverage_git": "c00eb19f27fa6af192f0fc75ce39bddec12feb70",
            "fixed_source_commit": plan["source_commit"], "fixed_source_tree": plan["source_tree"],
            "prior_scope_plan_frozen_status": "Original B28 scope was frozen while B27 was pending; retain exact original bytes. ROOT B27 acceptance now supplies formal 1343/1345.",
            "current_status": "B27 formally ROOT accepted; B28 complete static semantic audit pending ROOT acceptance", "new_candidate_paths": 1393}
coverage = {"schema": "hepta-cumulative-full-source-coverage-batch28-v1", "source_commit": plan["source_commit"], "source_tree": plan["source_tree"],
            "prior_coverage_git_blob": baseline["fixed_coverage_git"], "same_blob_inherited_count": 1343, "formal_prior_coverage_git_blob": baseline["fixed_coverage_git"],
            "prior_root_review_git_blob": baseline["root_review"], "formal_inherited_count": 1343, "inherited_pending_root_count": 0,
            "new_full_read_count": 50, "new_full_lines": 20069, "new_full_bytes": 683505, "new_class_counts": classes, "new_hepta_class_counts": classes,
            "new_full_read_files": records, "current_reviewed_path_count": 1393, "current_reviewed_files": union, "root_formally_accepted_at_delivery": 1343,
            "new_50_root_review_pending": True, "remaining_repository_class_counts": remaining_repo, "remaining_hepta_class_counts": remaining_hepta,
            "hepta_directory_counts": directories, "scope": "Complete fixed-source semantic reading only. Fetches, duplicate paths and rejected truncated ranges add zero coverage. Whole-repository audit remains incomplete.",
            "repository_code_executed": False, "tests_executed": False, "ref_updated": False}
covered = {r["path"] for r in union}
next_rows = [r for r in tree["entries"] if r["type"] == "blob" and r["path"] not in covered and re.match(r"codex-rs/hepta-matrix-(protocol|sdk|store)/", r["path"]) and r["path"].endswith(".rs")]
next_rows.append(tree_map["codex-rs/hepta-matrixd/src/runtime.rs"])
need(len(next_rows) == len({r["path"] for r in next_rows}) == 50, "next 50 unique")
for row in next_rows:
    need(row["path"] not in covered and row["type"] == "blob", "next unread " + row["path"])
next_classes = dict(collections.Counter("test_or_test_support_source" if re.search(r"/tests/|_tests\.rs$|/test_support\.rs$", r["path"]) else "implementation_candidate" for r in next_rows))
next_plan = {"schema": "hepta-batch29-fixed-unread-scope-v1", "source_commit": plan["source_commit"], "source_tree": plan["source_tree"],
             "status": "Metadata-only successor queue; source semantics unread. ROOT priorities place isolated F27 ordinary recovery repairs before next audit.",
             "previous_paths_after_batch28_candidate": 1393, "previous_paths_formally_root_accepted": 1343, "pending_prior_batches": ["B28"],
             "file_count": 50, "total_bytes": sum(r["size"] for r in next_rows), "class_counts": next_classes,
             "priorities": ["Typed Matrix protocol and SDK ingress/outbound consumer contracts.", "Durable transport/claim/recovery and exact UNKNOWN/owner/settlement boundaries.", "Normal matrixd runtime consumer, separated from numerical model or NDU training.", "Ordinary functional and defensive implementation review only; no cryptanalysis, external probing or source execution."],
             "source_semantics_unread": True, "files": [{"path": r["path"], "git_blob": r["sha"], "bytes": r["size"], "read_credit": 0} for r in next_rows], "execution_forbidden": True}
transition_bytes = read_pinned(PRIOR / "DD25_TREE_TRANSITION_PROOF.actual.json", "290d327d44097f7da1f6ca7942a703872cadd311")
transition = json.loads(transition_bytes)
changed = [r["path"] for level in transition["levels"] for r in level["changed"] if r["old"]["type"] == "blob"]
need(all(r["path"] not in changed for r in records), "all new sources unchanged under DD25")
transfer = {"schema": "hepta-batch28-dd25-same-blob-transfer-candidate-v1", "old_commit": plan["source_commit"], "old_tree": plan["source_tree"],
            "new_commit": transition["new_commit"], "new_tree": transition["new_tree"], "formal_prior_paths": 1345,
            "formal_prior_root_receipt": baseline["root_dd25_transfer_review"], "formal_prior_coverage_git": baseline["root_current_coverage_dd25"],
            "tree_transition_proof_git": "290d327d44097f7da1f6ca7942a703872cadd311", "changed_leaf_paths": changed, "all_50_outside_changed_leaf_set": True,
            "new_same_blob_count": 50, "candidate_current_paths": 1395, "root_review_pending": True,
            "files": [{"path": r["path"], "bytes": r["bytes"], "old_git_blob": r["git_blob"], "new_git_blob": r["git_blob"], "read_ids": r["read_ids"]} for r in records], "changed_or_unread_blob_credit": 0}
validation = {"schema": "hepta-batch28-static-metadata-validation-v1", "normal": True, "checks": CHECKS,
              "metadata_engine": "Standalone standard-library metadata script reads source only as UTF-8 bytes; no source imports, AST, compilation or test execution.",
              "source_commit": plan["source_commit"], "source_tree": plan["source_tree"], "full_tree_metadata": {**identity(tree_bytes), "normal_full_git_fetch": True},
              "formal_prior_paths": 1343, "new_paths": 50, "candidate_union": 1393, "all_original_bytes_verified": True, "all_range_bytes_verified": True,
              "all_files_contiguous_full_read": True, "accepted_segments": 96, "rejected_segments": 3, "rejected_read_credit": 0, "duplicate_path_credit": 0,
              "full_lines": 20069, "full_bytes": 683505, "next_scope_paths": 50, "next_scope_bytes": next_plan["total_bytes"],
              "project_code_executed": False, "tests_executed": False, "H_or_native_calls": False, "refs_written": False, "root_acceptance_pending": True}
raw = [{k: r[k] for k in ("path", "bytes", "sha256", "git_blob", "lines", "local_path", "local_exact", "normal_full_git_fetch", "read_ids", "read_ranges")} | {"source_read_complete": True} for r in records]
payloads = {
    "ROOT_PRIOR_REVIEW.actual.json": root_receipt, "ROOT_PRIOR_DD25_TRANSFER.actual.json": dd_receipt,
    "SOURCE_IDENTITIES.json": encode({"schema": "hepta-batch28-source-identities-v1", "source_commit": plan["source_commit"], "source_tree": plan["source_tree"], "files": records}),
    "SOURCE_READ_NOTES.json": notes_bytes, "READ_SEGMENTS.json": encode(segments),
    "REJECTED_READ_SEGMENTS.json": encode({"schema": "hepta-batch28-zero-credit-truncated-segments-v1", "rejected": rejected, "exact_replacements": replacements, "total_credit": 0}),
    "SOURCE_FETCH_PROOF.json": encode(acquisition["files"]), "CURRENT_COVERAGE.json": encode(coverage), "PRIOR_COVERAGE_STATUS.json": encode(baseline),
    "METADATA_VALIDATION.json": encode(validation), "INHERITED_SCOPE_PLAN.json": plan_bytes,
    "DD25_TREE_TRANSITION_PROOF.actual.json": transition_bytes, "LIVE_DD25_SAME_BLOB_TRANSFER_CANDIDATE.json": encode(transfer), "NEXT_SCOPE_PLAN.json": encode(next_plan),
    "NEXT_SCOPE_SELECTION.json": encode({"schema": "hepta-batch28-successor-selection-v1", "rule": "All 49 still-unread fixed-tree Rust files under Matrix protocol/SDK/store plus matrixd runtime.rs; exact tree metadata, no source reading yet.", "formal_prior_1343_and_candidate_B28_excluded": True, "selected_count": 50, "total_bytes": next_plan["total_bytes"], "fetch_or_semantic_read_claim": False, "source_files_executed": False, "ROOT_priority_before_next_audit": "F27-01/02/03 isolated ordinary recovery functional repair drafts"}),
    "RAW_SOURCE_REFERENCES.json": encode({"schema": "hepta-batch28-raw-original-source-references-v1", "source_commit": plan["source_commit"], "source_tree": plan["source_tree"], "full_tree_metadata": {**identity(tree_bytes), "normal_full_git_fetch": True}, "files": raw, "source_code_execution": False}),
}
written = [exclusive(name, data) for name, data in payloads.items()]
exclusive("METADATA_FILES_WRITTEN.json", encode(written))
print(json.dumps({"normal": True, "checks": CHECKS, "payloads_prepared": len(written), "files": 50, "bytes": 683505, "lines": 20069, "accepted_segments": 96, "rejected_segments": 3, "formal_fixed": 1343, "candidate_fixed": 1393, "formal_dd25": 1345, "candidate_dd25": 1395, "next_scope_bytes": next_plan["total_bytes"], "remaining_repository_class_counts": remaining_repo, "remaining_hepta_class_counts": remaining_hepta}))
