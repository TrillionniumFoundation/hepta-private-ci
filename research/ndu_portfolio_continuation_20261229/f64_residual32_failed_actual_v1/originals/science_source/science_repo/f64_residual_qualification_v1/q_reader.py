"""Postseal metadata, canonical wire and independent rational/manual checks only."""
from .q_anchors import anchors
from .q_contract import ATTEMPT_LIMIT, CASE_IDS, CASE_NAMES, ERROR_CODES, KINDS
from .q_decode import output, source_matches
from .q_fixed_inputs import expected_input
from .q_io import identity, json_read, read_bytes
from .q_math import Audit
from .q_relations import relations


def check_work(work, cid, entered, a, positive):
    a.check(set(work) == {"attempts", "completed", "operation_limit", "deadline_ns",
                         "elapsed_ns", "expired", "by_kind"}, "WORK_SCHEMA")
    for key in ("attempts", "completed", "operation_limit", "deadline_ns", "elapsed_ns"):
        a.check(type(work[key]) is int and 0 <= work[key] < 1 << 63, "WORK_INTEGER")
    kinds = work["by_kind"]
    a.check(type(kinds) is list and len(kinds) <= len(KINDS), "WORK_KIND_CONTAINER")
    seen, total = [], 0
    for row in kinds:
        a.check(type(row) is list and len(row) == 2 and row[0] in KINDS
                and type(row[1]) is int and 1 <= row[1] <= 4097, "WORK_KIND")
        seen.append(row[0]); total += row[1]
    a.check(seen == sorted(set(seen)) and total == work["attempts"], "WORK_KIND_TOTAL")
    a.check(work["operation_limit"] == entered["keywords"]["operation_limit"]
            and work["deadline_ns"] == entered["keywords"]["deadline_ns"], "WORK_CALL_BINDING")
    a.check(type(work["expired"]) is bool and work["expired"] == (cid == "R22"), "WORK_EXPIRY")
    if positive:
        a.check(1 <= work["attempts"] == work["completed"] <= 1274, "SUCCESS_WORK_PAPER_BOUND")
        a.check(dict(kinds).get("finish") == 1 and dict(kinds).get("wire_input") == 1
                and dict(kinds).get("wire_rational") == 20
                and dict(kinds).get("wire_finish") == 1, "SUCCESS_WIRE_WORK")
    else:
        a.check(1 <= work["attempts"] <= 4097
                and work["completed"] == work["attempts"] - 1, "FIRST_REFUSAL_WORK")
        if cid == "R21":
            a.check(work["attempts"] == 2 and work["completed"] == 1, "R21_WORK")
        if cid == "R22":
            a.check(work["attempts"] == 1 and work["completed"] == 0, "R22_WORK")
    return work["attempts"]


