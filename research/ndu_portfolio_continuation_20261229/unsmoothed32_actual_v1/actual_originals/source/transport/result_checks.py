"""Read original bytes, closure and saved counters; import no scientific module."""
import json
from pathlib import Path
from actions_io import bounded_read, exact_path, inventory, pin, raw_json
from route_support import BASE, SCIENCE_BYTES, json_file, require

LIBRARY_KEYS = ("fixed.integer_square_root_calls", "elementary.h_evaluations",
    "elementary.cosh_series_terms", "elementary.log_series_terms",
    "elementary.inverse_calls", "elementary.inverse_point_calls", "elementary.inverse_iterations")
POINT_WORK = {"root_attempts": 1, "roots": 1, "h_evaluations": 280,
    "leaf_nodes": 3, "leaf_terms": 6, "leaf_log_attempts": 6, "leaf_logs": 6,
    "mixture_products": 12, "mean_terms": 2, "variance_pairs": 4,
    "directional_mean_terms": 4, "directional_variance_pairs": 8}


def unpack(record):
    visits = [0]
    def walk(item, depth):
        visits[0] += 1
        require(depth <= 64 and visits[0] <= 200000 and type(item) is dict
                and set(item) == {"t", "v"}, "BOUNDED_TYPED_RECORD")
        tag, value = item["t"], item["v"]
        if tag == "none" and value is None:
            return None
        if tag == "bool" and type(value) is bool:
            return value
        if tag == "str" and type(value) is str and len(value) <= 131072:
            return value
        if tag == "int" and type(value) is str and 0 < len(value) <= 1235:
            number = int(value)
            require(str(number) == value and number.bit_length() <= 4096, "TYPED_INTEGER")
            return number
        if tag in ("tuple", "list") and type(value) is list:
            result = [walk(child, depth + 1) for child in value]
            return tuple(result) if tag == "tuple" else result
        if tag == "dict" and type(value) is list:
            require(all(type(pair) is list and len(pair) == 2
                and type(pair[0]) is str for pair in value), "TYPED_DICT_PAIRS")
            keys = [pair[0] for pair in value]
            require(keys == sorted(set(keys)), "TYPED_DICT_UNIQUE_ORDER")
            return {key: walk(child, depth + 1) for key, child in value}
        raise ValueError("UNEXPECTED_WORK_WIRE_TAG")
    return walk(record, 0)


def case_scalar(record, name):
    require(type(record) is dict and set(record) == {"t", "v"}
        and record["t"] in ("BridgeCase", "PointCase", "BatchCase")
        and type(record["v"]) is list, "TYPED_CASE")
    fields = record["v"]
    require(all(type(pair) is list and len(pair) == 2 and type(pair[0]) is str
        for pair in fields) and len({p[0] for p in fields}) == len(fields), "CASE_FIELDS")
    selected = [child for key, child in fields if key == name]
    require(len(selected) == 1, "CASE_SCALAR_FIELD")
    return unpack(selected[0])


