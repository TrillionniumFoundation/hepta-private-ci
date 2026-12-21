"""Metadata-only source/read ledger verification. Never imports audited code."""
import collections
import copy
import hashlib
import json
import pathlib
import re

ROOT = pathlib.Path(__file__).resolve().parent
AUDIT = ROOT.parent
PRIOR = AUDIT / "batch_30_matrixd_agentd_adapter_consumers_9b849"
TREE_PATH = AUDIT / "batch_08_objective_artifact_plasticity_9b849/RECOVERY_INPUTS/FULL_TREE_9B849.json"
CHECKS = 0


def need(ok, label):
    global CHECKS
    CHECKS += 1
    if not ok:
        raise ValueError(label)


def identity(data):
    return {"bytes": len(data), "sha256": hashlib.sha256(data).hexdigest(),
            "git_blob": hashlib.sha1(b"blob " + str(len(data)).encode() + b"\0" + data).hexdigest()}


def pinned(path, blob):
    data = path.read_bytes()
    need(identity(data)["git_blob"] == blob, "pinned " + str(path))
    return data


def encode(value):
    return (json.dumps(value, ensure_ascii=False, indent=2) + "\n").encode("utf-8")


def exclusive(name, data):
    p = ROOT / name
    p.parent.mkdir(parents=True, exist_ok=True)
    if p.exists():
        need(p.read_bytes() == data, "existing identical " + name)
    else:
        with p.open("xb") as f:
            f.write(data)
    need(p.read_bytes() == data, "output byte readback " + name)
    return {"file": name, **identity(data)}


tree_bytes = pinned(TREE_PATH, "dd2065c4d76fe919e0f649046336ae1fd76b380a")
tree = json.loads(tree_bytes)
tree_map = {r["path"]: r for r in tree["entries"] if r["type"] == "blob"}
prior_bytes = pinned(PRIOR / "CURRENT_COVERAGE.json", "85b5cb40d33999181b3aad53bc8e61181586de30")
prior = json.loads(prior_bytes)
fixed_receipt = pinned(PRIOR / "ROOT_REVIEW.json", "c2a1eaa837ffe23b9fe512c9848173700f25e3c4")
dd_receipt = pinned(PRIOR / "ROOT_DD25_TRANSFER_REVIEW.json", "451e713a270bdf755c95fe01fcbed3c7d9e9cb34")
dd_coverage = pinned(PRIOR / "ROOT_CURRENT_COVERAGE_DD25.json", "893c9aeb524bc16bcf1658602d02e1ca5019846e")
transition_bytes = pinned(PRIOR / "DD25_TREE_TRANSITION_PROOF.actual.json", "290d327d44097f7da1f6ca7942a703872cadd311")
transition = json.loads(transition_bytes)
plan_bytes = pinned(ROOT / "FIXED_SCOPE_INPUT.json", "423a3d31b4feca5030e6628a82913baefcc2a0a6")
plan = json.loads(plan_bytes)
read_bytes = pinned(ROOT / "COMPLETE_READ_INPUT.json", "4ea4614a73f5e8d43204ed0ffed843a8cf6b867e")
reading = json.loads(read_bytes)
fetch_bytes = pinned(ROOT / "SOURCE_FETCH_LEDGER.actual.json", "588382a48edc55eb35d85262c721315a5cb130e2")
fetches = json.loads(fetch_bytes)
notes = reading["notes"]
reads = [r for r in reading["reads"] if r["read_credit"] == 1]
rejected = reading["rejected"]
replacements = {r["id"]: r["replaced_by"] for r in rejected}
prior_map = {r["path"]: r for r in prior["current_reviewed_files"]}
plan_map = {r["path"]: r for r in plan["files"]}
fetch_map = {r["path"]: r for r in fetches}
need(tree["commit"] == plan["source_commit"], "fixed commit")
need(tree["root_tree"] == plan["source_tree"], "fixed tree")
need(len(tree_map) == 12636, "full tree blob count")
need(len(prior_map) == len(prior["current_reviewed_files"]) == 1493, "accepted fixed set")
need(json.loads(fixed_receipt)["cumulative_accepted_paths"] == 1493, "ROOT fixed count")
need(json.loads(dd_receipt)["current_accepted_live_paths"] == 1495, "ROOT DD25 count")
need(len(json.loads(dd_coverage)["current_reviewed_files"]) == 1495, "ROOT DD25 exact set")
need(len(notes) == len(plan_map) == len(fetch_map) == 50, "50 unique sources")
need(len(reads) == len({r["id"] for r in reads}) == 135, "135 complete visible ranges")
need(len(rejected) == 4, "four rejected displays")
need(all(not r["complete_display_pending"] for r in reading["reads"]), "no unresolved display")

