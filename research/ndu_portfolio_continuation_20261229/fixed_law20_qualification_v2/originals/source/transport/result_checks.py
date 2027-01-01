"""Read original JSON fields and links; never import or evaluate scientific code."""
from pathlib import Path
from actions_io import bounded_read, exact_path, identity, inventory, pin, raw_json
from route_support import BASE, SCIENCE_BYTES, json_file, require


def typed_field(value, name):
    require(type(value) is dict and value.get("t") == "dict"
            and type(value.get("v")) is list, "ENCODED_MAPPING")
    pairs = value["v"]
    require(all(type(p) is list and len(p) == 2 and type(p[0]) is str for p in pairs),
            "ENCODED_PAIRS")
    keys = [p[0] for p in pairs]
    require(keys == sorted(set(keys)), "ENCODED_UNIQUE_ORDER")
    return dict(pairs)[name]


def typed_int(value):
    require(type(value) is dict and value.get("t") == "int"
            and type(value.get("v")) is str and len(value["v"]) <= 1235, "ENCODED_INT")
    result = int(value["v"])
    require(str(result) == value["v"] and result.bit_length() <= 4096, "ENCODED_INT_BOUND")
    return result


def validate(root, run):
    contract = json_file(BASE / "SCIENCE_WRITER_CONTRACT_V1.json")
    require(identity(BASE / "SCIENCE_WRITER_CONTRACT_V1.json") == run["writer_contract"],
            "WRITER_CONTRACT_IDENTITY")
    ids, caps = contract["case_ids"], contract["point_caps"]
    rows, total = inventory(root)
    names = [r["path"] for r in rows]
    require(len(rows) <= 192 and total <= SCIENCE_BYTES and names, "SCIENCE_CAPACITY")
    require(set(names) <= set(contract["allowed_names"]), "EXACT_WRITER_NAME_DOMAIN")
    require("FAILURE.json" not in names, "NO_SCIENCE_FAILURE")
    by_name = {r["path"]: r for r in rows}

    def read(name):
        raw = bounded_read(exact_path(root, name))
        value = json_file(exact_path(root, name))
        require(raw_json(value) == raw, "CANONICAL_ORIGINAL_JSON")
        return value

    def linked(row):
        require(type(row) is dict and set(row) == {"path", "bytes", "sha256"}
                and by_name.get(row["path"]) == row, "ORIGINAL_LINK")

    q = read("QUALIFICATION.json")
    require(q["schema"] == "fixed-law-probability-qualification.v1" and q["passed"] is True,
            "QUALIFICATION_GATE")
    require(q["candidates"] == {"attempts": 20, "returns": 10, "expected_refusals": 10,
            "optimize_entries": 17, "evaluate_at_entries": 3, "ids": ids}, "CANDIDATE_COUNTS")
    require(q["scope"] == "FIXED_SMALL_LABEL_SYNTHETIC_TASKS_ONLY"
        and q["declared_task_global_optimum_scope"] == "Complete declared paid catalogs only"
        and q["every_search_gap_closed"] is False
        and q["natural_calibration_error"] is None and q["actual_online_planning_fee"] is None
        and q["actual_model_invocations"] == q["training_calls"] == q["finite_differences"] == 0
        and q["execution_permission"] == "DENY_ALL", "LIMITED_SCIENTIFIC_SCOPE")
    state = q["state"]
    require(state["fixture_factory_attempts"] == state["fixture_factory_returns"] == 1
        and state["candidate_attempts"] == 20 and state["candidate_returns"] == 10
        and state["expected_refusals"] == 10 and state["candidate_completed_ids"] == ids,
        "ORIGINAL_STATE_COUNTS")
    require(state["reference_load_started"] is True
            and state["reference_import_completed"] is True, "REFERENCE_IMPORTED_AFTER_SEAL")
    before, after = read("SOURCE_BEFORE.json"), read("SOURCE_AFTER.json")
    expected_freeze = json_file(BASE / "science/SOURCE_FREEZE_V1.json")
    source_rows = [{k: r[k] for k in ("path", "bytes", "sha256")}
                   for r in expected_freeze["files"]]
    require(before == after and before["files"] == source_rows
        and before["freeze_sha256"] == run["science_freeze"]["sha256"]
        and before["source_root"] == run["source_root"]
        and q["source_before_after_exact"] is True, "ORIGINAL_SOURCE_CLOSURE")
    for name in ("RESOURCE_BEFORE.json", "RESOURCE_AFTER.json"):
        resource = read(name)
        require(resource["affinity"] == [0]
            and resource["limits"]["address_space"] == [536870912, 536870912]
            and resource["limits"]["file_size"] == [4194304, 4194304]
            and resource["actual_host_fee"] is None, "ORIGINAL_RESOURCE_LIMITS")
    clock = q["clock_before_final_output"]
    require(clock["deadline_ns"] == clock["started_ns"] + 240000000000
        and clock["cleanup_deadline_ns"] <= clock["started_ns"] + 270000000000
        and clock["observed_ns"] < clock["cleanup_deadline_ns"]
        and clock["expired"] is False and clock["cleanup_expired"] is False
        and clock["closed"] is True, "PERSISTENT_SCIENCE_CLOCK")
    secondary = read("SECONDARY_ERRORS.json")["failure"]
    require(secondary["primary"] is None and secondary["secondary"] == []
        and secondary["secondary_seen"] is False
        and secondary["secondary_record_failed"] is False, "NO_LATE_SCIENCE_ERROR")
    expected_names = set(contract["normal_top_files"])
    source_seal_names = ["FIXTURES.json", "IMPORTS_CANDIDATE.json",
                         "SOURCE_BEFORE.json", "RESOURCE_BEFORE.json"]
    candidate_observed_ns = []
    reserved = attempted = metered = 0
    by_kind, library_sum = {}, {}
    positive_summaries = []
    for ordinal, name in enumerate(ids):
        prefix = "cases/" + name + "/"
        four = [prefix + leaf for leaf in ("INPUT.json", "ENTERED.json", "RETURNED.json", "CHECK.json")]
        expected_names.update(four)
        source_seal_names.extend(four)
        inp, entered, returned, checked = [read(path) for path in four]
        require(entered["ordinal"] == checked["entered_ordinal"] == ordinal
            and entered["name"] == returned["name"] == checked["name"] == name
            and entered["reference_imported"] is False and checked["passed"] is True,
            "CASE_ORDINAL_AND_PASS")
        linked(entered["input"])
        linked(returned["input"])
        linked(returned["entered"])
        require(entered["input"]["path"] == four[0]
            and returned["input"] == entered["input"]
            and returned["entered"]["path"] == four[1], "CASE_INPUT_LINK")
        require(inp["source_freeze_sha256"] == run["science_freeze"]["sha256"]
            and inp["tolerance"] == ["1", str(1 << 40)]
            and inp["deadline_ns"] == (0 if ordinal == 19 else clock["deadline_ns"]),
            "CASE_FIXED_INPUT_GATE")
        require(entered["monotonic_ns"] <= returned["observed_ns"], "CASE_EVENT_ORDER")
        candidate_observed_ns.append(returned["observed_ns"])
        require(checked["expected_refusal"] is (ordinal >= 10)
                and returned["returned"] is (ordinal < 10), "CASE_RETURN_KIND")
        if ordinal >= 10:
            kind, message = contract["errors"][ordinal - 10]
            error = returned["original_exception"]
            require(error["type"] == kind and error["message"] == message
                and returned["original_return"] is None, "ORIGINAL_REFUSAL")
            require(not any(checked["library_delta"].values()), "REFUSAL_NUMERIC_WORK_ZERO")
        else:
            require(returned["original_exception"] is None, "POSITIVE_ORIGINAL_RETURN")
        failure = returned["failure"]
        require(failure["secondary"] == [] and failure["secondary_seen"] is False
                and failure["secondary_record_failed"] is False, "CASE_SECONDARY_CLEAR")
        work = checked["work"]
        reserved += typed_int(typed_field(work, "reserved_units"))
        attempted += typed_int(typed_field(work, "attempted_units"))
        metered += typed_int(typed_field(work, "metered_entries"))
        kinds = typed_field(work, "by_kind")
        require(kinds["t"] == "dict", "WORK_KIND_MAPPING")
        for key, value in kinds["v"]:
            by_kind[key] = by_kind.get(key, 0) + typed_int(value)
        for key, value in checked["library_delta"].items():
            require(type(value) is int and value >= 0, "NONNEGATIVE_LIBRARY_DELTA")
            library_sum[key] = library_sum.get(key, 0) + value
    totals = q["cumulative_candidate_work"]
    require(totals == {"reserved_units": reserved, "attempted_units": attempted,
        "metered_entries": metered, "by_kind": by_kind, "library_observed": library_sum},
        "WORK_SUM_FROM_ORIGINALS")
    seal = read("CANDIDATE_SEAL.json")
    linked(q["candidate_seal"])
    require(q["candidate_seal"]["path"] == "CANDIDATE_SEAL.json"
        and seal["phase"] == "ALL_TWENTY_CANDIDATES_COMPLETE"
        and seal["candidate_count"] == 20 and seal["reference_imported"] is False
        and seal["immutable_after_seal"] is True, "CANDIDATE_SEAL")
    require(seal["files"] == [by_name[n] for n in sorted(source_seal_names)]
        and len(seal["files"]) == 84, "ALL_84_PRE_REFERENCE_ORIGINALS")
    reference = q["reference"]
    require(reference == read("REFERENCE_TOTALS.json")
        and reference["finite_differences"] == 0 and reference["decimal_tolerance"] == "1e-65"
        and reference["outward_roundoff_proof"] is False, "REFERENCE_SCOPE")
    require([x["name"] for x in reference["cases"]] == ids[:10], "REFERENCE_CASE_ORDER")
    ordinal = points = 0
    for case in reference["cases"]:
        name, count = case["name"], case["points"]
        require(type(count) is int and 0 <= count <= caps[name] and case["passed"] is True,
                "REFERENCE_POINT_COUNT")
        points += count
        prefixes = ["reference/" + name + "/point_%02d" % i for i in range(count)]
        if name in contract["anchors"]:
            prefixes.append("anchors/" + name)
        for prefix in prefixes:
            files = [prefix + "_" + stage + ".json" for stage in ("ENTERED", "RETURNED", "CHECK")]
            expected_names.update(files)
            enter, returned, check = [read(path) for path in files]
            require(enter["ordinal"] == ordinal
                and enter["monotonic_ns"] > max(candidate_observed_ns)
                and enter["monotonic_ns"] <= returned["observed_ns"]
                and returned["returned"] is True and returned["original_error"] is None
                and check["passed"] is True, "REFERENCE_AFTER_ALL_CANDIDATES")
            for key in ("candidate_input", "candidate_return", "candidate_seal"):
                linked(enter["input_links"][key])
                require(check["input_links"][key] == enter["input_links"][key],
                        "REFERENCE_INPUT_LINKS")
            linked(check["reference"])
            require(check["reference"]["path"] == files[1], "REFERENCE_RETURN_LINK")
            ordinal += 1
        positive_summaries.append(case)
    require(reference["completed_candidate_points"] == reference["point_calls"] == points <= 20
        and reference["reference_calls"] == ordinal == points + 5
        and reference["analytic_calls"] == 5
        and state["reference_attempts"] == state["reference_returns"] == ordinal
        and state["point_reference_returns"] == points and state["anchor_returns"] == 5
        and reference["mathematical_backups"] <= 22
        and reference["reference_roots"] == reference["mathematical_backups"] + 5 <= 27
        and reference["reference_h_evaluations"] == 280 * reference["reference_roots"] <= 7560,
        "REFERENCE_TOTALS_AND_BOUNDS")
    require(library_sum["elementary.inverse_calls"] == reference["mathematical_backups"],
            "MATHEMATICAL_BACKUPS_CROSSLINK")
    require(set(names) == expected_names, "COMPLETE_EXACT_DYNAMIC_NAME_SET")
    manifest = read("ARTIFACT_MANIFEST.json")
    require(manifest["passed_before_final_exit"] is True
        and manifest["final_exit_zero_and_outer_readback_required"] is True
        and manifest["files_excluding_self"] == [r for r in rows if r["path"] != "ARTIFACT_MANIFEST.json"]
        and manifest["files_including_self"] == len(rows)
        and manifest["bytes_including_self"] == total, "INCLUSIVE_SCIENCE_MANIFEST")
    return {"schema": "hepta.fixedlaw20.original-result-readback.v1", "passed": True,
        "files": len(rows), "bytes": total, "candidate_calls": 20, "positive_returns": 10,
        "expected_refusals": 10, "reference_calls": ordinal, "reference": reference,
        "candidate_seal": q["candidate_seal"], "work": totals,
        "source_before_after_exact": True, "cases": positive_summaries,
        "scientific_imports_or_evaluations_by_reader": 0,
        "natural_calibration_error": None, "actual_online_planning_fee": None,
        "outer_zero_exit_and_delivery_required": True}