def validate(root, run):
    root = Path(root)
    rows, total = inventory(root)
    require(0 < len(rows) <= 256 and total <= SCIENCE_BYTES, "SCIENCE_INCLUSIVE_CAPACITY")
    by_name = {row["path"]: row for row in rows}
    require(len(by_name) == len(rows), "UNIQUE_ORIGINALS")
    contract_path = BASE / "SCIENCE_WRITER_CONTRACT_V1.json"
    require(pin(bounded_read(contract_path)) == run["writer_contract"], "WRITER_CONTRACT_PIN")
    contract = json_file(contract_path)
    names = contract["normal_paths"]
    require(len(names) == len(set(names)) == 207 and set(names) == set(by_name),
            "EXACT_207_NORMAL_FILES")
    require(len(contract["allowed_paths"]) == 250
        and set(names) <= set(contract["allowed_paths"]), "FROZEN_ALLOWED_NAMES")
    checks = []
    def gate(name, value):
        require(value, name)
        checks.append(name)
    def get(name):
        require(name in by_name, "MISSING_ORIGINAL")
        raw = bounded_read(exact_path(root, name), 8388608)
        require(pin(raw) == {k: by_name[name][k] for k in ("bytes", "sha256")}, "CURRENT_ORIGINAL_PIN")
        value = json.loads(raw, parse_constant=lambda x: (_ for _ in ()).throw(ValueError("NONFINITE_JSON")))
        require(raw_json(value) == raw, "CANONICAL_ORIGINAL_JSON")
        return value
    def linked(row, name=None):
        require(type(row) is dict and set(row) == {"path", "bytes", "sha256"}, "PIN_FIELDS")
        require(row["path"] in by_name and row == by_name[row["path"]]
            and (name is None or row["path"] == name), "EXACT_ORIGINAL_LINK")
        return get(row["path"])
    def clean(failure, primary):
        return (type(failure) is dict and (failure["primary"] is not None) is primary
            and failure["secondary"] == [] and failure["secondary_seen"] is False
            and failure["secondary_record_failed"] is False)
    row_ids, point_ids, batch_ids = (contract[key] for key in ("row_ids", "point_ids", "batch_ids"))
    ids, positives, references = row_ids + point_ids + batch_ids, row_ids[:8] + point_ids[:2] + batch_ids[:1], row_ids[:8] + point_ids[:2]
    gate("FROZEN_AXIS_COUNTS", len(row_ids) == 24 and len(point_ids) == len(batch_ids) == 4
        and len(set(ids)) == 32 and len(positives) == 11 and len(references) == 10)
    q = get("QUALIFICATION.json")
    gate("QUALIFICATION_SCOPE", q["schema"] == "head-bridge32.qualification.v2"
        and q["passed"] is True and q["ids"] == ids and q["candidate_count"] == 32
        and q["candidate_returns"] == 11 and q["expected_refusals"] == 21
        and (q["row_calls"], q["point_calls"], q["batch_calls"]) == (24, 4, 4)
        and q["original28_unchanged"] is True and q["new_batch_coverage"] is True
        and q["execution_permission"] == "DENY_ALL" and q["authoritative_outer_exit_zero_required"] is True)
    gate("NO_NATURAL_OR_HOST_CLAIM", all(q[key] is None for key in
        ("host_cost", "producer_error_bound", "ideal_head_error_bound", "natural_calibration_error"))
        and all(q[key] == 0 for key in ("actual_model_invocations", "training_calls",
            "directional_moments_calls", "old_quantizer_calls", "finite_differences")))
    state = q["state"]
    gate("ACTUAL_STATE_COUNTS", state["candidate_completed_ids"] == ids
        and state["candidate_attempts"] == 32 and state["candidate_returns"] == 11
        and state["expected_refusals"] == 21 and state["fixture_factory_attempts"] == 3
        and state["fixture_factory_returns"] == 3 and state["row_entries"] == 24
        and state["point_entries"] == state["batch_entries"] == 4
        and state["reference_attempts"] == state["reference_returns"] == 10
        and state["row_reference_returns"] == 8 and state["point_reference_returns"] == 2
        and state["reference_load_started"] is True and state["reference_import_completed"] is True
        and all(state[key] is None for key in ("current_candidate", "current_unretained_work",
                                             "current_reference", "current_reference_work")))
    before, after = get("SOURCE_BEFORE.json"), get("SOURCE_AFTER.json")
    freeze = json_file(BASE / "science/SOURCE_FREEZE_V2.json")
    expected_source = [{"path": row["path"], "bytes": row["bytes"], "sha256": row["sha256"]}
                       for row in freeze["files"]]
    gate("87_ORIGINAL_SOURCE_PINS", before == after and q["source_before_after_exact"] is True
        and before["files"] == expected_source and len(expected_source) == 87
        and before["freeze_sha256"] == run["science_freeze"]["sha256"]
        and before["source_root"] == str(BASE / "science"))
    for name in ("RESOURCE_BEFORE.json", "RESOURCE_AFTER.json"):
        value = get(name)
        gate(name + ":LIMITS", value["affinity"] == [0]
            and value["limits"]["address_space"] == [536870912, 536870912]
            and value["limits"]["file_size"] == [8388608, 8388608]
            and value["python"] == run["environment"]["python_version_tuple"]
            and value["actual_host_fee"] is None)
    clock = q["clock_before_final_output"]
    gate("ORIGINAL_PERSISTENT_CLOCK", clock["expired"] is False and clock["cleanup_expired"] is False
        and clock["closed"] is True and clock["deadline_ns"] - clock["started_ns"] == 240000000000
        and clock["started_ns"] <= clock["observed_ns"] < clock["cleanup_deadline_ns"]
        <= clock["started_ns"] + 270000000000)
    journal = get("SECONDARY_ERRORS.json")
    gate("CLEAN_SCIENCE_JOURNAL", clean(journal["failure"], False) and journal["state"] == state)
    plan = get("FIXTURE_PLAN.json")
    gate("ORIGINAL_FIXED_PLAN", plan == dict(ids=ids, parent28_unchanged=True, new_batch_ids=batch_ids,
        fixture_factories=3, candidates=32, expected_returns=11, expected_refusals=21))
    seal = linked(q["candidate_seal"], "CANDIDATE_SEAL.json")
    gate("COMPLETE_135_CANDIDATE_SEAL", seal["schema"] == "head-bridge32.candidate-seal.v2"
        and seal["phase"] == "ALL32_CANDIDATES_COMPLETE" and seal["candidate_count"] == 32
        and seal["reference_imported"] is False and seal["immutable_after_seal"] is True
        and [row["path"] for row in seal["files"]] == contract["preseal_paths"]
        and len(seal["files"]) == 135)
    for row in seal["files"]:
        linked(row)
    details = seal["details"]
    gate("SEAL_CALL_DETAILS", all(details[k] == v for k, v in
        dict(attempts=32, returns=11, expected_refusals=21, row_calls=24, point_calls=4, batch_calls=4).items()))
    library_before, library_after = get("LIBRARY_BEFORE.json"), get("LIBRARY_AFTER.json")
    gate("LIBRARY_COUNTER_ORIGINS", set(library_before) == set(library_after) == set(LIBRARY_KEYS)
        and details["library_initial"] == state["library_initial"] == library_before
        and details["library_final"] == state["library_final_candidate"] == library_after
        and all(type(v) is int and v >= 0 for v in list(library_before.values()) + list(library_after.values())))
    observed = {key: library_after[key] - library_before[key] for key in LIBRARY_KEYS}
    gate("LIBRARY_TOTAL_DELTA", all(v >= 0 for v in observed.values()) and q["library_observed"] == observed
        and observed["elementary.inverse_calls"] == 1)
    summed = dict.fromkeys(LIBRARY_KEYS, 0)
    aggregate = dict(bridge_reserved=0, bridge_attempted=0, bridge_completed_rows=0,
                     unmetered_bridge_ids=[], solver_reserved=0, solver_attempted=0, solver_by_kind={})
    last_candidate_ns = 0
    outcomes = []
    for ordinal, name in enumerate(ids):
        prefix = "cases/" + name + "/"
        inp, entered, ret, work, check = [get(prefix + leaf + ".json")
            for leaf in ("INPUT", "ENTERED", "RETURNED", "WORK", "CHECK")]
        operation = "row" if ordinal < 24 else "point" if ordinal < 28 else "batch"
        positive = name in positives
        gate(name + ":INPUT_AND_ORDER", case_scalar(inp["case"], "name") == name
            and inp["operation"] == work["operation"] == operation
            and inp["deadline_ns"] == clock["deadline_ns"]
            and inp["source_freeze_sha256"] == run["science_freeze"]["sha256"]
            and entered["ordinal"] == ordinal and entered["name"] == name
            and entered["reference_imported"] is False and entered["monotonic_ns"] >= last_candidate_ns)
        linked(entered["input"], prefix + "INPUT.json")
        linked(ret["input"], prefix + "INPUT.json")
        linked(ret["entered"], prefix + "ENTERED.json")
        linked(work["retained_return"], prefix + "RETURNED.json")
        for field, leaf in (("original_input", "INPUT"), ("original_return", "RETURNED"), ("original_work", "WORK")):
            linked(check[field], prefix + leaf + ".json")
        expected_error = case_scalar(inp["case"], "expected_exception")
        gate(name + ":ORIGINAL_OUTCOME", ret["name"] == work["name"] == check["name"] == name
            and ret["returned"] is positive and check["passed"] is True and clean(ret["failure"], not positive)
            and ((expected_error is None and ret["original_exception"] is None) if positive else
                 (type(expected_error) is str and ret["original_exception"]["type"] == expected_error
                  and ret["original_return"] is None)))
        gate(name + ":LIBRARY_CROSSLINKS", ret["library_before"] == work["library_before"] == entered["library_before"]
            and ret["library_after"] == work["library_after"]
            and set(work["library_before"]) == set(work["library_after"]) == set(LIBRARY_KEYS))
        delta = {key: work["library_after"][key] - work["library_before"][key] for key in LIBRARY_KEYS}
        gate(name + ":SAVED_LIBRARY_DELTA", check["library_delta"] == delta
            and all(type(v) is int and v >= 0 for v in delta.values()))
        for key in summed:
            summed[key] += delta[key]
        saved = unpack(work["original_work"])
        if operation == "point":
            for key in ("reserved_units", "attempted_units"):
                require(type(saved[key]) is int and saved[key] >= 0, "POINT_WORK_INTEGER")
                aggregate["solver_" + key.split("_")[0]] += saved[key]
            require(saved["reservation_limit"] == 80000000
                and saved["deadline_ns"] == clock["deadline_ns"], "POINT_ORIGINAL_LIMIT")
            for key, value in saved["by_kind"].items():
                require(type(value) is int and value >= 0, "POINT_KIND_INTEGER")
                aggregate["solver_by_kind"][key] = aggregate["solver_by_kind"].get(key, 0) + value
        elif name == "R13_nonempty_work":
            gate(name + ":UNAVAILABLE_METER", saved == {"prior": 1}
                and check["check"] == {"meter_entered": False, "work_unavailable": True})
            aggregate["unmetered_bridge_ids"].append(name)
        else:
            gate(name + ":BRIDGE_ORIGINAL_WORK", saved["schema"] == "unsmoothed-head-bridge-work.v1"
                and saved["entered"] == 1 and saved["retention_failed"] is False
                and saved["return_ready"] is positive and len(saved["completed_rows"]) == saved["rows_completed"]
                and saved["measured_host_cost"] is None and saved["producer_error_bound"] is None
                and saved["ideal_head_error_bound"] is None and saved["execution_permission"] == "DENY_ALL")
            for key in ("reserved_units", "attempted_units", "rows_completed"):
                require(type(saved[key]) is int and saved[key] >= 0, "BRIDGE_WORK_INTEGER")
            aggregate["bridge_reserved"] += saved["reserved_units"]
            aggregate["bridge_attempted"] += saved["attempted_units"]
            aggregate["bridge_completed_rows"] += saved["rows_completed"]
            gate(name + ":SAVED_WORK_CHECK", check["check"] == dict(meter_entered=True,
                known_reserved_units=saved["reserved_units"], known_attempted_units=saved["attempted_units"],
                rows_completed=saved["rows_completed"]))
            if name in batch_ids:
                expected = [(64, 64, 281218, 281218), (2, 1, 4398, 4398),
                            (2, 1, 4398, 4399), (2, 2, 8790, 8790)][batch_ids.index(name)]
                gate(name + ":FIXED_BATCH_BOUNDARY", tuple(saved[k] for k in
                    ("rows_attempted", "rows_completed", "reserved_units", "attempted_units")) == expected)
        gate(name + ":RETENTION_TIME", ret["observed_ns"] >= entered["monotonic_ns"])
        last_candidate_ns = ret["observed_ns"]
        outcomes.append(dict(name=name, returned=positive, operation=operation))
    gate("CUMULATIVE_ORIGINAL_WORK", aggregate == q["candidate_units"]
        and aggregate["bridge_completed_rows"] == 76
        and aggregate["unmetered_bridge_ids"] == ["R13_nonempty_work"]
        and aggregate["bridge_reserved"] <= 428836 and aggregate["bridge_attempted"] <= 428837
        and aggregate["solver_reserved"] <= 320000000 and summed == observed)
    reference = get("REFERENCE_TOTALS.json")
    gate("REFERENCE_SUMMARY_CROSSLINK", reference == q["reference"]
        and reference["candidate_work"] == aggregate and reference["reference_calls"] == 10
        and reference["row_calls"] == 8 and reference["point_calls"] == 2
        and reference["batch_rows_checked"] == 68 and reference["point_work"] == POINT_WORK
        and reference["decimal_tolerance"] == "1e-40" and reference["outward_roundoff_proof"] is False
        and reference["source_word_reference_authentication"] is False
        and reference["natural_calibration_error"] is None and reference["finite_difference_calls"] == 0)
    row_sums, point_sums = {}, {}
    last_reference_ns = last_candidate_ns
    point_checks = 0
    for ordinal, name in enumerate(references):
        prefix = "reference/" + name + "/"
        entered, ret, check = [get(prefix + leaf + ".json") for leaf in ("ENTERED", "RETURNED", "CHECK")]
        gate(name + ":REFERENCE_ORDER", entered["ordinal"] == ordinal
            and entered["observed_ns"] >= last_reference_ns
            and ret["observed_ns"] >= entered["observed_ns"] and ret["returned"] is True
            and ret["original_error"] is None and clean(ret["failure"], False))
        links = entered["input_links"]
        gate(name + ":REFERENCE_LINKS", links == ret["input_links"] == check["input_links"])
        linked(links["candidate_seal"], "CANDIDATE_SEAL.json")
        for key, leaf in (("input", "INPUT"), ("result", "RETURNED"), ("work", "WORK")):
            linked(links[key], "cases/" + name + "/" + leaf + ".json")
        linked(check["reference"], prefix + "RETURNED.json")
        gate(name + ":REFERENCE_PASSED", check["passed"] is True)
        saved = unpack(ret["original_work"])
        if name in row_ids:
            gate(name + ":EXACT_ROW_REFERENCE_COMPLETED", saved["entered"] == 1 and saved["completed"] is True
                and check["source_authentication"] is False and check["logarithm_calls"] == 0)
            for key in ("decodes", "normalization_terms", "divisions", "sorted_rows", "increments"):
                row_sums[key] = row_sums.get(key, 0) + saved[key]
        else:
            for key, value in saved.items():
                require(type(value) is int and value >= 0, "POINT_REFERENCE_INTEGER")
                point_sums[key] = point_sums.get(key, 0) + value
            gate(name + ":POINT_REFERENCE_DIAGNOSTIC", check["tolerance"] == "1e-40"
                and check["outward_roundoff_proof"] is False and check["finite_difference_calls"] == 0
                and all(item["passed"] is True for item in check["checks"]))
            point_checks += len(check["checks"])
        last_reference_ns = ret["observed_ns"]
    gate("EXACT_REFERENCE_LEDGER", row_sums == reference["row_work"] and point_sums == POINT_WORK
        and all(row_sums[k] == 1540 for k in ("decodes", "normalization_terms", "divisions"))
        and row_sums["sorted_rows"] == 8 and 0 <= row_sums["increments"] <= 1532
        and point_checks == 12 and state["row_reference_checkpoints"] == 4636
        and state["point_reference_checkpoints"] == 304)
    relations = get("ROW_RELATIONS.json")
    gate("BATCH_REFERENCE_REUSE_SCOPE", relations["passed"] is True
        and relations["seal"] == q["candidate_seal"] and relations["completed_batch_rows_checked"] == 68
        and relations["independent_reference_reused_only_when_source_words_equal"] is True
        and relations["partial_R15_counts_checked"] is True and relations["extra_reference_calls"] == 0
        and [row["name"] for row in relations["fixed_row_checks"]] == row_ids[:8]
        and all(row["passed"] is True for row in relations["fixed_row_checks"]))
    for name in ("IMPORTS_CANDIDATE.json", "IMPORTS_SEALED.json"):
        modules = get(name)
        gate(name + ":NO_REFERENCE", not any(key in modules for key in
            ("head_bridge_exact_reference_v1", "head_bridge_decimal_reference_v1"))
            and not any(key.endswith("." + tail) for key in modules
                        for tail in ("q_checks", "q_rows", "q_solver", "q_numeric")))
    for name in ("IMPORTS_REFERENCE.json", "IMPORTS_FINAL.json"):
        modules = get(name)
        gate(name + ":REFERENCE_PRESENT", all(key in modules for key in
            ("head_bridge_exact_reference_v1", "head_bridge_decimal_reference_v1")))
    manifest = get("ARTIFACT_MANIFEST.json")
    expected_rows = [row for row in rows if row["path"] != "ARTIFACT_MANIFEST.json"]
    gate("INCLUSIVE_207_MANIFEST", manifest["schema"] == "head-bridge32.qualification-artifacts.v2"
        and manifest["files_excluding_self"] == expected_rows and len(expected_rows) == 206
        and manifest["files_including_self"] == 207 and manifest["bytes_including_self"] == total
        and manifest["passed_before_final_exit"] is True
        and manifest["final_exit_zero_and_outer_readback_required"] is True)
    gate("READBACK_DID_NOT_CHANGE_ORIGINALS", inventory(root) == (rows, total))
    return dict(schema="hepta.unsmoothed32.original-readback.v1", passed=True,
        candidate_evaluations_by_reader=0, reference_evaluations_by_reader=0,
        original_count=len(rows), original_bytes=total, originals=rows, checks=checks,
        cases=outcomes, candidate_work=aggregate, library_observed=observed,
        reference=reference, scientific_scope="FIXED_GIVEN_BINARY64_WORDS_AND_TWO_SYNTHETIC_POINTS",
        aggregate_owned_cgroup_memory_verified=False, aggregate_owned_cgroup_memory_bytes=None,
        producer_authentication=False, natural_calibration_error=None, host_cost=None,
        authoritative_outer_zero_exit_and_echild_still_required=True)