for old in prior["current_reviewed_files"]:
    fixed = tree_map.get(old["path"])
    need(fixed is not None and fixed["sha"] == old["git_blob"], "same inherited blob " + old["path"])
    if "bytes" in old:
        need(fixed["size"] == old["bytes"], "same inherited bytes " + old["path"])

records = []
for note in sorted(notes, key=lambda x: x["path"]):
    path = note["path"]
    data = (ROOT / "sources" / path).read_bytes()
    data.decode("utf-8")
    ident = identity(data)
    src = fetch_map[path]
    need(path not in prior_map, "unique new path " + path)
    need(tree_map[path]["sha"] == ident["git_blob"] and tree_map[path]["size"] == len(data), "tree pin " + path)
    need(plan_map[path]["git_blob"] == ident["git_blob"] and plan_map[path]["bytes"] == len(data), "scope pin " + path)
    need(all(src[k] == ident[k] == note[k] for k in ("bytes", "sha256", "git_blob")), "original source identity " + path)
    need(src["normal_full_git_fetch"] and src["local_exact"], "normal source transport " + path)
    need(note["read_credit"] == 1 and note["semantic_read_complete"], "semantic full read " + path)
    lines = data.splitlines(keepends=True)
    need(len(lines) == src["lines"] == note["lines"], "source line count " + path)
    spans = sorted((r for r in reads if r["path"] == path), key=lambda x: x["start_line"])
    next_line = 1
    for row in spans:
        need(row["start_line"] == next_line, "contiguous range " + row["id"])
        need(row["display_complete"] and not row["complete_display_pending"], "visible range " + row["id"])
        part = b"".join(lines[row["start_line"]-1:row["end_line"]])
        need(row["git_blob"] == ident["git_blob"] and row["range_bytes"] == len(part)
             and row["range_sha256"] == hashlib.sha256(part).hexdigest(), "range bytes " + row["id"])
        next_line = row["end_line"] + 1
    need(next_line == len(lines) + 1, "complete EOF " + path)
    need(note["read_ids"] == [r["id"] for r in spans], "note full span IDs " + path)
    need(note["read_ranges"] == [[r["start_line"], r["end_line"]] for r in spans], "note span ranges " + path)
    for ref in note["key_ranges"]:
        need(1 <= ref["lines"][0] <= ref["lines"][1] <= len(lines), "semantic citation " + path)
    records.append({"path": path, **ident, "lines": len(lines), "class": note["class"], "hepta": True,
                    "scope": "full_source_semantic_read_batch31_fixed_9b849", "read_credit": 1,
                    "read_ids": note["read_ids"], "read_ranges": note["read_ranges"],
                    "semantic_note": note["semantic_summary_zh"], "limitations": note["limitations"],
                    "references": [{"start": r["lines"][0], "end": r["lines"][1], "reason": r["meaning"]} for r in note["key_ranges"]],
                    "normal_full_git_fetch": True, "semantic_read_complete": True,
                    "local_path": str(ROOT / "sources" / path), "local_exact": True})

read_map = {r["id"]: r for r in reads}
for row in rejected:
    need(not row["display_complete"] and row["read_credit"] == 0, "zero credit " + row["id"])
    data = (ROOT / "sources" / row["path"]).read_bytes()
    lines = data.splitlines(keepends=True)
    part = b"".join(lines[row["start_line"]-1:row["end_line"]])
    need(len(part) == row["range_bytes"] and hashlib.sha256(part).hexdigest() == row["range_sha256"], "rejected original range " + row["id"])
    repl = [read_map[k] for k in row["replaced_by"]]
    need(repl[0]["start_line"] == row["start_line"] and repl[-1]["end_line"] == row["end_line"], "full replacement " + row["id"])
    need(all(r["path"] == row["path"] and r["git_blob"] == row["git_blob"] for r in repl), "same replacement source " + row["id"])
    for left, right in zip(repl, repl[1:]):
        need(left["end_line"] + 1 == right["start_line"], "contiguous replacements " + row["id"])
    need(sum(r["range_bytes"] for r in repl) == row["range_bytes"], "replacement byte total " + row["id"])


