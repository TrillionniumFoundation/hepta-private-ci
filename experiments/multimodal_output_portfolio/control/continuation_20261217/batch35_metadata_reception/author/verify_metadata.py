"""Pure metadata receiver for fixed B35; never imports or executes repository source."""
import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent
CHECKS = 0

def need(value, label):
    global CHECKS
    CHECKS += 1
    if not value:
        raise AssertionError(label)

def pins(data):
    return {
        "bytes": len(data),
        "sha256": hashlib.sha256(data).hexdigest(),
        "git_blob": hashlib.sha1(b"blob " + str(len(data)).encode() + b"\0" + data).hexdigest(),
    }

def load_json(path):
    return json.loads(path.read_text(encoding="utf-8"))

def verify_pin(path, expected):
    data = path.read_bytes()
    found = pins(data)
    for key in ("bytes", "sha256", "git_blob"):
        need(found[key] == expected[key], f"file identity: {path.name} {key}")
    return data

def mapping(rows, label):
    result = {row["path"]: row for row in rows}
    need(len(result) == len(rows), label + " unique")
    return result

def main():
    control = load_json(ROOT / "VERIFICATION_INPUTS.json")
    for item in control["files"]:
        need(not Path(item["file"]).is_absolute() and ".." not in Path(item["file"]).parts, "local payload path")
        verify_pin(ROOT / item["file"], item)
    inputs = {}
    for name in ("prior_coverage", "formal_fixed_coverage", "formal_dd25_coverage", "fixed_tree"):
        item = control[name]
        data = verify_pin(ROOT / item["relative_path"], item)
        inputs[name] = json.loads(data)

    scope = load_json(ROOT / "FIXED_SCOPE_INPUT.json")
    complete = load_json(ROOT / "COMPLETE_READ_INPUT.json")
    ledger = load_json(ROOT / "READ_LEDGER.json")
    manifest = load_json(ROOT / "FULL_READ_MANIFEST.json")
    identities = load_json(ROOT / "SOURCE_IDENTITIES.json")
    classification = load_json(ROOT / "SOURCE_CLASSIFICATION.final.json")
    fetches = load_json(ROOT / "SOURCE_FETCH_LEDGER.actual.json")
    received = load_json(ROOT / "LOCAL_SOURCE_RECEPTION.actual.json")
    current = load_json(ROOT / "CURRENT_COVERAGE.json")
    transfer = load_json(ROOT / "DD25_SAME_BLOB_TRANSFER.json")
    transition = load_json(ROOT / "DD25_TREE_TRANSITION_PROOF.actual.json")
    next_scope = load_json(ROOT / "NEXT_SCOPE_PLAN.json")
    context = load_json(ROOT / "CONTEXT_INPUT.json")
    rejected = load_json(ROOT / "REJECTED_DISPLAYS.json")

    fixed_commit = "9b849ab60cb26677831b3fcac409317093e9585e"
    fixed_tree = "87bc796d1993c52fb13ebd1a45edd7b0cc446af2"
    for item in (scope, complete, manifest, current, next_scope):
        need(item["source_commit"] == fixed_commit, "fixed commit")
        need(item["source_tree"] == fixed_tree, "fixed tree")
    tree = inputs["fixed_tree"]
    need(tree["commit"] == fixed_commit and tree["root_tree"] == fixed_tree and tree["complete"], "complete fixed tree")
    fixed = {row["path"]: row for row in tree["entries"] if row["type"] == "blob"}
    need(len(fixed) == 12636, "original full blob count")

    menu = mapping(scope["files"], "fixed scope")
    notes = mapping(complete["notes"], "semantic notes")
    source_ids = mapping(identities, "source identities")
    fetched = mapping(fetches, "normal Git fetches")
    need(set(menu) == set(notes) == set(source_ids) == set(fetched), "exact 50 source sets")
    need(len(menu) == 50, "50 menu")
    need(sum(row["bytes"] for row in menu.values()) == 391075, "menu bytes")
    need(complete["source_execution"] is False and complete["tests_execution"] is False, "no project/test execution")
    need(complete["context_full_file_credit"] == 0, "no extra context credit")
    need(ledger["rows"] == complete["reads"] and ledger["rejected"] == complete["rejected"] == rejected, "ledger equality")
    need(manifest["new_files"] == complete["notes"], "full manifest exact notes")

    rows = {row["id"]: row for row in complete["reads"]}
    need(len(rows) == len(complete["reads"]) == 106, "unique 106 displays")
    accepted = [r for r in rows.values() if r["display_complete"] and r["read_credit"] == 1]
    refused = [r for r in rows.values() if r.get("display_rejected")]
    need(len(accepted) == 104 and len(refused) == 2, "104 complete two rejected")
    need({r["id"] for r in refused} == {"b35r031", "b35r032"}, "exact rejected identities")
    need(ledger["complete"] == 104 and ledger["attempts"] == 106, "ledger totals")
    need(ledger["rejected_credit"] == 0 and ledger["complete_replacement_segments"] == 2, "replacement totals")
    plans = load_json(ROOT / "RANGE_PLAN.json") + load_json(ROOT / "RANGE_PLAN_SUPPLEMENT.final.json")
    planned = {r["planned_id"]: r for r in plans}
    need(len(planned) == len(plans) == 106, "fixed original plus supplement")

    source_bytes = {}
    source_lines = {}
    class_counts = {}
    hepta_counts = {}
    local_receipts = {r["file"]: r for r in received["b35_sources"]}
    need(received["successful_receiver"]["terminal"]["exit_code"] == 0, "local receiver normal terminal")
    need(len(local_receipts) == 50, "local source receipts")
    need(received["original_session_terminal_proven"] is False, "old UNKNOWN preserved")
    for path, note in notes.items():
        need(path in fixed, "fixed source path")
        expected = source_ids[path]
        data = verify_pin(ROOT / "sources" / path, expected)
        source_bytes[path] = data
        text = data.decode("utf-8")
        lines = text.splitlines(keepends=True)
        source_lines[path] = lines
        need(len(lines) == note["lines"] == expected["lines"], "full line count")
        need(len(text) == note["characters"], "source char count")
        need(note["bytes"] == len(data) == fixed[path]["size"] == menu[path]["bytes"], "source byte agreement")
        need(note["git_blob"] == fixed[path]["sha"] == menu[path]["git_blob"] == expected["git_blob"], "fixed source blob")
        need(note["sha256"] == expected["sha256"], "source SHA note")
        need(note["semantic_read_complete"] is True and note["read_credit"] == 1, "full semantic credit")
        need(note["local_exact"] is True and note["normal_full_git_fetch"] is True, "normal full transport and local check")
        need(note["local_materialization_pending"] is False, "source locally complete")
        need(note["semantic_summary_zh"] and note["product_chain_zh"] and note["limitations"], "substantive note fields")
        need(fetched[path]["normal_full_git_fetch"] and fetched[path]["read_credit"] == 0, "fetch is zero semantic credit")
        receipt = local_receipts[note["local_path"]]
        for key in ("bytes", "sha256", "git_blob"):
            need(receipt[key] == expected[key], "local reception pin")
        need(receipt["action"] in ("exclusive_created", "existing_identical"), "safe materialization")
        pieces = sorted((r for r in accepted if r["path"] == path), key=lambda r: r["start_line"])
        position = 1
        for row in pieces:
            need(row["start_line"] == position, "no gap or duplicate full-read range")
            position = row["end_line"] + 1
        need(position == len(lines) + 1, "complete EOF")
        need(note["read_ids"] == [r["id"] for r in pieces], "note exact visible read ids")
        need(note["read_ranges"] == [[r["start_line"], r["end_line"]] for r in pieces], "note exact ranges")
        for key_range in note["key_ranges"]:
            a, b = key_range["lines"]
            need(1 <= a <= b <= len(lines), "semantic cited line bounds")
        category = note["class"]
        need(category == classification["categories"][path] == expected["class"], "declared source class")
        class_counts[category] = class_counts.get(category, 0) + 1
        need(note["hepta"] == path.startswith("codex-rs/hepta-"), "Hepta scope")
        if note["hepta"]:
            hepta_counts[category] = hepta_counts.get(category, 0) + 1

    for row in rows.values():
        path = row["path"]
        need(path in notes, "read source is fixed menu")
        plan = planned[row["id"]]
        for key in ("path", "git_blob", "start_line", "end_line", "range_bytes", "range_sha256"):
            need(row[key] == plan[key], "planned range identity")
        need(row["complete_display_pending"] is False, "no pending credit")
        need(row["tool_chunk_id"] is None and row["cached_display_id"].startswith("b35_cached_display_"), "cached display is not exec chunk")
        need(row["git_blob"] == notes[path]["git_blob"], "read source identity")
        a, b = row["start_line"], row["end_line"]
        need(1 <= a <= b <= len(source_lines[path]), "read range bounds")
        part = "".join(source_lines[path][a - 1:b]).encode("utf-8")
        need(len(part) == row["range_bytes"], "visible range bytes")
        need(hashlib.sha256(part).hexdigest() == row["range_sha256"], "visible range SHA")
        if row.get("display_rejected"):
            need(not row["display_complete"] and row["read_credit"] == 0 and row["rejection_reason"], "rejected has zero credit")
        else:
            need(row["display_complete"] and row["read_credit"] == 1, "accepted complete display")

    used_replacements = set()
    for row in refused:
        replacements = row["replaced_by"]
        need(replacements == row["replacement_ids"], "replacement aliases equal")
        need(len(replacements) == 1, "exact one-to-one replacement")
        replacement = rows[replacements[0]]
        need(replacement["id"] not in used_replacements, "replacement not reused")
        used_replacements.add(replacement["id"])
        need(replacement["display_complete"] and replacement["read_credit"] == 1, "replacement complete")
        for key in ("path", "git_blob", "start_line", "end_line", "range_bytes", "range_sha256"):
            need(replacement[key] == row[key], "replacement exact original bytes")
    need(used_replacements == {"b35r105", "b35r106"}, "replacement menu")
    need(class_counts == {"implementation_candidate": 30, "test_or_test_support_source": 20}, "30/20 class counts")
    need(hepta_counts == {"implementation_candidate": 15, "test_or_test_support_source": 12}, "15/12 Hepta counts")
    need(sum(n["lines"] for n in notes.values()) == 11073, "full source line total")
    need(manifest["bytes"] == 391075 and manifest["lines"] == 11073 and manifest["files"] == 50, "manifest counts")

    prior = mapping(inputs["prior_coverage"]["current_reviewed_files"], "prior candidate")
    formal = mapping(inputs["formal_fixed_coverage"]["current_reviewed_files"], "formal accepted")
    union = mapping(current["current_reviewed_files"], "current union")
    need(len(prior) == 1693 and len(formal) == 1593, "prior candidate and formal counts")
    need(set(formal) <= set(prior) and not set(prior).intersection(notes), "formal inheritance and unique new paths")
    need(set(union) == set(prior) | set(notes) and len(union) == 1743, "exact candidate union")
    for path, entry in prior.items():
        need(union[path] == entry, "inherited note unchanged")
        need(entry["git_blob"] == fixed[path]["sha"] and entry["bytes"] == fixed[path]["size"], "prior same fixed blob")
    for path, entry in formal.items():
        need(prior[path]["git_blob"] == entry["git_blob"] == fixed[path]["sha"], "formal same fixed blob")
    for path, note in notes.items():
        need(union[path] == note, "new note exactly inherited into union")
    need(current["new_full_read_files"] == complete["notes"], "new coverage notes")
    need(current["root_formally_accepted_at_delivery"] == 1593 and current["new_50_root_review_pending"], "ROOT authority preserved")
    need(current["formal_inherited_count"] == 1593 and current["inherited_pending_root_count"] == 100, "pending counts precise")
    need(current["inherited_pending_batches"] == ["B33", "B34"], "pending batches")
    remaining = dict(inputs["prior_coverage"]["remaining_repository_class_counts"])
    remaining_hepta = dict(inputs["prior_coverage"]["remaining_hepta_class_counts"])
    for category, count in class_counts.items():
        remaining[category] -= count
    for category, count in hepta_counts.items():
        remaining_hepta[category] -= count
    need(remaining == current["remaining_repository_class_counts"], "remaining full repository classes")
    need(remaining_hepta == current["remaining_hepta_class_counts"], "remaining Hepta classes")

    need(transition["old_commit"] == fixed_commit and transition["new_commit"] == transfer["dd25_commit"], "DD25 transition commit")
    need(transition["old_tree"] == fixed_tree and transition["new_tree"] == transfer["dd25_tree"], "DD25 tree identities")
    changed = {row["path"] for level in transition["levels"] for row in level["changed"] if row["old"]["type"] == "blob"}
    need(transition["changed_leaf_blobs"] == 4, "transition explicit changed count")
    need(len(changed) == 4 and not transition["new_or_removed_paths"], "only original four changed prompt leaves")
    dd_formal = mapping(inputs["formal_dd25_coverage"]["current_reviewed_files"], "formal DD25")
    pending = mapping(transfer["pending_predecessor_paths"], "pending DD25")
    dd_new = mapping(transfer["new_paths"], "new DD25")
    need(len(dd_formal) == 1595 and len(pending) == 100 and len(dd_new) == 50, "DD25 scope counts")
    need(not (set(dd_formal) & set(pending) or set(dd_formal) & set(dd_new) or set(pending) & set(dd_new)), "DD25 no duplicate credit")
    need(set(dd_new) == set(notes), "DD25 exact new set")
    for path, entry in {**pending, **dd_new}.items():
        need(path not in changed, "changed old blob never transferred")
        need(entry["git_blob"] == fixed[path]["sha"] and entry["bytes"] == fixed[path]["size"], "same-blob DD25 transfer")
    need(len(set(dd_formal) | set(pending) | set(dd_new)) == transfer["candidate_paths"] == 1745, "DD25 exact candidate union")
    need(transfer["accepted_prior_paths"] == 1595 and transfer["root_acceptance_pending"], "DD25 formal count")
    need(transfer["changed_prompt_blobs_inherited_as_new"] is False, "explicit no automatic changed credit")

    need(context["new_full_file_credit"] == 0 and len(context["sources"]) == 2 and len(context["reads"]) == 2, "bounded context scope")
    for item in context["sources"]:
        data = verify_pin(ROOT / item["file"], item)
        need(item["git_blob"] == fixed[item["path"]]["sha"] and item["full_file_coverage_credit"] == 0, "context identity zero credit")
        lines = data.decode("utf-8").splitlines(keepends=True)
        for row in (r for r in context["reads"] if r["path"] == item["path"]):
            part = "".join(lines[row["start_line"] - 1:row["end_line"]]).encode("utf-8")
            need(row["display_complete"] and row["read_credit"] == 1 and row["new_path_credit"] == 0, "limited context display")
            need(len(part) == row["range_bytes"] and hashlib.sha256(part).hexdigest() == row["range_sha256"], "context exact range")

    next_paths = mapping(next_scope["files"], "next unread")
    need(len(next_paths) == 50 and sum(r["bytes"] for r in next_paths.values()) == 418691, "next fixed menu")
    need(next_scope["source_semantics_unread"] and next_scope["execution_forbidden"], "next menu zero semantic credit")
    need(not set(next_paths).intersection(union), "next all unique unread")
    for path, row in next_paths.items():
        need(path in fixed and row["git_blob"] == fixed[path]["sha"] and row["bytes"] == fixed[path]["size"], "next fixed tree identity")

    summary = {
        "schema": "hepta-batch35-pure-metadata-verification-v1",
        "status": "complete",
        "observer": "/root/promise_finalize_v3",
        "root_acceptance": False,
        "checks": CHECKS,
        "source_files": 50,
        "source_bytes": 391075,
        "source_lines": 11073,
        "complete_segments": 104,
        "rejected_segments": 2,
        "rejected_credit": 0,
        "replacement_segments": 2,
        "context_full_file_credit": 0,
        "formal_fixed_paths": 1593,
        "formal_dd25_paths": 1595,
        "candidate_fixed_paths": 1743,
        "candidate_dd25_paths": 1745,
        "next_unread_files": 50,
        "next_unread_bytes": 418691,
        "repository_code_executed": False,
        "tests_executed": False,
        "science_executed": False,
        "h_called": False,
        "ref_updated": False,
        "verifier": pins(Path(__file__).read_bytes()),
    }
    encoded = (json.dumps(summary, ensure_ascii=False, indent=2) + "\n").encode("utf-8")
    output = ROOT / "METADATA_VALIDATION.actual.json"
    with output.open("xb") as handle:
        handle.write(encoded)
    print(json.dumps(summary, ensure_ascii=False, separators=(",", ":")))

if __name__ == "__main__":
    main()