def read_all(root, seal_pin, checkpoint, progress):
    audit = Audit(checkpoint, progress)
    progress.update({"schema": "hepta.f64-residual-qualification.independent-readback.v1",
                     "passed": False, "cases": [], "candidate_reinvocations": 0,
                     "sqrt_log_root_calls": 0, "input_blueprint_builds": 0,
                     "actual_candidate_attempts": 0})
    audit.check(identity(root / "CANDIDATE_SEAL.json") ==
                {k: seal_pin[k] for k in ("bytes", "sha256")}, "SEALED_MANIFEST_IDENTITY")
    seal = json_read(root / "CANDIDATE_SEAL.json")
    audit.check(seal["case_order"] == list(CASE_IDS) and seal["attempted_calls"] == 32
                and seal["returned_calls"] == 10 and seal["exception_calls"] == 22
                and seal["reader_loaded"] is False, "SEALED_CANDIDATE_COUNTS")
    expected = sorted("cases/" + cid + "/" + name for cid in CASE_IDS for name in
                     (("INPUT.json", "ENTER.json", "CASE.json", "SOURCE.mni", "RESULT.mne")
                      if cid.startswith("P") else ("INPUT.json", "ENTER.json", "CASE.json", "ERROR.json")))
    audit.check([r["path"] for r in seal["members"]] == expected, "SEALED_EXACT_138_ORIGINALS")
    for member in seal["members"]:
        audit.tick("file_identity")
        audit.check(identity(root / member["path"]) ==
                    {k: member[k] for k in ("bytes", "sha256")}, "SEALED_MEMBER_IDENTITY")
    for index, cid in enumerate(CASE_IDS):
        checkpoint()
        base = root / "cases" / cid
        audit.tick("metadata_reads")
        saved, entered, row = [json_read(base / name) for name in ("INPUT.json", "ENTER.json", "CASE.json")]
        positive = index < 10
        code = None if positive else ERROR_CODES[index - 10]
        problem, overrides = expected_input(cid, CASE_NAMES[index], audit)
        progress["input_blueprint_builds"] += 1
        audit.check(saved["problem"] == problem and saved["call_overrides"] == overrides
                    and saved["expected_error"] == code and saved["case_name"] == CASE_NAMES[index],
                    "INDEPENDENT_FIXED_INPUT")
        inp = identity(base / "INPUT.json")
        audit.check(row["case_id"] == entered["case_id"] == cid
                    and row["name"] == entered["name"] == CASE_NAMES[index]
                    and row["call_ordinal"] == entered["call_ordinal"] == index + 1
                    and row["input_before"] == row["input_after"] == entered["input"] == inp
                    and row["input_unchanged"] is True, "CASE_INPUT_ORDER_BINDING")
        keywords = entered["keywords"]
        audit.check(row["keywords"] == keywords and row["expected_error"] == code
                    and entered["expected_error"] == code, "CASE_EXPECTED_CONTRACT")
        audit.check(type(keywords["deadline_ns"]) is int and keywords["operation_limit"] ==
                    (1 if cid == "R21" else 4096), "CASE_RESOURCE_KEYWORDS")
        if cid == "R22":
            audit.check(keywords["deadline_ns"] == 0, "PREEXPIRED_DEADLINE")
        else:
            audit.check(0 < keywords["deadline_ns"] - entered["monotonic_ns"] <= 5000000000,
                        "FIVE_SECOND_CALL_WINDOW")
        audit.check(type(row["caller_elapsed_ns_excludes_retention"]) is int
                    and row["caller_elapsed_ns_excludes_retention"] >= 0
                    and entered["monotonic_ns"] <= seal["monotonic_ns"], "CALL_TIMING_ORDER")
        detail = {"case_id": cid, "source_input": inp, "status": row["status"]}
        if positive:
            audit.check(row["status"] == "RETURNED", "POSITIVE_STATUS")
            result = row["returned"]
            raw = read_bytes(base / "RESULT.mne")
            source, parsed, coordinates, word = output(raw, audit)
            audit.check(source == read_bytes(base / "SOURCE.mni"), "ORIGINAL_SOURCE_WIRE")
            source_matches(parsed, saved, audit)
            audit.check(identity(base / "RESULT.mne") ==
                        {k: result["result"][k] for k in ("bytes", "sha256")}
                        and identity(base / "SOURCE.mni") ==
                        {k: result["source_words"][k] for k in ("bytes", "sha256")}, "RETURN_PINS")
            audit.check(result["object_fields_equal_original_wire"] is True
                        and result["object_fields_sha256"] == result["result"]["sha256"],
                        "FULL_NOMINAL_FIELD_BINDING")
            audit.check(result["scope"] == "EXACT_REAL_PROBLEM_OF_SUPPLIED_F64_WORDS"
                        and result["execution_authority"] == "DENY_ALL"
                        and result["unknown"] == dict.fromkeys(
                            ("native_origin", "physical_cost", "model_error", "probability_projection_error")),
                        "UNKNOWN_SCOPE_PRESERVATION")
            work = result["work"]
            values = relations(parsed, coordinates, word, audit)
            detail.update(anchors(cid, coordinates, values, word, work, audit))
        else:
            error = json_read(base / "ERROR.json")
            audit.check(row["status"] == "EXPECTED_REFUSAL" and error["expected_refusal"] is True
                        and error["case_id"] == cid and error["code"] == code
                        and error["exact_type"] == ("ResidualDeadline" if cid == "R22" else "ResidualError"),
                        "EXACT_REFUSAL_TYPE_CODE")
            audit.check(error["trace"]["module"] == "f64_moment_residual_v1.arithmetic"
                        and error["trace"]["type"] == error["exact_type"]
                        and error["trace"]["traceback_truncated"] is False
                        and bool(error["trace"]["frames"]), "ORIGINAL_ERROR_TRACE")
            audit.check(identity(base / "ERROR.json") ==
                        {k: row["error"][k] for k in ("bytes", "sha256")}, "ERROR_ORIGINAL_PIN")
            audit.check(row["work"] == error["work"], "ERROR_WORK_BINDING")
            work = error["work"]
            detail["code"] = code
        progress["actual_candidate_attempts"] += check_work(work, cid, entered, audit, positive)
        detail["checks_through_this_case"] = audit.checked
        progress["cases"].append(detail)
    audit.check(progress["actual_candidate_attempts"] <= ATTEMPT_LIMIT
                and progress["input_blueprint_builds"] == 32 and len(progress["cases"]) == 32,
                "GLOBAL_FIXED_WORK")
    progress["passed"] = True
    progress["reader_work"] = audit.receipt()
    progress["scope"] = "canonical bytes, exact rational identities, fixed manual anchors; P10 coarse only"
    return progress