formal_bytes = pinned(ROOT / "FORMAL_PREDECESSOR_ACCEPTED_B30.json", "c65835ca1ebfdbf956506223d49cda351a3ad58a")
formal = json.loads(formal_bytes)
need(formal["accepted_fixed_paths"] == 1493 and formal["accepted_live_paths"] == 1495, "formal B30 accepted receipt")
context_bytes = pinned(ROOT / "RELATED_CONTEXT_READS.json", "828c74d1cfc8cb5191428d44417579c73339a43d")
contexts = json.loads(context_bytes)["files"]
need(len(contexts) == 2 and all(c["new_coverage_credit"] == 0 for c in contexts), "two already-covered context reads zero credit")
for context in contexts:
    old = prior_map[context["path"]]
    need(old["git_blob"] == context["git_blob"], "related inherited identity")
    prior_source_roots = {
        "codex-rs/hepta-agentd/src/operations_host.rs": "batch_20_native_agentd_learning_consumers_9b849",
        "codex-rs/hepta-automation/src/operation_destination.rs": "batch_27_taskflow_memory_actual_consumers_9b849",
    }
    raw = (AUDIT / prior_source_roots[context["path"]] / "sources" / context["path"]).read_bytes()
    ident = identity(raw)
    need(all(ident[k] == context[k] for k in ("bytes", "sha256", "git_blob")), "related exact bytes")
    need(context["display_complete"] and not context["complete_display_pending"], "related visible source range")
    lines = raw.splitlines(keepends=True)
    for span in context["ranges"]:
        part = b"".join(lines[span["start_line"]-1:span["end_line"]])
        need(len(part) == span["bytes"] and hashlib.sha256(part).hexdigest() == span["sha256"], "related full range identity")

need(sum(r["bytes"] for r in records) == 626236, "new bytes")
need(sum(r["lines"] for r in records) == 17785, "new lines")
classes = dict(collections.Counter(r["class"] for r in records))
need(classes == {"implementation_candidate": 21, "test_or_test_support_source": 25, "example_source": 4}, "new classes")
union = sorted(prior["current_reviewed_files"] + records, key=lambda x: x["path"])
need(len(union) == len({r["path"] for r in union}) == 1543, "candidate fixed exact union")
remaining_repo = copy.deepcopy(prior["remaining_repository_class_counts"])
remaining_hepta = copy.deepcopy(prior["remaining_hepta_class_counts"])
directories = copy.deepcopy(prior["hepta_directory_counts"])
for r in records:
    c = r["class"]
    d = "/".join(r["path"].split("/")[:2])
    need(remaining_repo[c] > 0 and remaining_hepta[c] > 0 and directories[d]["unread"].get(c, 0) > 0, "inherited unread class " + r["path"])
    remaining_repo[c] -= 1
    remaining_hepta[c] -= 1
    directories[d]["unread"][c] -= 1
    if not directories[d]["unread"][c]:
        del directories[d]["unread"][c]
need(sum(remaining_repo.values()) == 12636 - 1543, "remaining repository exact sum")

baseline = {"fixed": 1493, "dd25": 1495, "root_review": "c2a1eaa837ffe23b9fe512c9848173700f25e3c4",
            "root_dd25_transfer_review": "451e713a270bdf755c95fe01fcbed3c7d9e9cb34",
            "root_current_coverage_dd25": "893c9aeb524bc16bcf1658602d02e1ca5019846e",
            "fixed_coverage_git": "85b5cb40d33999181b3aad53bc8e61181586de30",
            "metadata_checks": 1961, "transfer_checks": 218,
            "fixed_source_commit": plan["source_commit"], "fixed_source_tree": plan["source_tree"],
            "inherited_queue_wording": "Original B31 queue frozen before B30 acceptance is preserved; these ROOT receipts supply formal1443/1495.",
            "current_status": "B31 complete static audit; new50 pending ROOT independent acceptance"}
