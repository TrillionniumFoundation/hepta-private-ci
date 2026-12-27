"""Bind the two fixed worlds to the completed lazy scan; no Fraction arithmetic."""
import json

OLD_KEY = "wsp601614-all177-two-law-lazy-envelope-20261221-v1"
FIXED = ((84, "exposed128_iid_35", 572, (124,)),
         (102, "exposed128_iid_53", 516, (42, 61)))
ROW_COLUMNS = ["state", "R3_action", "e6_action", "independent_delta_sign",
               "learned_delta_sign", "selected_action_or_255", "selection_reason",
               "R3_Gamma_records", "e6_Gamma_records"]

def need(ok, why):
    if not ok:
        raise ValueError(why)

def identity(item):
    return {k: item[k] for k in ("bytes", "sha256")}

def unique_pairs(pairs):
    out = {}
    for k, v in pairs:
        need(k not in out, "no duplicate JSON key")
        out[k] = v
    return out

def decode(raw):
    def bad(value):
        raise ValueError("nonfinite JSON literal: " + value)
    return json.loads(raw, object_pairs_hook=unique_pairs, parse_constant=bad)

def descriptors(p):
    old = p["prior_lazy"]
    result = [old[k] for k in ("process", "entry", "result", "index", "protocol", "envelope")]
    for item in old["worlds"]:
        result.extend([item["summary"], item["plan"], *item["pages"]])
    return result

def exact_hex_pair(pair):
    need(type(pair) is list and len(pair) == 2, "complete saved rational pair")
    for pos, value in enumerate(pair):
        need(type(value) is str and 0 < len(value) <= 8193, "bounded saved hexadecimal word")
        negative = value.startswith("-")
        digits = value[1:] if negative else value
        need(not (pos == 1 and negative) and digits != "" and
             all(c in "0123456789abcdef" for c in digits) and
             (digits == "0" or digits[0] != "0"), "canonical hexadecimal spelling")
        need(not negative or digits != "0", "no integer negative zero")
        if pos == 1:
            need(digits != "0", "positive saved denominator")
    return not pair[0].startswith("-")

def gamma_record(record, parent, sign, same):
    need(type(record) is list and len(record) == 3 and type(record[0]) is int,
         "complete saved Gamma branch record")
    code, passed, value = record
    if same:
        need(record == [1, True, None], "same-action common Bellman proof")
    elif code == 2:
        need(parent == 1 and sign >= 0 and passed is True and value is None,
             "original e6 nonnegative-delta branch")
    elif code == 3:
        need(parent == 0 and sign <= 0 and passed is True and value is None,
             "original R3 nonpositive-delta branch")
    elif code == 4:
        need(type(passed) is bool and passed == exact_hex_pair(value)
             and ((parent == 0 and sign > 0) or (parent == 1 and sign < 0)),
             "saved exact numeric branch, sign and parent direction")
    elif code == 5:
        need(parent == 0 and passed is None and value is None,
             "original unrequested R3 branch")
    else:
        raise ValueError("saved branch outside original lazy schema")

def check_row(row, index, a0, a1, planned):
    need(type(row) is list and len(row) == 9 and type(row[0]) is int and row[0] == index,
         "complete ascending nine-field saved row")
    need(all(type(row[k]) is int and 0 <= row[k] < 6 for k in (1, 2))
         and row[1:3] == [a0, a1], "both complete action byte axes")
    need(all(type(row[k]) is int and row[k] in (-1, 0, 1) for k in (3, 4)),
         "two saved delta signs")
    need(type(row[5]) is int and row[5] in (0, 1, 2, 3, 4, 5, 255)
         and row[5] == planned and type(row[6]) is int and row[6] in (1, 2, 3, 4),
         "whole saved plan and decision schema")
    need(all(type(row[k]) is list and len(row[k]) == 2 for k in (7, 8)),
         "both two-law Gamma decision axes")
    same = a0 == a1
    for parent in (0, 1):
        for law in (0, 1):
            gamma_record(row[7 + parent][law], parent, row[3 + law], same)
    if same:
        need(row[5:7] == [a1, 1], "same action retained")
        if a0 in (0, 4, 5):
            need(row[3:5] == [0, 0], "common terminal saved values")
    else:
        need(all(g[0] in (2, 4) for g in row[8]), "e6 was fully requested")
        e6_pass = all(g[1] is True for g in row[8])
        if e6_pass:
            need(row[7] == [[5, None, None], [5, None, None]]
                 and row[5:7] == [a1, 2], "original e6 preference and skipped R3")
        else:
            need(all(g[0] in (3, 4) for g in row[7]), "R3 was requested after e6 failed")
            r3_pass = all(g[1] is True for g in row[7])
            need(row[5:7] == ([a0, 3] if r3_pass else [255, 4]),
                 "original restore-or-conflict decision")

