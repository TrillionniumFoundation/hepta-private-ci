"""Read original multimodal results and retained work; evaluate no science."""
import json
from pathlib import Path
from actions_io import bounded_read, exact_path, inventory, pin, raw_json
from route_support import BASE, SCIENCE_BYTES, json_file, require

LIBRARY_KEYS = ("fixed.integer_square_root_calls", "elementary.h_evaluations",
    "elementary.cosh_series_terms", "elementary.log_series_terms",
    "elementary.inverse_calls", "elementary.inverse_point_calls", "elementary.inverse_iterations")
REFERENCE_WORK = {"root_attempts": 5, "roots": 5, "h_evaluations": 1400,
    "leaf_nodes": 13, "leaf_terms": 29, "leaf_log_attempts": 28, "leaf_logs": 28,
    "mixture_products": 52, "mean_terms": 7, "variance_pairs": 11,
    "directional_mean_terms": 14, "directional_variance_pairs": 22}

def unpack(record):
    visits = [0]
    def walk(item, depth):
        visits[0] += 1
        require(depth <= 64 and visits[0] <= 100000 and type(item) is dict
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


def selected(record, name, tag="dict"):
    require(type(record) is dict and set(record) == {"t", "v"}
        and record["t"] == tag and type(record["v"]) is list, "TYPED_CONTAINER")
    pairs = record["v"]
    require(all(type(p) is list and len(p) == 2 and type(p[0]) is str for p in pairs)
        and len({p[0] for p in pairs}) == len(pairs), "TYPED_UNIQUE_FIELDS")
    values = [v for k, v in pairs if k == name]
    require(len(values) == 1, "TYPED_REQUIRED_FIELD")
    return values[0]


def validate(root, run):
    root = Path(root)
    rows, total = inventory(root)
    require(0 < len(rows) <= 192 and total <= SCIENCE_BYTES, "SCIENCE_INCLUSIVE_CAPACITY")
    by_name = {row["path"]: row for row in rows}
    require(len(by_name) == len(rows), "UNIQUE_ORIGINALS")
    contract_path = BASE / "SCIENCE_WRITER_CONTRACT_V1.json"
    require(pin(bounded_read(contract_path)) == run["writer_contract"], "WRITER_CONTRACT_PIN")
    contract = json_file(contract_path)
    require(len(contract["normal_paths"]) == 126 and set(by_name) == set(contract["normal_paths"]),
            "EXACT_126_NORMAL_FILES")
    require(len(contract["allowed_paths"]) == 127
        and set(contract["allowed_paths"]) == set(by_name) | {"FAILURE.json"}, "EXACT_ALLOWED_SET")
    checks, cached = [], {}
    def gate(name, value):
        require(value, name)
        checks.append(name)
    def get(name):
        require(name in by_name, "MISSING_ORIGINAL")
        if name in cached:
            return cached[name]
        raw = bounded_read(exact_path(root, name), 2097152)
        require(pin(raw) == {k: by_name[name][k] for k in ("bytes", "sha256")}, "ORIGINAL_PIN")
        value = json.loads(raw, parse_constant=lambda x: (_ for _ in ()).throw(ValueError("NONFINITE_JSON")))
        require(raw_json(value) == raw, "CANONICAL_JSON")
        cached[name] = value
        return value
    def linked(row, name=None):
        require(type(row) is dict and set(row) == {"path", "bytes", "sha256"}, "PIN_SCHEMA")
        require(row["path"] in by_name and row == by_name[row["path"]]
            and (name is None or row["path"] == name), "ORIGINAL_LINK")
        return get(row["path"])
    def clean(failure, primary):
        return (type(failure) is dict and (failure["primary"] is not None) is primary
            and failure["secondary"] == [] and failure["secondary_seen"] is False
            and failure["secondary_record_failed"] is False)
    for name in by_name:
        get(name)
    ids, errors, counts = contract["case_ids"], contract["errors"], contract["point_counts"]
    gate("FROZEN_AXES", len(ids) == len(set(ids)) == 20 and len(errors) == 10
        and list(counts) == sorted(ids[:10]) and sum(counts.values()) == 11)
    q = get("QUALIFICATION.json")
    c, state = q["candidates"], q["state"]
    gate("QUALIFICATION_SCOPE", q["schema"] == "fixed-law-multimodal-qualification.v1"
        and q["passed"] is True and c == {"attempts": 20, "returns": 10,
            "expected_refusals": 10, "optimize_entries": 3, "evaluate_at_entries": 17, "ids": ids}
        and q["execution_permission"] == "DENY_ALL"
        and q["scope"] == "FIXED_PAIRED_SYNTHETIC_MODALITY_TASKS_ONLY"
        and q["utility_coefficients_optimized"] is False and q["every_search_gap_closed"] is False
        and q["authoritative_outer_exit_zero_required"] is True)
    gate("NULL_AND_NO_MODEL_SCOPE", q["natural_calibration_error"] is None
        and q["actual_online_planning_fee"] is None and q["actual_model_invocations"] == 0
        and q["training_calls"] == q["finite_differences"] == 0)
    gate("SAVED_COUNTS", state["candidate_completed_ids"] == ids
        and state["candidate_attempts"] == 20 and state["candidate_returns"] == 10
        and state["expected_refusals"] == 10 and state["fixture_factory_attempts"] == 1
        and state["fixture_factory_returns"] == 1 and state["optimize_entries"] == 3
        and state["evaluate_at_entries"] == 17
        and state["reference_attempts"] == state["reference_returns"] == state["point_reference_returns"] == 11
        and state["analytic_relation_calls"] == state["analytic_relation_returns"] == 1
        and state["reference_load_started"] is True and state["reference_import_completed"] is True)
    before, after = get("SOURCE_BEFORE.json"), get("SOURCE_AFTER.json")
    original_freeze = json_file(BASE / "science/SOURCE_FREEZE_V1.json")
    gate("ORIGINAL_SOURCE_BEFORE_AFTER", before == after and q["source_before_after_exact"] is True
        and before["freeze_sha256"] == run["science_freeze"]["sha256"]
        and before["source_root"] == run["source_root"]
        and before["files"] == [{k: row[k] for k in ("path", "bytes", "sha256")}
                               for row in original_freeze["files"]])
    for name in ("RESOURCE_BEFORE.json", "RESOURCE_AFTER.json"):
        value = get(name)
        gate("ACTUAL_RESOURCE_" + name, value["python"] == run["environment"]["python_version_tuple"]
            and value["affinity"] == [0] and value["actual_host_fee"] is None
            and value["limits"] == {"address_space": [536870912, 536870912],
                                   "file_size": [4194304, 4194304]})
    clock = q["clock_before_final_output"]
    gate("SCIENTIFIC_CLOCK", clock["expired"] is False and clock["cleanup_expired"] is False
        and clock["closed"] is True and clock["deadline_ns"] - clock["started_ns"] == 240000000000
        and clock["observed_ns"] < clock["cleanup_deadline_ns"] <= clock["started_ns"] + 270000000000)
    fixtures = get("FIXTURES.json")
    gate("FIXTURE_CLOSURE", fixtures["t"] == "tuple" and len(fixtures["v"]) == 20)
    previous = state["library_initial"]
    gate("LIBRARY_AXIS", set(previous) == set(LIBRARY_KEYS)
        and all(type(n) is int and n >= 0 for n in previous.values()))
    total_library = dict.fromkeys(LIBRARY_KEYS, 0)
    total_reserved = total_attempted = total_metered = 0
    total_kinds, cases = {}, []
    last_observed = 0
    for ordinal, name in enumerate(ids):
        prefix = "cases/" + name + "/"
        inp, entered, ret, checked = (get(prefix + leaf) for leaf in
            ("INPUT.json", "ENTERED.json", "RETURNED.json", "CHECK.json"))
        returned = ordinal < 10
        operation = "optimize" if ordinal in (1, 8, 9) else "evaluate"
        limit = 128 if ordinal == 9 else 80000000
        gate("CASE_INPUT_" + name, inp["case"] == fixtures["v"][ordinal]
            and unpack(selected(inp["case"], "name", "Case")) == name
            and unpack(selected(inp["case"], "operation", "Case")) == operation
            and unpack(selected(inp["case"], "operation_limit", "Case")) == limit
            and inp["operation"] == operation
            and inp["tolerance"] == (["1", "1099511627776"] if operation == "optimize" else None)
            and inp["source_freeze_sha256"] == run["science_freeze"]["sha256"]
            and inp["deadline_ns"] == clock["deadline_ns"])
        linked(entered["input"], prefix + "INPUT.json")
        linked(ret["input"], prefix + "INPUT.json")
        linked(ret["entered"], prefix + "ENTERED.json")
        gate("CASE_RETURN_" + name, entered["ordinal"] == ordinal and entered["name"] == name
            and entered["reference_imported"] is False and ret["name"] == name
            and ret["returned"] is returned and entered["monotonic_ns"] >= last_observed
            and ret["observed_ns"] >= entered["monotonic_ns"]
            and clean(ret["failure"], not returned)
            and checked["passed"] is True and checked["name"] == name
            and checked["entered_ordinal"] == ordinal and checked["expected_refusal"] is (not returned))
        last_observed = ret["observed_ns"]
        gate("CASE_LIBRARY_CHAIN_" + name, entered["library_before"] == ret["library_before"] == previous
            and set(ret["library_after"]) == set(LIBRARY_KEYS)
            and all(type(ret["library_after"][k]) is int and ret["library_after"][k] >= previous[k]
                    for k in LIBRARY_KEYS))
        delta = {k: ret["library_after"][k] - previous[k] for k in LIBRARY_KEYS}
        previous = ret["library_after"]
        gate("CASE_LIBRARY_DELTA_" + name, checked["library_delta"] == delta)
        work = unpack(checked["work"])
        original_work = selected(ret["original_return"], "work") if returned else selected(
            ret["original_exception_attributes"], "optimizer_work")
        gate("CASE_RETAINED_WORK_" + name, unpack(original_work) == work
            and all(type(work[k]) is int and work[k] >= 0 for k in
                ("reserved_units", "attempted_units", "reservation_limit", "metered_entries", "elapsed_ns", "deadline_ns"))
            and work["reservation_limit"] == limit and work["deadline_ns"] == clock["deadline_ns"]
            and work["reserved_units"] <= limit and work["attempted_units"] >= work["reserved_units"]
            and work["expired"] is False and type(work["secondary_types"]) is tuple
            and all(type(v) is int and v >= 0 for v in work["by_kind"].values())
            and sum(work["by_kind"].values()) == work["reserved_units"]
            and set(work["library_observed"]) <= set(LIBRARY_KEYS)
            and all(work["library_observed"].get(k, 0) == delta[k] for k in LIBRARY_KEYS))
        if returned:
            gate("POSITIVE_SCOPE_" + name, ret["original_exception"] is None
                and ret["original_exception_attributes"] is None
                and unpack(selected(ret["original_return"], "natural_calibration_error")) is None
                and unpack(selected(ret["original_return"], "actual_online_planning_fee")) is None
                and unpack(selected(ret["original_return"], "utility_coefficients_optimized")) is False
                and unpack(selected(ret["original_return"], "execution_permission")) == "DENY_ALL")
        else:
            gate("EXPECTED_REFUSAL_" + name, ret["original_return"] is None
                and ret["original_exception"]["type"] == errors[ordinal - 10][0]
                and ret["original_exception"]["message"] == errors[ordinal - 10][1]
                and all(n == 0 for n in delta.values()) and work["by_kind"].get("range_reduction", 0) == 0)
        if ordinal == 9:
            raw = ret["original_return"]
            gate("RESERVATION_STOP_UNKNOWN_LOWER", unpack(selected(raw, "status")) == "RESERVATION_LIMIT"
                and unpack(selected(raw, "completed_evaluations")) == 0
                and all(unpack(selected(raw, k)) is None for k in ("global_lower", "gap", "selected"))
                and unpack(selected(raw, "completed_points")) == []
                and unpack(selected(raw, "global_upper")) == ["0", "1"]
                and (work["reserved_units"], work["attempted_units"], work["metered_entries"]) == (27, 155, 28)
                and work["by_kind"].get("evaluation_attempt", 0) == 0)
        total_reserved += work["reserved_units"]
        total_attempted += work["attempted_units"]
        total_metered += work["metered_entries"]
        for key, value in work["by_kind"].items():
            total_kinds[key] = total_kinds.get(key, 0) + value
        for key in LIBRARY_KEYS:
            total_library[key] += delta[key]
        cases.append({"name": name, "operation": operation, "returned": returned})
    expected_total = {"reserved_units": total_reserved, "attempted_units": total_attempted,
        "metered_entries": total_metered, "by_kind": total_kinds, "library_observed": total_library}
    gate("CUMULATIVE_CANDIDATE_WORK", q["cumulative_candidate_work"] == expected_total
        and previous == state["library_final_candidate"]
        and total_library == {k: previous[k] - state["library_initial"][k] for k in LIBRARY_KEYS}
        and total_library["elementary.inverse_calls"] == 5
        and total_library["elementary.inverse_point_calls"] <= 10
        and total_library["elementary.inverse_iterations"] <= 1280
        and total_library["elementary.h_evaluations"] <= 1285
        and total_library["elementary.cosh_series_terms"] <= 103600
        and total_library["elementary.log_series_terms"] <= 164480
        and total_library["fixed.integer_square_root_calls"] <= 10330)
    seal = linked(q["candidate_seal"], "CANDIDATE_SEAL.json")
    gate("COMPLETE_PRE_REFERENCE_SEAL", seal["schema"] == "multimodal-m9.candidate-seal.v1"
        and seal["phase"] == "ALL_TWENTY_CANDIDATES_COMPLETE"
        and seal["candidate_count"] == 20 and seal["reference_imported"] is False
        and seal["immutable_after_seal"] is True and len(seal["files"]) == 84
        and [r["path"] for r in seal["files"]] == contract["preseal_paths"]
        and seal["details"] == {"attempts": 20, "returns": 10, "expected_refusals": 10,
            "optimize_entries": 3, "evaluate_at_entries": 17,
            "library_initial": state["library_initial"], "library_final": previous})
    for row in seal["files"]:
        linked(row)
    ref = get("REFERENCE_TOTALS.json")
    gate("REFERENCE_SUMMARY", ref == q["reference"] and ref["reference_calls"] == ref["point_calls"] == 11
        and ref["completed_candidate_points"] == 11 and ref["mathematical_backups"] == 5
        and ref["reference_roots"] == 5 and ref["reference_h_evaluations"] == 1400
        and ref["reference_work"] == REFERENCE_WORK
        and ref["finite_differences"] == 0 and ref["decimal_tolerance"] == "1e-65"
        and ref["outward_roundoff_proof"] is False
        and ref["planned_points"] == 11 and ref["planned_backups"] == ref["planned_reference_roots"] == 5
        and [r["name"] for r in ref["cases"]] == ids[:10]
        and all(r["passed"] is True and r["points"] == counts[r["name"]] for r in ref["cases"]))
    reference_work, reference_pins = dict.fromkeys(REFERENCE_WORK, 0), []
    ordinal = value_checks = gradient_checks = 0
    for name in ids[:10]:
        for index in range(counts[name]):
            prefix = "reference/" + name + "/point_%02d" % index
            entered, returned, checked = (get(prefix + "_" + suffix + ".json")
                                         for suffix in ("ENTERED", "RETURNED", "CHECK"))
            links = entered["input_links"]
            linked(links["candidate_input"], "cases/" + name + "/INPUT.json")
            linked(links["candidate_return"], "cases/" + name + "/RETURNED.json")
            linked(links["candidate_seal"], "CANDIDATE_SEAL.json")
            gate("REFERENCE_ORDER_" + prefix, entered["ordinal"] == ordinal
                and links["point_index"] == index and links["candidate_seal"] == q["candidate_seal"]
                and entered["monotonic_ns"] >= last_observed
                and returned["observed_ns"] >= entered["monotonic_ns"]
                and returned["returned"] is True and returned["input_links"] == links
                and returned["original_error"] is None and clean(returned["failure"], False))
            last_observed = returned["observed_ns"]
            original = unpack(returned["original_return"])
            work = original["work"]
            gate("REFERENCE_RETAINED_WORK_" + prefix, set(work) == set(REFERENCE_WORK)
                and all(type(v) is int and v >= 0 for v in work.values())
                and unpack(returned["partial_reference_work"]) == work
                and unpack(returned["partial_reference_value"]) is None)
            for key, value in work.items():
                reference_work[key] += value
            returned_name = prefix + "_RETURNED.json"
            linked(checked["reference"], returned_name)
            gate("REFERENCE_DIAGNOSTICS_" + prefix, checked["input_links"] == links
                and checked["passed"] is True and checked["tolerance"] == "1e-65"
                and checked["outward_roundoff_proof"] is False
                and checked["finite_difference_calls"] == 0
                and checked["candidate_relations"]["passed"] is True
                and checked["candidate_relations"]["points"] == counts[name])
            expected_labels = ["node_value:%d" % n for n in range(len(original["node_values"]))]
            expected_labels += ["node_gradient:%d:%d" % (n, m)
                for n, row in enumerate(original["node_gradients"]) for m in range(len(row))]
            observed_values = list(original["node_values"])
            observed_values += [v for row in original["node_gradients"] for v in row]
            gate("ALL_NODE_DIAGNOSTIC_LINKS_" + prefix,
                [r["label"] for r in checked["checks"]] == expected_labels
                and [r["reference"] for r in checked["checks"]] == observed_values
                and all(r["passed"] is True for r in checked["checks"])
                and original["value"] == original["node_values"][-1]
                and original["gradient"] == original["node_gradients"][-1])
            value_checks += len(original["node_values"])
            gradient_checks += sum(len(row) for row in original["node_gradients"])
            reference_pins.append(by_name[returned_name])
            ordinal += 1
    gate("INDEPENDENT_REFERENCE_TOTALS", ordinal == 11 and reference_work == REFERENCE_WORK
        and (value_checks, gradient_checks) == (18, 35))
    anchors = linked(ref["analytic_relation"], "ANALYTIC_RELATIONS.json")
    expected_work = {"log_attempts": 4, "logs": 4, "exp_attempts": 4, "exps": 4,
                     "sqrt_attempts": 1, "sqrts": 1, "checks": 34}
    gate("ALL_ANALYTIC_RELATIONS", anchors["passed"] is True
        and anchors["candidate_seal"] == q["candidate_seal"]
        and anchors["point_reference_returns"] == reference_pins
        and anchors["candidate_inputs"] == [by_name["cases/" + name + "/INPUT.json"] for name in ids[:10]]
        and len(anchors["checks"]) == 34 and all(row["passed"] is True for row in anchors["checks"])
        and anchors["work"] == ref["analytic_work"] == state["analytic_relation_work"] == expected_work
        and anchors["additional_candidate_calls"] == anchors["additional_root_solves"] == anchors["finite_differences"] == 0
        and anchors["outward_roundoff_proof"] is False
        and anchors["strictly_positive_double_support_fee_at_zero_weight_executed"] is False)
    imports_before, imports_after = get("IMPORTS_CANDIDATE.json"), get("IMPORTS_FINAL.json")
    reference_module = "multimodal_m9_independent_reference_v1"
    gate("REFERENCE_IMPORTED_ONLY_AFTER_SEAL", reference_module not in imports_before
        and not any(k.endswith((".q_reference", ".q_numeric", ".q_anchors")) for k in imports_before)
        and reference_module in imports_after)
    journal = get("SECONDARY_ERRORS.json")
    gate("NO_UNREPORTED_FAILURE", clean(journal["failure"], False) and journal["state"] == state
        and journal["clock"]["expired"] is False and journal["clock"]["cleanup_expired"] is False)
    manifest = get("ARTIFACT_MANIFEST.json")
    gate("MANIFEST_COMPLETE_INCLUSIVE", manifest["schema"] == "multimodal-m9.qualification-artifacts.v1"
        and manifest["files_excluding_self"] == [r for r in rows if r["path"] != "ARTIFACT_MANIFEST.json"]
        and manifest["bytes_including_self"] == total and manifest["files_including_self"] == 126
        and manifest["passed_before_final_exit"] is True
        and manifest["final_exit_zero_and_outer_readback_required"] is True
        and manifest["clock"]["expired"] is False and manifest["clock"]["cleanup_expired"] is False)
    final_rows, final_total = inventory(root)
    gate("ALL_ORIGINAL_BYTES_UNCHANGED", rows == final_rows and total == final_total)
    return {"schema": "hepta.multimodal20.original-readback.v1", "passed": True,
        "checks": checks, "originals": rows, "original_count": len(rows), "original_bytes": total,
        "cases": cases, "candidate_work": expected_total, "reference": ref,
        "candidate_evaluations_by_reader": 0, "reference_evaluations_by_reader": 0,
        "producer_authentication": False, "natural_calibration_error": None,
        "host_cost": None, "utility_coefficients_optimized": False,
        "scientific_scope": "FIXED_PAIRED_SYNTHETIC_MODALITY_TASKS_ONLY",
        "authoritative_outer_zero_exit_and_echild_still_required": True,
        "aggregate_owned_cgroup_memory_verified": False,
        "aggregate_owned_cgroup_memory_bytes": None}