coverage = {"schema": "hepta-cumulative-full-source-coverage-batch31-v1", "source_commit": plan["source_commit"],
            "source_tree": plan["source_tree"], "prior_coverage_git_blob": baseline["fixed_coverage_git"],
            "same_blob_inherited_count": 1493, "formal_prior_coverage_git_blob": baseline["fixed_coverage_git"],
            "prior_root_review_git_blob": baseline["root_review"], "formal_inherited_count": 1493,
            "inherited_pending_root_count": 0, "new_full_read_count": 50, "new_full_lines": 17785,
            "new_full_bytes": 626236, "new_class_counts": classes, "new_hepta_class_counts": classes,
            "new_full_read_files": records, "current_reviewed_path_count": 1543, "current_reviewed_files": union,
            "root_formally_accepted_at_delivery": 1493, "new_50_root_review_pending": True,
            "remaining_repository_class_counts": remaining_repo, "remaining_hepta_class_counts": remaining_hepta,
            "hepta_directory_counts": directories,
            "scope": "Full fixed-source semantic reading only. Fetches, duplicate paths and truncated displays earn no credit. Whole repository remains incomplete.",
            "repository_code_executed": False, "tests_executed": False, "ref_updated": False}
changed = [r["path"] for level in transition["levels"] for r in level["changed"] if r["old"]["type"] == "blob"]
need(len(changed) == 4 and all(r["path"] not in changed for r in records), "DD25 same-blob transfer precondition")
live_prior = {r["path"]: r for r in json.loads(dd_coverage)["current_reviewed_files"]}
need(all(r["path"] not in live_prior for r in records), "50 new paths under DD25")
transfer = {"schema": "hepta-batch31-dd25-same-blob-transfer-candidate-v1",
            "old_commit": plan["source_commit"], "old_tree": plan["source_tree"],
            "new_commit": transition["new_commit"], "new_tree": transition["new_tree"],
            "formal_prior_paths": 1495, "formal_prior_root_receipt": baseline["root_dd25_transfer_review"],
            "formal_prior_coverage_git": baseline["root_current_coverage_dd25"],
            "tree_transition_proof_git": "290d327d44097f7da1f6ca7942a703872cadd311",
            "changed_leaf_paths": changed, "all_50_outside_changed_leaf_set": True,
            "new_same_blob_count": 50, "candidate_current_paths": 1545, "root_review_pending": True,
            "files": [{"path": r["path"], "bytes": r["bytes"], "old_git_blob": r["git_blob"],
                       "new_git_blob": r["git_blob"], "read_ids": r["read_ids"]} for r in records],
            "changed_or_unread_blob_credit": 0}
