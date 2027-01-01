"""Only read retained originals and counts; never import the candidate or oracle."""
import hashlib
import json
import math
from pathlib import Path
import struct
from actions_io import bounded_read, exact_path, inventory, pin
from route_support import BASE, SCIENCE_BYTES, json_file, require

CASE_IDS = ("C01", "C02", "C03", "C04", "C05", "C06A", "C06B",
            "C07", "C08", "C09", "C10", "C11", "C12", "C13")
REFERENCE_IDS = tuple("Q" + str(i).zfill(2) for i in range(1, 14))
TOP = {"SOURCE_BEFORE.json", "ENVIRONMENT.json", "FIXTURE_SPECIFICATIONS.json",
       "CANDIDATE_ORIGINALS_SEAL.json", "REFERENCE_SUMMARY.json", "SOURCE_AFTER.json",
       "QUALIFICATION.json", "ORIGINALS.json", "COMPLETE.json"}
WORK_KEYS = ("public_calls", "prepare_calls", "evaluation_entries",
             "evaluation_completed", "inverse_steps", "logit_macs")
REF_WORK = ("reference_attempts", "reference_returns", "prediction_context_attempts",
            "prediction_context_returns", "node_attempts", "node_returns",
            "inverse_attempts", "inverse_calls", "inverse_iterations_completed", "h_evaluations")