def bind(p, read_bound, body, cached):
    old = p["prior_lazy"]
    need([(x["ordinal"], x["case_id"]) for x in old["worlds"]]
         == [(x[0], x[1]) for x in FIXED], "fixed two source worlds")
    objects = {name: decode(read_bound(old[name]))
               for name in ("process", "entry", "result", "index", "protocol", "envelope")}
    process, entry, result, index, old_protocol, envelope = (
        objects[k] for k in ("process", "entry", "result", "index", "protocol", "envelope"))
    need(process["schema"] == "all177-lazy-local-process-v1"
         and process["scientific_key"] == OLD_KEY and process["overall_passed"] is True
         and process["scientific_completed"] is True and process["collection_complete"] is True
         and process["full_scientific_manifest_verified"] is True
         and process["ending_source_readback_passed"] is True
         and process["child_launch_attempts"] == 1 and process["child_returncode"] == 0
         and process["timeout"] is False and process["unknown_launch_outcome"] is False
         and process["automatic_retry"] is False and process["errors"] == []
         and type(process["child_wait4"]) is dict, "actual once-completed local parent")
    need(entry["key"] == result["key"] == old_protocol["key"] == envelope["scientific_key"] == OLD_KEY
         and entry["scientific_completed"] is True and entry["entry_exit_code"] == 0
         and entry["errors"] == [] and entry["runtime_denials"] == []
         and entry["is_independent_watchdog"] is False, "actual prior worker entry")
    need(identity(entry["result"]) == identity(old["result"])
         and identity(result["output_index"]) == identity(old["index"])
         and identity(envelope["protocol"]) == identity(old["protocol"]),
         "entry/result/index and actual envelope/protocol commitments")
    need(result["schema"] == "all177-ungrouped-lazy-result-v1"
         and result["scientific_completed"] is True
         and result["status"] == "COMPLETE_LAZY_SUFFICIENT_ACTION_SCAN"
         and result["errors"] == [] and result["denied_events"] == []
         and result["output_poisoned"] is False and result["Fresh6_read"] is False,
         "completed original scientific scan, not a new Boolean attestation")
    need(result["all_worlds_have_complete_two_parent_sufficient_plan"] is False,
         "retain the actual unresolved three-state parent result")
    need(index["poisoned"] is False and index["self_and_RESULT_and_ENTRY_excluded"] is True,
         "original complete output index")
    retained = {x["relative_path"]: x for x in process["retained_outputs"]}
    indexed = {x["name"]: x for x in index["files"]}
    need(len(retained) == len(process["retained_outputs"])
         and len(indexed) == len(index["files"]), "unique actual parent/index members")
    for role, name in (("entry", "ENTRY_RESULT.json"), ("result", "RESULT.json"),
                       ("index", "OUTPUT_INDEX.json")):
        need(identity(retained["scientific/" + name]) == identity(old[role]),
             "top-level actual bytes bound by the parent")
    need(old_protocol["data_files"] == p["data_files"]
         and old_protocol["provenance"] == p["provenance"],
         "same complete original 1239 input and original-producer provenance map")
    need(len(p["data_files"]) == 1239 and sum(x["bytes"] for x in p["data_files"]) == 4400322,
         "full original compressed byte axis")
    for role in ("binder", "runtime", "pages"):
        need(identity(old_protocol["sources"][role]) == identity(p["sources"][role]),
             "unchanged source-bound original helper")
    need(old_protocol["row_columns"] == ROW_COLUMNS
         and old_protocol["fixed_order"] == {"cases": 177, "grouped": False,
             "laws": ["independent", "learned"], "parent_preference": ["e6", "r3"],
             "root": 0, "states": 76984}
         and old_protocol["unresolved_action_sentinel"] == 255,
         "original full row/decision contract")
    cases = result["cases"]
    need(type(cases) is list and len(cases) == len(body) == 177
         and all(x["ordinal"] == i and x["case_id"] == body[i]["case"]["case_id"]
                 and x["states"] == body[i]["case"]["states"] for i, x in enumerate(cases)),
         "same full original 177-case identity axis")
    conflicts = [(x["ordinal"], x["two_parent_sufficient_conflicts"]) for x in cases
                 if x["two_parent_sufficient_conflicts"]]
    need(conflicts == [(84, 1), (102, 2)], "all original restricted conflicts")
    out, audit = {}, []
    for desc, (ordinal, case_id, n, fixed_states) in zip(old["worlds"], FIXED):
        item, compact = body[ordinal], cases[ordinal]
        case, selected = item["case"], item["selected"]
        need(case["case_id"] == case_id and case["states"] == n and case["root"] == 0,
             "fixed source world metadata")
        def member(raw_item, saved_item):
            name = saved_item["name"]
            need(identity(raw_item) == identity(saved_item) == identity(indexed[name])
                 == identity(retained["scientific/" + name]), "full actual parent/index member chain")
            need(saved_item["complete"] is True and saved_item["fsync_completed"] is True
                 and indexed[name]["complete"] is True and indexed[name]["fsync_completed"] is True,
                 "completed durable prior member")
            return read_bound(raw_item)
        summary_raw = member(desc["summary"], compact["summary_file"])
        summary = decode(summary_raw)
        local = summary["summary"]
        need(all(local[k] == v for k, v in compact.items()
                 if k not in ("summary_file", "root_delta_signs")),
             "actual RESULT summary matches complete per-world summary")
        need(local["root_record"][3:5] == compact["root_delta_signs"]
             and local["plan_is_neural_candidate"] is False
             and local["unresolved_action_sentinel"] == 255, "original abstract-plan semantics")
        page_info = summary["pages"]
        need(page_info["completed_row_writes"] == n
             and page_info["state_order"] == "original ascending index"
             and page_info["page_bytes_max"] == 524288 and page_info["page_rows_max"] == 256
             and page_info["row_bytes_max"] == 65536
             and len(page_info["parts"]) == len(desc["pages"]) == 3,
             "all complete prior state pages")
        rows = []
        for raw_item, saved_item in zip(desc["pages"], page_info["parts"]):
            need(saved_item["first_state"] == len(rows)
                 and type(saved_item["completed_row_writes"]) is int
                 and 0 < saved_item["completed_row_writes"] <= 256, "contiguous prior page spans")
            raw = member(raw_item, saved_item)
            need(len(raw) <= 524288 and raw.endswith(b"\n"), "whole bounded JSONL page")
            lines = raw.splitlines()
            need(len(lines) == saved_item["completed_row_writes"]
                 and all(0 < len(line) + 1 <= 65536 for line in lines), "every saved complete row")
            rows.extend(decode(line) for line in lines)
        plan = member(desc["plan"], summary["abstract_plan"])
        a0 = cached[selected["r3/ACTIONS.u8"]["recovered_path"]]
        a1 = cached[selected["e6/ACTIONS.u8"]["recovered_path"]]
        need(len(rows) == len(plan) == len(a0) == len(a1) == n, "whole four original axes")
        for i, row in enumerate(rows):
            check_row(row, i, a0[i], a1[i], plan[i])
        need(tuple(i for i, row in enumerate(rows) if row[6] == 4) == fixed_states
             and tuple(i for i, value in enumerate(plan) if value == 255) == fixed_states,
             "all and only the frozen conflict states may change")
        need(rows[0] == local["root_record"], "same complete saved root row")
        observed = {
            "states": n,
            "same_action": sum(row[1] == row[2] for row in rows),
            "different_action": sum(row[1] != row[2] for row in rows),
            "kept_e6": sum(row[6] in (1, 2) for row in rows),
            "restored_R3": sum(row[6] == 3 for row in rows),
            "two_parent_sufficient_conflicts": sum(row[6] == 4 for row in rows),
            "proof_records": sum(g[0] in (1, 2, 3) for row in rows for pair in row[7:9] for g in pair),
            "numeric_gamma_records": sum(g[0] == 4 for row in rows for pair in row[7:9] for g in pair),
            "unrequested_records": sum(g[0] == 5 for row in rows for pair in row[7:9] for g in pair)}
        need(all(local[k] == value for k, value in observed.items()),
             "whole saved row metadata equals original actual counts")
        out[ordinal] = {"case": case, "selected": selected, "rows": rows, "plan": plan}
        audit.append({"ordinal": ordinal, "case_id": case_id, "states": n,
                      "conflict_states": list(fixed_states), "saved_counts": observed,
                      "summary": identity(desc["summary"]), "plan": identity(desc["plan"]),
                      "pages": [identity(x) for x in desc["pages"]]})
    return out, {"prior_key": OLD_KEY, "parent": identity(old["process"]),
        "entry": identity(old["entry"]), "result": identity(old["result"]),
        "output_index": identity(old["index"]), "protocol": identity(old["protocol"]),
        "envelope": identity(old["envelope"]), "worlds": audit,
        "whole_saved_rows_schema_and_plan_bound": 1088,
        "all_original_conflicts_bound": 3, "new_Fraction_arithmetic_during_binding": 0,
        "new_Gamma_during_binding": 0,
        "parent_terminal_is_actual_local_receipt_not_provider_attestation": True}