covered = {r["path"] for r in union}
next_paths = [
  "codex-rs/hepta-contracts/src/lib.rs",
  "codex-rs/hepta-contracts/src/memory.rs",
  "codex-rs/hepta-contracts/src/provider.rs",
  "codex-rs/hepta-contracts/src/provider_effect.rs",
  "codex-rs/hepta-contracts/src/qualification_receipt.rs",
  "codex-rs/hepta-contracts/src/receipt.rs",
  "codex-rs/hepta-evidence/src/frontier_v2.rs",
  "codex-rs/hepta-evidence/src/frontier_v2_tests.rs",
  "codex-rs/hepta-evidence/src/governance_store.rs",
  "codex-rs/hepta-evidence/src/governance_validation.rs",
  "codex-rs/hepta-evidence/src/historical.rs",
  "codex-rs/hepta-evidence/src/historical_tests.rs",
  "codex-rs/hepta-evidence/src/lib.rs",
  "codex-rs/hepta-evidence/src/provider_claim.rs",
  "codex-rs/hepta-evidence/src/provider_claim_tests.rs",
  "codex-rs/hepta-evidence/src/provider_effect_store.rs",
  "codex-rs/hepta-evidence/src/provider_effect_tests.rs",
  "codex-rs/hepta-evidence/src/provider_insert.rs",
  "codex-rs/hepta-evidence/src/provider_record.rs",
  "codex-rs/hepta-evidence/src/provider_store.rs",
  "codex-rs/hepta-evidence/src/provider_tests.rs",
  "codex-rs/hepta-evidence/src/provider_turn_tests.rs",
  "codex-rs/hepta-evidence/src/qualification.rs",
  "codex-rs/hepta-evidence/src/qualification_tests.rs",
  "codex-rs/hepta-evidence/src/recovery_frontier.rs",
  "codex-rs/hepta-evidence/src/schema_validation.rs",
  "codex-rs/hepta-evidence/src/store.rs",
  "codex-rs/hepta-evidence/src/summary.rs",
  "codex-rs/hepta-evidence/src/summary_tests.rs",
  "codex-rs/hepta-evidence/src/tests.rs",
  "codex-rs/hepta-memory/examples/cognitive_store_perf.rs",
  "codex-rs/hepta-paths/src/fleet.rs",
  "codex-rs/hepta-paths/src/fleet_tests.rs",
  "codex-rs/hepta-paths/src/lib.rs",
  "codex-rs/hepta-paths/src/native_root_tests.rs",
  "codex-rs/hepta-supervisor/src/durability_qualification_tests.rs",
  "codex-rs/hepta-supervisor/src/error.rs",
  "codex-rs/hepta-supervisor/src/lock_telemetry.rs",
  "codex-rs/hepta-supervisor/src/module_runtime_safety_tests.rs",
  "codex-rs/hepta-supervisor/src/qualification_faults.rs",
  "codex-rs/hepta-supervisor/src/recovery_diagnostics.rs",
  "codex-rs/hepta-supervisor/src/supervisor_qualification.rs",
  "codex-rs/hepta-supervisor/src/writer_handoff.rs",
  "codex-rs/hepta-supervisor/src/writer_handoff_recovery_tests.rs",
  "codex-rs/hepta-supervisor/tests/paired_process_product.rs",
  "codex-rs/hepta-supervisor/tests/process_deadline_unix.rs",
  "codex-rs/hepta-supervisor/tests/restart_budget.rs",
  "codex-rs/hepta-supervisor/tests/robrix_control_projection.rs",
  "codex-rs/hepta-supervisor/tests/supervisor_hol_qualification.rs",
  "codex-rs/hepta-supervisor/tests/writer_handoff_production.rs"
]
need(len(next_paths) == len(set(next_paths)) == 50, "50 successor metadata paths")
next_rows = [tree_map[path] for path in next_paths]
for row in next_rows:
    need(row["path"] not in covered and row["type"] == "blob", "successor unread " + row["path"])
need(all(row["path"] not in changed for row in next_rows), "successor excludes four changed DD25 leaf paths")
next_plan = {"schema": "hepta-batch32-fixed-unread-scope-v1", "source_commit": plan["source_commit"],
             "source_tree": plan["source_tree"], "status": "Metadata-only queue, no semantic source credit.",
             "previous_paths_after_batch31_candidate": 1543, "previous_paths_formally_root_accepted": 1493,
             "pending_prior_batches": ["B31"], "file_count": 50, "total_bytes": sum(row["size"] for row in next_rows),
             "classification": "Keep inherited source/test/example categories; no semantic credit pre-assigned.",
             "priorities": ["Read provider effect, qualification and evidence producers and actual consumers.",
                            "Follow Matrix process, lease, writer handoff and recovery implementation plus ordinary tests.",
                            "Separate memory performance fixtures and evidence metadata from actual trained tensors and encoder execution.",
                            "Only static ordinary functional/defensive review; no cryptanalysis or offensive reproduction."],
             "source_semantics_unread": True,
             "files": [{"path": row["path"], "git_blob": row["sha"], "bytes": row["size"], "read_credit": 0} for row in next_rows],
             "execution_forbidden": True}
