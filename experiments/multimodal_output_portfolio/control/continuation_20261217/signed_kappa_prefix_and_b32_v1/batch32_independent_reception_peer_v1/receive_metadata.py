"""Independent B32 metadata reception; no audited source is imported or run."""
import argparse
import collections
import hashlib
import json
import os
from pathlib import Path
import stat
import time
import traceback

START = time.monotonic()
CPU_START = time.process_time()
LIBRARY = Path("/workspace/library-files/.scratch/hepta-private-ci-722d298732ac")
PEER = LIBRARY / "batch32_independent_reception_peer_v1"
AUDIT = LIBRARY / "main_bbe2_remaining_source_audit_v1"
BATCH = AUDIT / "batch_32_provider_evidence_handoff_consumers_9b849"
PRIOR = AUDIT / "batch_31_operation_control_projection_consumers_9b849"
OLD = "9b849ab60cb26677831b3fcac409317093e9585e"
OLD_TREE = "87bc796d1993c52fb13ebd1a45edd7b0cc446af2"
CURRENT = "dd25ea192c1be82044066706d38d894f74865ee6"
CURRENT_TREE = "7dbed7e359f00a64af682449c248624fe734c2d7"
LIMITS = {"cpu_seconds": 15, "wall_seconds": 30, "single_read_bytes": 8 << 20,
          "total_read_bytes": 64 << 20, "total_output_bytes": 8 << 20}
CHECKS = 0
READ_BYTES = 0
READS = {}
CACHE = {}


def need(ok, why):
    global CHECKS
    CHECKS += 1
    if not ok:
        raise ValueError(why)
    if time.monotonic() - START > LIMITS["wall_seconds"]:
        raise TimeoutError("metadata wall budget")
    if time.process_time() - CPU_START > LIMITS["cpu_seconds"]:
        raise TimeoutError("metadata CPU budget")


def identity(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest(),
            "git_blob": hashlib.sha1(b"blob " + str(len(raw)).encode() + b"\0" + raw).hexdigest()}


def pairs(items):
    answer = {}
    for key, value in items:
        need(key not in answer, "duplicate JSON key")
        answer[key] = value
    return answer


def decode(raw):
    return json.loads(raw, object_pairs_hook=pairs,
                      parse_constant=lambda value: (_ for _ in ()).throw(ValueError(value)))


def raw_read(path, expected=None, fresh=False):
    global READ_BYTES
    path = Path(path)
    need(path.is_absolute() and path.resolve().is_relative_to(LIBRARY.resolve()), "bounded Library input")
    key = str(path)
    if key in CACHE and not fresh:
        raw = CACHE[key]
    else:
        with path.open("rb") as stream:
            before = os.fstat(stream.fileno())
            need(stat.S_ISREG(before.st_mode) and before.st_size <= LIMITS["single_read_bytes"],
                 "bounded regular input")
            raw = stream.read(LIMITS["single_read_bytes"] + 1)
            after = os.fstat(stream.fileno())
        stamp = lambda row: (row.st_dev, row.st_ino, row.st_size, row.st_mtime_ns, row.st_ctime_ns)
        need(stamp(before) == stamp(after) == stamp(path.stat()), "stable complete input")
        need(len(raw) == before.st_size, "complete bytes")
        READ_BYTES += len(raw)
        need(READ_BYTES <= LIMITS["total_read_bytes"], "total metadata read budget")
        CACHE[key] = raw
    pin = identity(raw)
    if expected is not None:
        for name in ("bytes", "sha256", "git_blob"):
            if name in expected:
                need(pin[name] == expected[name], "input pin " + key + " " + name)
    if key in READS:
        need(READS[key] == pin, "one path retains one identity")
    READS[key] = pin
    return raw


def data(path, expected=None):
    return decode(raw_read(path, expected))


def unique(rows, key):
    result = {row[key]: row for row in rows}
    need(len(result) == len(rows), "unique " + key)
    return result


def within(base, relative):
    need(isinstance(relative, str) and relative and not relative.startswith("/"), "relative input name")
    need(all(part not in ("", ".", "..") for part in relative.split("/")), "safe input components")
    path = base / relative
    need(path.resolve().is_relative_to(base.resolve()), "input stays in declared package")
    return path