def validate(root, run):
    root = Path(root)
    rows, total = inventory(root)
    require(0 < len(rows) <= 512 and total <= SCIENCE_BYTES, "SCIENCE_CAPACITY")
    require(all("/" not in r["path"] and r["path"].endswith(".json") for r in rows),
            "WRITER_FLAT_JSON_ONLY")
    require(len({r["path"] for r in rows}) == len(rows), "UNIQUE_ORIGINAL_NAMES")
    by_name = {r["path"]: r for r in rows}
    require("FAILED.json" not in by_name, "ORIGINAL_FAILED_PRESENT")
    require(all(r["bytes"] <= 524288 for r in rows), "NORMAL_WRITER_FILE_CAP")
    objects, wire_counts = {}, {"f64_words": 0, "arrays": 0, "array_bytes": 0}
    checks = []

    def gate(code, condition):
        require(condition, code)
        checks.append(code)

    def words(value, depth=0):
        require(depth <= 32, "READBACK_JSON_DEPTH")
        if type(value) is dict:
            kind = value.get("kind")
            if kind == "f64":
                raw = bytes.fromhex(value["word_be"])
                require(len(raw) == 8, "SCALAR_WORD_SIZE")
                number = struct.unpack(">d", raw)[0]
                require(number.hex() == value["float_hex"] and math.isfinite(number),
                        "EXACT_FINITE_SCALAR_WORD")
                wire_counts["f64_words"] += 1
            elif kind == "array":
                shape = value["shape"]
                require(type(shape) is list and len(shape) <= 4
                    and all(type(x) is int and 0 <= x <= 4096 for x in shape),
                    "ARRAY_SHAPE")
                count = math.prod(shape)
                require(count <= 4096 and value["dtype"] in ("<f8", ">f8")
                    and value["order"] == "C", "ARRAY_WIRE_CONTRACT")
                raw = bytes.fromhex(value["data_hex"])
                require(len(raw) == count * 8 == value["bytes"]
                    and hashlib.sha256(raw).hexdigest() == value["sha256"], "ARRAY_ALL_BYTES")
                require(all(math.isfinite(x[0]) for x in struct.iter_unpack(
                    value["dtype"][0] + "d", raw)), "FINITE_ARRAY_WORDS")
                wire_counts["arrays"] += 1
                wire_counts["array_bytes"] += len(raw)
            for child in value.values():
                words(child, depth + 1)
        elif type(value) is list:
            for child in value:
                words(child, depth + 1)

    for row in rows:
        raw = bounded_read(exact_path(root, row["path"]), 524288)
        obj = json.loads(raw, parse_constant=lambda x: (_ for _ in ()).throw(
            ValueError("NONFINITE_JSON")))
        words(obj)
        objects[row["path"]] = obj

    def get(name):
        require(name in objects, "MISSING_ORIGINAL_" + name)
        return objects[name]

    def linked(item):
        require(type(item) is dict and set(item) == {"path", "bytes", "sha256"},
                "EXACT_PIN_FIELDS")
        name = item["path"]
        require(name in by_name and item == by_name[name], "ORIGINAL_PIN")
        return get(name)

    def all_passed(value):
        require(type(value) is list and value
            and all(type(x) is dict and x.get("passed") is True for x in value), "ALL_FIXED_CHECKS")

    contract = json_file(BASE / "SCIENCE_WRITER_CONTRACT_V1.json")
    gate("WRITER_CONTRACT_PIN", pin(bounded_read(BASE / "SCIENCE_WRITER_CONTRACT_V1.json"))
         == run["writer_contract"])
    gate("FIXED_CASE_ORDER", tuple(contract["case_ids"]) == CASE_IDS)
    generation = run["science_generation"]
    terminal = get("COMPLETE.json")
    gate("COMPLETE_SCOPE", terminal["schema"] == "hepta.direct-ndu-direct13-complete.v1"
        and terminal["phase_complete"] is True and terminal["source_generation"] == generation
        and terminal["success_requires_actual_exit_zero"] is True
        and terminal["prefix_alone_is_not_final"] is True)
    q, original_index = linked(terminal["qualification"]), linked(terminal["originals"])
    gate("COMPLETE_LINK_NAMES", terminal["qualification"]["path"] == "QUALIFICATION.json"
         and terminal["originals"]["path"] == "ORIGINALS.json")
    saved = original_index["files"]
    gate("ORIGINALS_CLOSURE", len(saved) == len(rows) - 2
        and len({x["path"] for x in saved}) == len(saved)
        and {x["path"] for x in saved} == set(by_name) - {"ORIGINALS.json", "COMPLETE.json"})
    for item in saved:
        linked(item)
    attempts = original_index["write_attempts"]
    gate("WRITE_ATTEMPT_CLOSURE", len(attempts) == len(saved)
        and [{k: a[k] for k in ("path", "bytes", "sha256")} for a in attempts] == saved
        and all(a["complete"] is True and a["closed"] is True
                and a["phase"] == "CLOSED_COMPLETE" and a["prefix_bytes"] == a["bytes"]
                for a in attempts)
        and original_index["reserved_bytes"] == sum(x["bytes"] for x in saved))
    gate("QUALIFICATION_SCOPE", q["schema"] == "hepta.direct-ndu-direct13-result.v1"
        and q["status"] == "PASS_BINARY64_DIAGNOSTIC"
        and q["source_generation"] == original_index["source_generation"] == generation
        and q["actual_pass_requires_exit_zero_complete_and_no_FAILED"] is True)
    gate("NULL_AND_AUTHORITY_SCOPE", all(q[k] is None for k in
         ("strict_global_gap", "natural_law_calibration", "net_utility_improvement"))
        and q["external_native_solver_calls"] == q["neural_model_forward_calls"]
            == q["full_stem_updates"] == 0 and q["execution_permission"] == "DENY_ALL")
    gate("SCIENTIFIC_REPORTED_TIME", type(q["actual_elapsed_ns"]) is int
         and 0 <= q["actual_elapsed_ns"] < 90000000000)
    before, after = linked(q["source_before"]), linked(q["source_after"])
    gate("SCIENTIFIC_SOURCE_UNCHANGED", before == after and before["generation"] == generation)
    source_pins = [{"path": r["path"], "bytes": r["bytes"], "sha256": r["sha256"]}
                   for r in before["files"]]
    gate("THIRTEEN_ACTIVE_SOURCE_PINS", source_pins == contract["active_sources"])
    for item in before["files"]:
        raw = item["text"].encode("utf-8")
        gate("SOURCE_TEXT_" + item["path"], pin(raw) == {
            "bytes": item["bytes"], "sha256": item["sha256"]}
            and raw == bounded_read(exact_path(BASE / "science", item["path"]), 65536))
    environment = linked(q["environment"])
    gate("REAL_SCIENCE_ENVIRONMENT", environment["python"] == run["environment"]["python_version"]
        and environment["numpy"] == run["environment"]["numpy_version"]
        and all(v == "1" for v in environment["thread_environment"].values())
        and len(environment["thread_environment"]) == 6
        and environment["resource_limits"]["address_space_bytes"] == [1073741824, 1073741824]
        and environment["resource_limits"]["cpu_seconds"] == [120, 120]
        and environment["neural_model_inputs"] is False)
    fixtures = linked(q["fixture_specifications"])
    specs = fixtures["cases"]
    gate("INPUTS_BEFORE_CORE_IMPORT", fixtures["prepared_before_core_import"] is True
         and [x["case_id"] for x in specs] == list(CASE_IDS))
    gate("FIXED_BUDGETS", sum(x["cap"] for x in specs) == 79
        and sum(x["expected_entries"] for x in specs) == 24
        and sum(x["expected_completed"] for x in specs) == 21
        and len({x["group"] for x in specs}) == 13)
    seal = linked(q["candidate_originals_seal"])
    gate("CANDIDATE_SEAL_SCOPE", q["candidate_originals_seal"]["path"] == "CANDIDATE_ORIGINALS_SEAL.json"
        and seal["passed"] is True and seal["reference_loaded"] is False
        and seal["fixed_reference_targets"] == 13 and seal["all_originals_complete_words"] is True
        and seal["exact_global_gap"] is None and seal["natural_model_claim"] is False
        and seal["execution_permission"] == "DENY_ALL")
    all_passed(seal["checks"])
    candidate_rows = seal["cases"]
    gate("SEALED_CASE_ORDER", [x["case_id"] for x in candidate_rows] == list(CASE_IDS))
    expected = set(TOP)
    candidate_names = {"SOURCE_BEFORE.json", "ENVIRONMENT.json", "FIXTURE_SPECIFICATIONS.json"}
    costs = dict.fromkeys(WORK_KEYS, 0)
    accepted_updates = 0
    for spec, row in zip(specs, candidate_rows):
        cid = spec["case_id"]
        case_names = {cid + suffix for suffix in
            ("_INPUT.json", "_PREPARED.json", "_CALL_INTENT.json", "_OUTCOME.json")}
        original, prepared, outcome = linked(row["input"]), linked(row["prepared"]), linked(row["outcome"])
        gate("CASE_BINDING_" + cid, row["passed"] is True
            and row["input"]["path"] == cid + "_INPUT.json"
            and row["prepared"]["path"] == cid + "_PREPARED.json"
            and row["outcome"]["path"] == cid + "_OUTCOME.json"
            and original["case_id"] == outcome["case_id"] == cid
            and original["specification"] == spec and outcome["passed"] is True
            and outcome["events"] == row["events"]
            and outcome["input"] == row["input"] and outcome["prepared"] == row["prepared"])
        intent = linked(outcome["public_call_intent"])
        gate("CALL_INTENT_" + cid, outcome["public_call_intent"]["path"] == cid + "_CALL_INTENT.json"
            and intent["api"] == spec["api"] and intent["cap"] == spec["cap"]
            and intent["mode"] == spec["mode"])
        all_passed(outcome["checks"])
        work = outcome["work"]
        gate("CASE_COUNTS_" + cid, work["attempts"] == spec["expected_entries"]
            and work["completed"] == spec["expected_completed"]
            and outcome["returned"] is (spec["expected_error"] is None))
        if spec["expected_error"] is not None:
            gate("EXPECTED_EXCEPTION_" + cid, outcome["error"]["type"] == spec["expected_error"])
        costs["public_calls"] += 1
        costs["prepare_calls"] += 1
        for target, source in (("evaluation_entries", "attempts"),
                               ("evaluation_completed", "completed"),
                               ("inverse_steps", "inverse_steps"), ("logit_macs", "logit_macs")):
            require(type(work[source]) is int and work[source] >= 0, "INTEGER_ACTUAL_WORK")
            costs[target] += work[source]
        events = row["events"]
        gate("EVENT_COUNT_" + cid, len(events) <= 128)
        for index, event in enumerate(events):
            value = linked(event["pin"])
            name = cid + "_E" + str(index).zfill(3) + "_" + event["event"] + ".json"
            gate("EVENT_BINDING_" + cid + "_" + str(index), event["pin"]["path"] == name
                 and value["case_id"] == cid and value["event"] == event["event"])
            case_names.add(name)
        if spec["fault"] is not None:
            name = cid + "_FAULT_INTENT.json"
            fault = get(name)
            gate("FAULT_INTENT_" + cid, outcome["injected_faults"] == 1
                 and fault["case_id"] == cid and fault["fault"] == spec["fault"])
            case_names.add(name)
        else:
            gate("NO_UNPLANNED_INJECTION_" + cid, outcome["injected_faults"] == 0)
        result = outcome["result"]
        if type(result) is dict and "accepted_updates" in result:
            accepted_updates += result["accepted_updates"]
        expected.update(case_names)
        candidate_names.update(case_names)
    gate("GLOBAL_CANDIDATE_COUNTS", costs == seal["ledger"] == q["candidate_ledger"]
        and costs["public_calls"] == costs["prepare_calls"] == 14
        and costs["evaluation_entries"] == 24 and costs["evaluation_completed"] == 21)
    gate("ACTUAL_ACCEPTED_UPDATES", accepted_updates == q["returned_accepted_updates"])
    sealed = seal["candidate_originals"]
    gate("PRE_REFERENCE_SEAL", len(sealed) == len(candidate_names)
        and len({x["path"] for x in sealed}) == len(sealed)
        and {x["path"] for x in sealed} == candidate_names)
    for item in sealed:
        linked(item)
    ref = linked(q["reference_summary"])
    gate("REFERENCE_SUMMARY", q["reference_summary"]["path"] == "REFERENCE_SUMMARY.json"
         and ref["passed"] is True and ref["ledger"] == q["reference_ledger"]
         == {"calls": 13, "function_returns": 12, "retained_records": 13, "expected_stops": 1})
    all_passed(ref["checks"])
    targets = fixtures["reference_targets"]
    gate("REFERENCE_ORDER", [x["reference_id"] for x in ref["records"]] == list(REFERENCE_IDS)
         and [x[0] for x in targets] == list(REFERENCE_IDS))
    totals = dict.fromkeys(REF_WORK, 0)
    for target, row in zip(targets, ref["records"]):
        rid, cid, event, index, mode, anchor = target
        out = linked(row["pin"])
        intent = linked(out["original_intent"])
        gate("REFERENCE_LINK_" + rid, row["passed"] is True and out["passed"] is True
            and row["pin"]["path"] == rid + "_REFERENCE_OUTCOME.json"
            and out["original_intent"]["path"] == rid + "_REFERENCE_INTENT.json"
            and out["reference_id"] == intent["reference_id"] == rid
            and out["case_id"] == intent["case_id"] == cid and intent["mode"] == mode
            and intent["candidate_true_executed"] is (event != "evaluation_intent"))
        all_passed(out["checks"])
        gate("REFERENCE_STOP_OR_RETURN_" + rid,
            (out["result"] is None and out["error"]["type"] == "RefCheckpointStop")
            if rid == "Q13" else (out["result"] is not None and out["error"] is None))
        for key in REF_WORK:
            n = out["partial_work"][key]
            require(type(n) is int and n >= 0, "REFERENCE_INTEGER_WORK")
            totals[key] += n
        expected.update({rid + "_REFERENCE_INTENT.json", rid + "_REFERENCE_OUTCOME.json"})
    gate("REFERENCE_WORK_TOTALS", totals == q["reference_work_totals"])
    gate("EXACT_WRITER_SET", expected == set(by_name) and len(expected) <= 352)
    return {"schema": "hepta.direct13.original-readback.v1", "passed": True,
        "files": rows, "bytes": total, "scientific_files": len(rows),
        "case_ids": list(CASE_IDS), "candidate_ledger": costs, "reference_ledger": ref["ledger"],
        "reference_work_totals": totals, "returned_accepted_updates": accepted_updates,
        "source_generation": generation, "wire_originals_checked": wire_counts,
        "checks": checks, "new_candidate_calls": 0, "new_reference_calls": 0,
        "numpy_imports_by_checker": 0, "scientific_scope": q["claim_scope"],
        "strict_global_gap": None, "natural_law_calibration": None,
        "net_utility_improvement": None, "execution_permission": "DENY_ALL"}