validation = {"schema": "hepta-batch31-static-metadata-validation-v1", "normal": True, "checks": CHECKS,
              "metadata_engine": "Standard-library byte/hash/JSON/range/set checks only; no source import, AST, compilation, tests or SQL.",
              "source_commit": plan["source_commit"], "source_tree": plan["source_tree"],
              "full_tree_metadata": identity(tree_bytes), "formal_prior_paths": 1493,
              "new_paths": 50, "candidate_union": 1543, "all_original_bytes_verified": True,
              "all_range_bytes_verified": True, "all_files_contiguous_full_read": True,
              "accepted_segments": 135, "rejected_segments": 4, "rejected_read_credit": 0,
              "replacement_ranges": 9, "related_context_paths": 2, "related_new_path_credit": 0, "duplicate_path_credit": 0, "full_lines": 17785, "full_bytes": 626236,
              "next_scope_paths": 50, "next_scope_bytes": next_plan["total_bytes"],
              "project_code_executed": False, "tests_executed": False, "H_or_native_calls": False,
              "refs_written": False, "root_acceptance_pending": True, "whole_repository_complete": False}
raw = [{k: r[k] for k in ("path", "bytes", "sha256", "git_blob", "lines", "local_path", "local_exact", "normal_full_git_fetch", "read_ids", "read_ranges")} | {"source_read_complete": True} for r in records]
payloads = {
 "ROOT_PRIOR_REVIEW.actual.json": fixed_receipt,
 "ROOT_PRIOR_DD25_TRANSFER.actual.json": dd_receipt,
 "SOURCE_IDENTITIES.json": encode({"schema": "hepta-batch31-source-identities-v1", "source_commit": plan["source_commit"], "source_tree": plan["source_tree"], "files": records}),
 "SOURCE_READ_NOTES.json": encode(notes),
 "READ_SEGMENTS.json": encode(reads),
 "REJECTED_READ_SEGMENTS.json": encode({"schema": "hepta-batch31-zero-credit-display-rejections-v1", "rejected": rejected, "exact_replacements": replacements, "total_credit": 0}),
 "SOURCE_FETCH_PROOF.json": fetch_bytes,
 "CURRENT_COVERAGE.json": encode(coverage),
 "PRIOR_COVERAGE_STATUS.json": encode(baseline),
 "METADATA_VALIDATION.json": encode(validation),
 "DD25_TREE_TRANSITION_PROOF.actual.json": transition_bytes,
 "LIVE_DD25_SAME_BLOB_TRANSFER_CANDIDATE.json": encode(transfer),
 "NEXT_SCOPE_PLAN.json": encode(next_plan),
 "NEXT_SCOPE_SELECTION.json": encode({"schema": "hepta-batch31-successor-selection-v1", "rule": "24 ordinary evidence/provider/qualification leaves excluding authbus/canonical, six matching contracts, 15 supervisor process/lease/handoff implementation or test leaves, four paths library leaves and one memory performance example; exact unique fixed-tree paths pinned in NEXT_SCOPE_PLAN.", "selected_scope_is_metadata_only": True, "selected_count": 50, "total_bytes": next_plan["total_bytes"], "fetch_or_semantic_read_claim": False, "ROOT_priority_before_next_audit": "Independent acceptance of B31; F31 exact-claim/receipt-bridge/Matrix-owner designs remain static"}),
 "RAW_SOURCE_REFERENCES.json": encode({"schema": "hepta-batch31-raw-original-source-references-v1", "source_commit": plan["source_commit"], "source_tree": plan["source_tree"], "full_tree_metadata": identity(tree_bytes), "files": raw, "source_code_execution": False})
}
written = [exclusive(name, data) for name, data in payloads.items()]
exclusive("METADATA_FILES_WRITTEN.json", encode(written))
print(json.dumps({"normal": True, "checks": validation["checks"], "write_checks_separate_total": CHECKS,
                  "payloads_prepared": len(written), "files": 50, "bytes": 626236, "lines": 17785,
                  "accepted_segments": 135, "rejected_segments": 4, "formal_fixed": 1493,
                  "candidate_fixed": 1543, "formal_dd25": 1495, "candidate_dd25": 1545,
                  "next_scope_bytes": next_plan["total_bytes"], "remaining_repository_class_counts": remaining_repo,
                  "remaining_hepta_class_counts": remaining_hepta}))