def verify_payload(row):
    return raw_read(within(BATCH, row["file"]), row)


def verify_slice(raw, row, label):
    need(type(row["start_line"]) is int and type(row["end_line"]) is int
         and 1 <= row["start_line"] <= row["end_line"], "nonempty " + label)
    lines = raw.splitlines(keepends=True)
    need(row["end_line"] <= len(lines), "slice within EOF")
    part = b"".join(lines[row["start_line"] - 1:row["end_line"]])
    need(len(part) == row["range_bytes"], "slice byte count " + label)
    need(hashlib.sha256(part).hexdigest() == row["range_sha256"], "slice SHA " + label)
    return part


def receive(spec):
    delivery_raw = raw_read(BATCH / "DELIVERY.json", spec["delivery"])
    delivery = decode(delivery_raw)
    need(delivery["source_commit"] == OLD and delivery["source_tree"] == OLD_TREE, "fixed source identity")
    need(delivery["baseline"]["fixed_formally_accepted"] == 1543
         and delivery["baseline"]["dd25_formally_accepted"] == 1545, "formal predecessor counts")
    need(delivery["successor"] == {"fixed_candidate": 1593, "dd25_candidate": 1595,
                                 "root_acceptance_pending": True, "whole_repository_complete": False},
         "candidate remains pending")
    payloads = delivery["payload_files"]
    raw_rows = delivery["raw_source_files"]
    need(len(unique(payloads, "file")) == delivery["payload_count"] == 36, "36 exact payloads")
    need(len(unique(raw_rows, "path")) == delivery["raw_source_count"] == 50, "50 raw sources")
    for row in payloads:
        verify_payload(row)
        need(row["normal_create"] is True and row["normal_fullfetch"] is True
             and row["full_text_equal"] is True and row["local_exact"] is True, "author immutable receipt fields")
    need(sum(row["bytes"] for row in payloads) == delivery["payload_total_bytes"] == 2961016,
         "full payload bytes")
    need(sum(row["bytes"] for row in raw_rows) == delivery["raw_source_total_bytes"] == 953728,
         "full raw source bytes")
    need(sum(row["lines"] for row in raw_rows) == delivery["raw_source_total_lines"] == 25951,
         "raw source lines")

    external = {}
    for label, row in spec["external_inputs"].items():
        external[label] = data(Path(row["path"]), row)
    whole = external["complete_old_tree"]
    need(whole["complete"] is True and whole["commit"] == OLD and whole["root_tree"] == OLD_TREE,
         "complete fixed tree provenance")
    entries = unique(whole["entries"], "path")
    fixed = {path: row for path, row in entries.items() if row["type"] == "blob"}
    need(len(fixed) == 12636, "12636 complete old blob entries")
    prior = external["prior_fixed_coverage"]
    prior_map = unique(prior["current_reviewed_files"], "path")
    dd_prior = external["prior_dd25_coverage"]
    dd_map = unique(dd_prior["current_reviewed_files"], "path")
    prior_review = external["prior_fixed_review"]
    dd_review = external["prior_dd25_review"]
    need(prior_review["normal"] is True and prior_review["cumulative_accepted_paths"] == 1543,
         "normal B31 fixed acceptance")
    need(dd_review["normal"] is True and dd_review["current_accepted_live_paths"] == 1545,
         "normal B31 DD25 acceptance")
    need(len(prior_map) == prior["current_reviewed_path_count"] == 1543
         and len(dd_map) == dd_prior["current_reviewed_path_count"] == 1545, "complete prior sets")
    need(prior["source_commit"] == OLD and prior["source_tree"] == OLD_TREE, "prior fixed tree")
    need(dd_prior["source_commit"] == CURRENT and dd_prior["source_tree"] == CURRENT_TREE, "prior DD25 tree")
    need(data(BATCH / "predecessor/ROOT_REVIEW.json") == prior_review
         and data(BATCH / "predecessor/ROOT_DD25_TRANSFER_REVIEW.json") == dd_review,
         "copied predecessor equals original ROOT records")
    for row in prior_map.values():
        need(row["git_blob"] == fixed[row["path"]]["sha"], "prior fixed blob membership")
        if "bytes" in row:
            need(row["bytes"] == fixed[row["path"]]["size"], "prior fixed byte size")
    formal = data(BATCH / "FINAL_PREDECESSOR.json")
    need(formal["formal_fixed_paths"] == 1543 and formal["formal_dd25_paths"] == 1545
         and formal["b32_candidate"]["root_acceptance_pending"] is True, "final predecessor separate from initial queue")
    need(formal["prior_coverage"]["git_blob"] == spec["external_inputs"]["prior_fixed_coverage"]["git_blob"],
         "formal prior coverage pin")
    for name, label in (("ROOT_REVIEW.json", "prior_fixed_review"),
                        ("ROOT_DD25_TRANSFER_REVIEW.json", "prior_dd25_review"),
                        ("ROOT_CURRENT_COVERAGE_DD25.json", "prior_dd25_coverage")):
        row = next(row for row in formal["root_receipts"] if row["name"] == name)
        need(all(row[key] == spec["external_inputs"][label][key]
                 for key in ("bytes", "sha256", "git_blob")), "formal exact receipt identity")

    reading = data(BATCH / "COMPLETE_READ_INPUT.json")
    notes = reading["notes"]
    note_map = unique(notes, "path")
    identities = data(BATCH / "SOURCE_IDENTITIES.json")
    identity_map = unique(identities, "path")
    source_map = unique(raw_rows, "path")
    fixed_scope = data(BATCH / "FIXED_SCOPE_INPUT.json")
    scope_map = unique(fixed_scope["files"], "path")
    fetch_map = unique(data(BATCH / "SOURCE_FETCH_LEDGER.actual.json"), "path")
    classes = data(BATCH / "SOURCE_CLASSIFICATION.json")["categories"]
    need(len(note_map) == len(identity_map) == 50
         and set(note_map) == set(identity_map) == set(source_map) == set(scope_map) == set(fetch_map) == set(classes),
         "six exact source identity sets")
    need(set(note_map).isdisjoint(prior_map) and set(note_map).isdisjoint(dd_map), "no duplicate source credit")
    need(reading["source_execution"] is False and reading["tests_execution"] is False, "author static scope")

    ledger = data(BATCH / "READ_LEDGER.json")
    need(ledger["rows"] == reading["reads"] and ledger["rejected"] == reading["rejected"], "full canonical read ledger")
    attempts = ledger["rows"]
    attempt_map = unique(attempts, "id")
    accepted = [row for row in attempts if row["read_credit"] == 1]
    rejected = ledger["rejected"]
    need(len(attempts) == ledger["attempts"] == 205 and len(accepted) == ledger["complete"] == 201,
         "all205 attempts,201 complete displays")
    need(len(rejected) == 4 and ledger["rejected_credit"] == 0
         and ledger["all_rejected_replaced_completely"] is True, "four retained zero-credit rejections")
    plans = []
    for name in ("RANGE_PLAN.json", "RANGE_PLAN_SUPPLEMENT.json", "RANGE_PLAN_SUPPLEMENT_02.json"):
        plans.extend(data(BATCH / name))
    plan_map = unique(plans, "planned_id")
    need(set(plan_map) == set(attempt_map), "every actual read has original planned identity")
    raw_by_path = {}
    coverage_rows = []
    for path, note in note_map.items():
        source_path = within(BATCH / "sources", path)
        raw = raw_read(source_path, source_map[path])
        raw_by_path[path] = raw
        pin = identity(raw)
        need(Path(note["local_path"]) == source_path == Path(identity_map[path]["local_path"])
             == Path(source_map[path]["local_path"]), "exact source local location")
        for key in ("bytes", "sha256", "git_blob"):
            need(pin[key] == note[key] == identity_map[path][key] == fetch_map[path][key], "shared source " + key)
        need(pin["git_blob"] == fixed[path]["sha"] == scope_map[path]["git_blob"]
             and pin["bytes"] == fixed[path]["size"] == scope_map[path]["bytes"], "fixed-tree source pin")
        need(len(raw.splitlines()) == note["lines"] == identity_map[path]["lines"] == source_map[path]["lines"]
             == fetch_map[path]["lines"], "full source line count")
        need(note["semantic_read_complete"] is True and note["read_credit"] == 1
             and note["normal_full_git_fetch"] is True and note["local_exact"] is True,
             "author full-read note evidence")
        need(bool(note["semantic_summary_zh"]) and bool(note["product_chain_zh"]), "nonempty semantic findings")
        need(note["class"] == identity_map[path]["class"] == source_map[path]["class"] == classes[path],
             "classification unchanged")
        need(fetch_map[path]["read_credit"] == 0 and fetch_map[path]["semantic_read_complete"] is False
             and fetch_map[path]["normal_full_git_fetch"] is True, "fetch grants no semantic credit")
        need(source_map[path]["source_read_complete"] is True, "delivery source completed flag")
        spans = sorted((row for row in accepted if row["path"] == path), key=lambda row: row["start_line"])
        cursor = 1
        for row in spans:
            need(row["start_line"] == cursor, "contiguous nonoverlapping full read")
            cursor = row["end_line"] + 1
        need(cursor == note["lines"] + 1, "complete source EOF")
        ids = [row["id"] for row in spans]
        ranges = [[row["start_line"], row["end_line"]] for row in spans]
        need(note["read_ids"] == source_map[path]["read_ids"] == ids
             and note["read_ranges"] == source_map[path]["read_ranges"] == ranges, "complete source spans")
        coverage_rows.append({"path": path, **pin, "lines": note["lines"], "read_ids": ids,
                              "read_ranges": ranges, "author_semantic_read_credit": 1,
                              "receiver_new_semantic_read_credit": 0})

    for row in attempts:
        plan = plan_map[row["id"]]
        for key in ("path", "git_blob", "start_line", "end_line", "range_bytes", "range_sha256"):
            need(row[key] == plan[key], "fixed read-plan identity")
        need(row["git_blob"] == note_map[row["path"]]["git_blob"], "slice same source blob")
        verify_slice(raw_by_path[row["path"]], row, row["id"])
        need(bool(row["tool_chunk_id"]) and row["complete_display_pending"] is False, "original display identity/status")
        if row["read_credit"] == 1:
            need(row["display_complete"] is True, "accepted complete display")
        else:
            need(row["read_credit"] == 0 and row["display_complete"] is False, "rejected display zero credit")
    need({row["id"] for row in rejected} == {row["id"] for row in attempts if row["read_credit"] == 0},
         "all zero-credit attempts preserved")
    replacements = []
    for row in rejected:
        original = attempt_map[row["id"]]
        for key in ("id", "path", "git_blob", "start_line", "end_line", "range_bytes", "range_sha256"):
            need(row[key] == original[key], "rejected original range")
        need(row["read_credit"] == 0 and row["display_complete"] is False and bool(row["rejection_reason"]),
             "rejection reason retained")
        ids = row["replaced_by"]
        need(ids and len(ids) == len(set(ids)), "unique nonempty replacement list")
        pieces = []
        cursor = row["start_line"]
        for read_id in ids:
            replacement = attempt_map[read_id]
            need(replacement["read_credit"] == 1 and replacement["display_complete"] is True,
                 "replacement visible complete")
            need(replacement["path"] == row["path"] and replacement["git_blob"] == row["git_blob"]
                 and replacement["start_line"] == cursor and replacement["end_line"] <= row["end_line"],
                 "same contiguous replacement span")
            pieces.append(verify_slice(raw_by_path[row["path"]], replacement, read_id))
            cursor = replacement["end_line"] + 1
        combined = b"".join(pieces)
        need(cursor == row["end_line"] + 1 and len(combined) == row["range_bytes"]
             and hashlib.sha256(combined).hexdigest() == row["range_sha256"], "exact complete rejected-range replacement")
        declared = next(item for item in delivery["rejected_replacements"] if item["id"] == row["id"])
        need(all(declared[key] == row[key] for key in declared), "delivery rejection map")
        replacements.extend(ids)
    need(len(replacements) == len(set(replacements)) == delivery["complete_replacement_segments"] == 7,
         "seven complete replacement segments")
    manifest = data(BATCH / "FULL_READ_MANIFEST.json")
    need(manifest["new_files"] == notes and manifest["files"] == 50 and manifest["bytes"] == 953728
         and manifest["lines"] == 25951 and manifest["complete_segments"] == 201
         and manifest["rejected_segments"] == 4 and manifest["rejected_credit"] == 0,
         "full-read manifest exact content")
    need(sum(row["lines"] for row in notes) == 25951 and sum(row["bytes"] for row in notes) == 953728,
         "complete new source totals")

    context = data(BATCH / "CONTEXT_INPUT.json")
    context_map = unique(context["sources"], "path")
    need(len(context_map) == 7 and len(context["reads"]) == 8
         and context["coverage_credit"] == 0 and set(context_map).isdisjoint(note_map), "context gives zero new credit")
    for path, row in context_map.items():
        raw = raw_read(within(BATCH, row["file"]), row)
        need(row["git_blob"] == fixed[path]["sha"] and row["bytes"] == fixed[path]["size"],
             "context fixed source identity")
        need(len(raw.splitlines()) == row["lines"] and row["new_coverage_credit"] == 0
             and row["normal_full_git_fetch"] is True, "context scope")
    for row in context["reads"]:
        original = context_map[row["path"]]
        verify_slice(raw_read(within(BATCH, original["file"])), row, row["id"])
        need(row["git_blob"] == original["git_blob"] and row["display_complete"] is True
             and row["complete_display_pending"] is False and row["new_coverage_credit"] == 0,
             "context explicit partial display scope")

    coverage = data(BATCH / "CURRENT_COVERAGE.json")
    current_map = unique(coverage["current_reviewed_files"], "path")
    need(len(current_map) == coverage["current_reviewed_path_count"] == 1593
         and set(current_map) == set(prior_map) | set(note_map), "exact fixed candidate union")
    need(all(current_map[path] == row for path, row in prior_map.items()), "all inherited rows unchanged")
    need(coverage["new_full_read_files"] == notes, "exact new notes in coverage")
    for path, row in note_map.items():
        need(current_map[path] == dict(row, scope="new_full_semantic_coverage_same_blob_9b849"),
             "exact new full-read row")
    need(coverage["source_commit"] == OLD and coverage["source_tree"] == OLD_TREE
         and coverage["prior_root_review_git_blob"] == spec["external_inputs"]["prior_fixed_review"]["git_blob"],
         "coverage predecessor/tree binding")
    need(coverage["root_formally_accepted_at_delivery"] == 1543 and coverage["new_50_root_review_pending"] is True
         and coverage["formal_inherited_count"] == 1543 and coverage["inherited_pending_root_count"] == 0,
         "formal versus candidate preserved")
    counts = dict(collections.Counter(row["class"] for row in notes))
    need(counts == {"implementation_candidate": 29, "test_or_test_support_source": 20, "example_source": 1},
         "new classifications")
    for key in ("remaining_repository_class_counts", "remaining_hepta_class_counts"):
        expected = dict(prior[key])
        for category, count in counts.items():
            expected[category] -= count
        need(coverage[key] == expected and all(value >= 0 for value in expected.values()), "exact remaining counts")
    need(sum(coverage["remaining_repository_class_counts"].values()) == 12636 - 1593,
         "whole repository remains incomplete")
    directory_counts = decode(json.dumps(prior["hepta_directory_counts"]).encode())
    for row in notes:
        directory = "/".join(row["path"].split("/")[:2])
        directory_counts[directory]["unread"][row["class"]] -= 1
    need(directory_counts == coverage["hepta_directory_counts"], "directory residual counts")

    proof = data(BATCH / "DD25_TREE_TRANSITION_PROOF.actual.json")
    need(proof == external["accepted_tree_transition"], "exact accepted complete transition proof")
    tree_review = external["tree_transition_ROOT_review"]
    need(tree_review["normal"] is True and tree_review["old_commit"] == OLD
         and tree_review["new_commit"] == CURRENT and tree_review["new_tree"] == CURRENT_TREE
         and tree_review["independently_reconstructed_old_and_new_trees"] == 8,
         "prior ROOT complete tree reconstruction receipt")
    need(proof["old_commit"] == OLD and proof["new_commit"] == CURRENT
         and proof["old_tree"] == OLD_TREE and proof["new_tree"] == CURRENT_TREE
         and proof["changed_leaf_blobs"] == 4 and proof["new_or_removed_paths"] == 0,
         "fixed full-tree identity transition")
    changed = {}
    for level in proof["levels"]:
        need(level["entries"] - level["unchanged_entries"] == len(level["changed"]), "transition frontier counts")
        for row in level["changed"]:
            if row["old"]["type"] == "blob":
                changed[row["path"]] = row
    changed_names = {"codex-rs/hepta-intelligence/src/" + name for name in
                     ("prompt_delivery.rs", "prompt_delivery_tests.rs", "prompt_pipeline.rs", "prompt_pipeline_tests.rs")}
    need(set(changed) == changed_names and set(note_map).isdisjoint(changed), "new50 unaffected by exact four prompt changes")
    for path, row in changed.items():
        need(row["old"]["sha"] == fixed[path]["sha"] and row["old"]["size"] == fixed[path]["size"],
             "transition old leaf identity")
    for path, row in dd_map.items():
        expected = changed[path]["new"] if path in changed else fixed[path]
        need(row["git_blob"] == expected["sha"], "all prior DD25 blob identities")
        if "bytes" in row:
            need(row["bytes"] == expected["size"], "all prior DD25 byte sizes")
    transfer = data(BATCH / "DD25_SAME_BLOB_TRANSFER.json")
    need(transfer["fixed_commit"] == OLD and transfer["fixed_tree"] == OLD_TREE
         and transfer["dd25_commit"] == CURRENT and transfer["dd25_tree"] == CURRENT_TREE,
         "transfer explicit tree identities")
    need(transfer["accepted_prior_paths"] == 1545 and transfer["new_same_blob_paths"] == 50
         and transfer["candidate_paths"] == 1595 and transfer["root_acceptance_pending"] is True,
         "DD25 pending candidate counts")
    need(transfer["root_prior_dd25_review_git_blob"] == spec["external_inputs"]["prior_dd25_review"]["git_blob"]
         and transfer["tree_transition_proof_git_blob"] == spec["external_inputs"]["accepted_tree_transition"]["git_blob"],
         "transfer exact ROOT receipt pins")
    need(all(transfer["root_prior_dd25_coverage"][key] == spec["external_inputs"]["prior_dd25_coverage"][key]
             for key in ("bytes", "sha256", "git_blob")), "transfer prior complete coverage pin")
    transferred = unique(transfer["new_paths"], "path")
    need(set(transferred) == set(note_map), "all50 exact transfer names")
    dd_candidate = dict(dd_map)
    for path, row in note_map.items():
        need(transferred[path]["git_blob"] == row["git_blob"] == fixed[path]["sha"]
             and transferred[path]["bytes"] == row["bytes"], "same blob transfer identity")
        dd_candidate[path] = row
    need(len(dd_candidate) == 1595 and all(dd_candidate[path] == row for path, row in dd_map.items()),
         "complete DD25 union, inherited rows untouched")
    next_scope = data(BATCH / "NEXT_SCOPE_PLAN.json")
    future = unique(next_scope["files"], "path")
    need(len(future) == 50 and set(future).isdisjoint(current_map), "next50 are distinct and still unread")
    for path, row in future.items():
        need(row["git_blob"] == fixed[path]["sha"] and row["bytes"] == fixed[path]["size"]
             and row["read_credit"] == 0, "next scope exact pin with zero credit")
    need(sum(row["bytes"] for row in future.values()) == next_scope["total_bytes"] == 762263,
         "next scope size")
    need(next_scope["previous_paths_formally_root_accepted"] == 1543
         and next_scope["previous_paths_after_batch32_candidate"] == 1593, "next scope acceptance distinction")

    for path, pin in list(READS.items()):
        raw_read(Path(path), pin, fresh=True)
    result = {"schema": "hepta.batch32.independent-peer-metadata-reception.v1",
              "normal": True, "checks": CHECKS, "source_files": 50, "source_bytes": 953728,
              "source_lines": 25951, "payloads": 36, "payload_bytes": 2961016,
              "complete_display_segments": 201, "rejected_zero_credit_segments": 4,
              "complete_replacement_segments": 7, "context_files": 7, "context_spans": 8,
              "context_new_credit": 0, "source_semantic_reads_by_receiver": 0,
              "source_semantic_credit_origin": "P audit agent complete source reading and explicit ledger; this receiver verifies bytes/ranges/sets.",
              "formal_prior_fixed": 1543, "formal_prior_dd25": 1545,
              "verified_candidate_fixed": 1593, "verified_candidate_dd25": 1595,
              "ROOT_final_acceptance_pending": True, "whole_repository_complete": False,
              "fixed_commit": OLD, "fixed_tree": OLD_TREE, "mapped_current_commit": CURRENT,
              "mapped_current_tree": CURRENT_TREE, "live_branch_tip_queried_here": False,
              "DD25_identity_basis": "Pinned normal ROOT complete tree-transition proof and original full tree; no changed blob inherited as unchanged.",
              "next_source_files": 50, "next_source_bytes": 762263, "all_input_postimages_equal": True,
              "project_tests_models_solvers_H_ref_calls": 0,
              "actual_cpu_seconds": time.process_time() - CPU_START,
              "actual_wall_seconds": time.monotonic() - START, "total_input_bytes_read": READ_BYTES}
    unions = {"schema": "hepta.batch32.verified-candidate-unions.v1", "ROOT_acceptance_pending": True,
              "fixed": {"commit": OLD, "tree": OLD_TREE, "rows": [
                  {"path": path, "git_blob": current_map[path]["git_blob"]} for path in sorted(current_map)]},
              "dd25": {"commit": CURRENT, "tree": CURRENT_TREE, "rows": [
                  {"path": path, "git_blob": dd_candidate[path]["git_blob"]} for path in sorted(dd_candidate)]}}
    return result, unions, coverage_rows


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", required=True)
    parser.add_argument("--input-sha256", required=True)
    args = parser.parse_args()
    input_path = Path(args.input)
    need(input_path == PEER / "INPUT.json", "one fixed metadata contract")
    raw = raw_read(input_path, {"sha256": args.input_sha256})
    spec = decode(raw)
    need(spec["schema"] == "hepta.batch32.independent-peer-input.v1"
         and spec["budget"] == LIMITS, "explicit metadata-only budget")
    raw_read(Path(__file__).resolve(), spec["receiver"])
    output = PEER / "actual_one"
    need(spec["output"] == str(output) and not output.exists(), "exclusive new receiver identity")
    output.mkdir(parents=False, exist_ok=False)
    outputs = []
    total = 0
    def write(name, value):
        nonlocal total
        body = (json.dumps(value, ensure_ascii=False, indent=2, allow_nan=False) + "\n").encode("utf-8")
        total += len(body)
        need(total <= LIMITS["total_output_bytes"], "bounded metadata outputs")
        with (output / name).open("xb") as stream:
            stream.write(body)
            stream.flush()
            os.fsync(stream.fileno())
        outputs.append({"name": name, **identity(body)})
    try:
        result, unions, coverage_rows = receive(spec)
        result["input"] = {"path": str(input_path), **identity(raw)}
        write("VERIFIED_UNIONS.json", unions)
        write("READ_COVERAGE.json", coverage_rows)
        write("INPUT_POSTIMAGES.json", READS)
        write("RESULT.json", result)
        write("MANIFEST.json", {"schema": "hepta.batch32.peer-metadata-manifest.v1",
                               "normal": True, "payloads": list(outputs),
                               "payload_bytes": total, "ROOT_acceptance_pending": True})
        print(json.dumps({"normal": True, "checks": result["checks"], "files": len(outputs),
                          "bytes": total, "result": next(row for row in outputs if row["name"] == "RESULT.json"),
                          "ROOT_final_acceptance_pending": True}))
        return 0
    except Exception as error:
        failure = {"normal": False, "checks": CHECKS, "type": type(error).__name__,
                   "reason": str(error), "traceback": traceback.format_exc(),
                   "science_project_H_ref_calls": 0, "known_outputs": outputs}
        body = (json.dumps(failure, ensure_ascii=False, indent=2) + "\n").encode()
        with (output / "FAILURE.json").open("xb") as stream:
            stream.write(body)
        print(body.decode(), end="")
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
