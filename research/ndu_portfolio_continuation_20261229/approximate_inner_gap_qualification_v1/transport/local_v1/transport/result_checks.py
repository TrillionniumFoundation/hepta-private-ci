"""Read only retained Gap22 originals; no scientific module, fixture or oracle imports."""
import json
from pathlib import Path
from actions_io import bounded_read, exact_path, inventory, pin
from route_support import BASE, ACTUAL, ORIGINAL_SCIENCE_FREEZE_SHA256

COUNTERS = ("public_attempts", "public_returns", "attempts", "completed",
            "checkpoint_attempts", "checkpoint_completed")
FAILURE_CODES = ("FRACTION_TYPE", "SHAPE", "SHAPE", "EPSILON", "EPSILON",
                 "GRADIENT_ORDER", "WEIGHT_SUM", "VALUE_ORDER", "VALUE_RANGE",
                 "INPUT_BITS", "OPERATION_BUDGET", "FINAL_CALLBACK",
                 "DEADLINE", "WEIGHT_DOMAIN")


def strict_json(raw):
    def pairs(rows):
        result = {}
        for key, value in rows:
            if key in result:
                raise ValueError("DUPLICATE_JSON_KEY")
            result[key] = value
        return result
    def forbidden(value):
        raise ValueError("SCIENTIFIC_JSON_NONINTEGER_NUMBER")
    return json.loads(raw.decode("ascii"), object_pairs_hook=pairs,
                      parse_float=forbidden, parse_constant=forbidden)


def validate(root, run):
    root = Path(root)
    checks = 0
    def require(value, label):
        nonlocal checks
        checks += 1
        if checks > 10000 or not value:
            raise ValueError(label)
    require(root == ACTUAL / "science", "EXACT_SCIENCE_ROOT")
    plan_raw = bounded_read(BASE / "science/OUTPUT_LIMITS_V1.json")
    ledger_raw = bounded_read(BASE / "science/CALL_LEDGER_V1.json")
    require(pin(plan_raw) == run["writer_contract"], "FROZEN_WRITER_CONTRACT")
    require(pin(ledger_raw) == run["call_ledger"], "FROZEN_CALL_LEDGER")
    plan, ledger = strict_json(plan_raw), strict_json(ledger_raw)
    order = [f"P{i:02d}" for i in range(1, 9)] + [f"R{i:02d}" for i in range(1, 15)]
    positives = order[:8]
    require(ledger["case_order"] == order and ledger["reference_ids"] == positives,
            "FIXED_CASE_ORDER")
    normal, allowed = plan["normal_paths"], plan["allowed_paths"]
    require(len(normal) == len(set(normal)) == 180
            and len(allowed) == len(set(allowed)) == 196, "ORIGINAL_NAME_COUNTS")
    require(plan["preseal_count"] == 119 and plan["event_count"] == 62,
            "ORIGINAL_SEAL_EVENT_COUNTS")
    rows, total = inventory(root)
    require(len(rows) == 180 and {r["path"] for r in rows} == set(normal),
            "EXACT_NORMAL_ORIGINALS")
    require(total <= 134217728, "ORIGINAL_SCIENCE_TOTAL")
    raw, values, identities = {}, {}, {}
    for row in rows:
        name = row["path"]
        if name.endswith("/WORK.json") or name in ("FAILURE.json", "SECONDARY.json"):
            limit = 4194304
        elif name.endswith(("/REFERENCE.json", "/RETURNED.json")):
            limit = 1048576
        else:
            limit = 65536
        data = bounded_read(exact_path(root, name), limit)
        require(pin(data) == {"bytes": row["bytes"], "sha256": row["sha256"]},
                "ORIGINAL_READBACK")
        raw[name], values[name], identities[name] = data, strict_json(data), pin(data)
    require("FAILURE.json" not in values and "SECONDARY.json" not in values,
            "NO_FAILURE_IN_NORMAL_SET")
    before = values["SOURCE_BEFORE.json"]
    after = values["SOURCE_AFTER.json"]
    freeze_raw = bounded_read(BASE / "science/SOURCE_FREEZE_V1.json")
    require(pin(freeze_raw) == run["science_freeze"], "ORIGINAL_SOURCE_FREEZE")
    freeze = strict_json(freeze_raw)
    expected_source = [{"path": f["path"], "bytes": f["bytes"],
                        "sha256": f["sha256"]} for f in freeze["files"]]
    require(before == {"source_root": str(BASE / "science"),
                       "freeze_sha256": ORIGINAL_SCIENCE_FREEZE_SHA256,
                       "files": expected_source}, "SOURCE_BEFORE_BINDING")
    require(after["unchanged"] is True and after["identity"] == before,
            "SOURCE_AFTER_BINDING")
    seal = values["CANDIDATE_SEAL.json"]
    require(seal["schema"] == "approximate-inner-gap22.seal.v1"
            and seal["candidate_count"] == 22 and seal["case_order"] == order
            and seal["reference_imported"] is False and seal["immutable_after_seal"] is True
            and seal["source"] == before, "CANDIDATE_SEAL_BINDING")
    require(len(seal["files"]) == 119 and set(seal["files"]) == set(plan["preseal_paths"]),
            "EXACT_PRESEAL_SET")
    for name, expected in seal["files"].items():
        require(identities[name] == expected, "SEALED_ORIGINAL_UNCHANGED")
    module = values["REFERENCE_MODULE.json"]
    require(module["candidate_seal"] == identities["CANDIDATE_SEAL.json"]
            and module["all22_complete_before_import"] is True, "REFERENCE_AFTER_SEAL")
    forbidden = ("approximate_inner_gap_qualification_v1.checks",
                 "approximate_inner_gap_qualification_v1.reference")
    require(all(name not in seal["module_origins"] for name in forbidden),
            "NO_REFERENCE_IN_PRESEAL_ORIGINS")
    require(all(name in module["module_origins"] and name in after["module_origins"]
                for name in forbidden), "REFERENCE_ORIGINS_RETAINED")
    expected_modules = {}
    for row in expected_source:
        name = row["path"]
        for prefix in ("core_source/science_repo/", "science_repo/"):
            if name.startswith(prefix) and name.endswith(".py"):
                module_name = name[len(prefix):-3].replace("/", ".")
                if module_name.endswith(".__init__"):
                    module_name = module_name[:-9]
                require(module_name not in expected_modules, "UNIQUE_SCIENCE_MODULE")
                expected_modules[module_name] = str(BASE / "science" / name)
    for observed in (seal["module_origins"], module["module_origins"], after["module_origins"]):
        for name, record in observed.items():
            require(record == {"file": expected_modules.get(name)}, "MODULE_ORIGIN")
    totals = {key: 0 for key in COUNTERS}
    outcomes, works, case_checks = {}, {}, []
    for index, case in enumerate(order):
        prefix = f"cases/{case}/"
        work, outcome, checked = (values[prefix + name + ".json"]
                                  for name in ("WORK", "OUTCOME", "CHECK"))
        spec = ledger["cases"][index]
        require(spec["id"] == case and outcome["case"] == case, "CASE_BINDING")
        require(work["schema"] == "approximate_inner_gap.record.v1", "WORK_SCHEMA")
        expected = {"public_attempts": 1, "public_returns": int(spec["expected_return"]),
                    "attempts": spec["expected_primitive_attempts"],
                    "completed": spec["expected_primitive_completed"],
                    "checkpoint_attempts": spec["expected_checkpoint_attempts"],
                    "checkpoint_completed": spec["expected_checkpoint_completed"]}
        for key in COUNTERS:
            require(type(work[key]) is int and work[key] == expected[key]
                    and type(outcome[key]) is int and outcome[key] == work[key],
                    "CASE_COUNTER")
            totals[key] += work[key]
        require(type(outcome["returned"]) is bool
                and outcome["returned"] is spec["expected_return"], "CASE_RETURN")
        require(work["execution_permission"] == outcome["execution_permission"] == "DENY_ALL",
                "ORIGINAL_PERMISSION")
        require(all(work[key] is None for key in
                    ("physical_cost", "calibration_coverage", "physical_model_feasibility"))
                and outcome["physical_cost"] is None and outcome["calibration_coverage"] is None,
                "ORIGINAL_UNKNOWNS")
        require(work["secondary"] == [] and outcome["exception"]["secondary"] == []
                and outcome["exception"]["secondary_unrecorded"] == 0, "NO_OBSERVATION_ERROR")
        require(len(work["trace"]) == work["completed"] == sum(work["by_kind"].values()),
                "RETAINED_TRACE_COUNT")
        kinds = {}
        for trace in work["trace"]:
            require(type(trace) is list and len(trace) == 4, "TRACE_ROW")
            kinds[trace[0]] = kinds.get(trace[0], 0) + 1
        require(kinds == work["by_kind"], "TRACE_KINDS")
        returned = case in positives
        require(checked["passed"] is True and checked["reference_required"] is returned
                and type(checked["checks"]) is int and 0 < checked["checks"] <= 4096,
                "ORIGINAL_CASE_CHECK")
        for field, name in (("input", "INPUT"), ("work", "WORK"), ("outcome", "OUTCOME")):
            require(checked[field] == identities[prefix + name + ".json"], "CHECK_RAW_LINK")
        if returned:
            require(work["status"] == "RETURNED" and work["primary"] is None
                    and outcome["code"] is None and outcome["returned_type"] == "GapResult"
                    and outcome["returned_matches_provisional"] is True
                    and outcome["exception"]["primary"] is None, "RETURNED_STATUS")
            require(values[prefix + "RETURNED.json"] == work["provisional_result"],
                    "RETURNED_PROVISIONAL_BYTES")
        else:
            require(work["status"] == "FAILED" and work["primary"] is not None
                    and outcome["code"] == FAILURE_CODES[index - 8]
                    and outcome["returned_type"] is None and not outcome["returned_matches_provisional"]
                    and outcome["exception"]["primary"] is not None, "ORIGINAL_REFUSAL")
        if case == "R11":
            require(work["pending"] == ["mul", "vertex/0/product/0"]
                    and work["trace"][-1][1] == "vertex/0/sign/0", "BUDGET_PREFIX")
        if case == "R12":
            require(work["primary"]["type"] == "FinalCheckpointError"
                    and work["provisional_result"] is not None and work["pending"] is None,
                    "FINAL_CALLBACK_PARTIAL")
        if case == "R13":
            require(work["expired"] is True and work["deadline_ns"] == 0
                    and work["attempts"] == 0, "PREEXPIRED_ONLY")
        outcomes[case], works[case] = outcome, work
        case_checks.append({"case": case, "checks": checked["checks"], "passed": True})
    require(totals == {"public_attempts": 22, "public_returns": 8, "attempts": 829,
                       "completed": 824, "checkpoint_attempts": 1683,
                       "checkpoint_completed": 1681}, "EXACT_CANDIDATE_TOTALS")
    require(seal["candidate_totals"] == totals, "SEALED_TOTALS")
    events = [values[f"events/{i:03d}.json"] for i in range(62)]
    sequence = [(kind, case) for case in order for kind in ("candidate_enter", "candidate_exit")]
    sequence += [("candidates_sealed", None)]
    sequence += [(kind, case) for case in positives for kind in ("reference_enter", "reference_exit")]
    sequence += [("scientific_checks_complete", None)]
    previous = -1
    for index, ((kind, case), event) in enumerate(zip(sequence, events)):
        require(event["ordinal"] == index and event["kind"] == kind and event["case"] == case
                and type(event["monotonic_ns"]) is int and event["monotonic_ns"] >= previous,
                "EXACT_EVENT_SEQUENCE")
        previous = event["monotonic_ns"]
        if kind == "candidate_exit":
            fields = ("returned", "public_attempts", "public_returns", "attempts", "completed", "code")
            require(event["details"] == {key: outcomes[case][key] for key in fields},
                    "CANDIDATE_EVENT_LINK")
    ref_checks, refs, steps = [], [], 0
    for index, case in enumerate(positives):
        prefix = f"cases/{case}/"
        ref, checked = values[prefix + "REFERENCE.json"], values[prefix + "REFERENCE_CHECK.json"]
        enter, leave = events[45 + 2 * index], events[46 + 2 * index]
        count = ledger["reference_steps"][index]
        require(ref["case"] == case and ref["returned"] is True
                and ref["candidate_calls_added"] == 0 and ref["physical_cost"] is None
                and ref["failure"]["primary"] is None and ref["failure"]["secondary"] == [],
                "ORIGINAL_REFERENCE_RETURN")
        require(ref["input"] == identities[prefix + "INPUT.json"]
                and ref["candidate_work"] == identities[prefix + "WORK.json"]
                and ref["candidate_seal"] == identities["CANDIDATE_SEAL.json"],
                "REFERENCE_RAW_LINKS")
        require(ref["result"]["steps"] == ref["work"]["steps"] == count
                and ref["observed_return_ns"] < enter["details"]["deadline_ns"]
                and leave["details"] == {"steps": count, "passed": True}, "REFERENCE_WORK_CLOCK")
        for key in ("support_upper", "uncapped_value_upper", "value_upper",
                    "inner_error_upper", "gap_upper", "maximizing_vertex"):
            require(ref["result"][key] == works[case]["provisional_result"][key],
                    "RETAINED_EXACT_REFERENCE_FIELD")
        require(checked["passed"] is True and type(checked["checks"]) is int
                and 0 < checked["checks"] <= 4096
                and checked["reference"] == identities[prefix + "REFERENCE.json"]
                and checked["candidate_work"] == identities[prefix + "WORK.json"],
                "REFERENCE_CHECK_LINK")
        ref_checks.append({"case": case, "checks": checked["checks"], "passed": True})
        refs.append({"case": case, "steps": count, "returned": True,
                     "deadline_ns": enter["details"]["deadline_ns"]})
        steps += count
    q = values["QUALIFICATION.json"]
    require(q["schema"] == "approximate-inner-gap22.qualification.v1"
            and q["scientific_checks_passed"] is True and q["case_order"] == order
            and q["candidate_totals"] == totals and q["case_checks"] == case_checks
            and q["reference_checks"] == ref_checks and q["references"] == refs,
            "QUALIFICATION_RAW_SUMMARY")
    require(q["candidate_dispatch_attempts"] == q["fixture_attempts"] == q["fixture_returns"] == 22
            and q["reference_attempts"] == q["reference_returns"] == 8
            and q["reference_steps"] == steps == 2340 and q["events"] == 62
            and q["candidate_seal"] == identities["CANDIDATE_SEAL.json"], "QUALIFICATION_COUNTS")
    require(q["execution_permission"] == "DENY_ALL" and q["scope"] == "FIXED_SYNTHETIC_ARITHMETIC_ONLY"
            and q["finite_differences"] == q["roots"] == q["models"] == 0
            and q["complete_transport_result"] is False
            and q["final_zero_exit_and_complete_retention_required"] is True
            and all(q[key] is None for key in ("physical_cost", "calibration_coverage",
                                               "physical_model_feasibility")), "QUALIFICATION_SCOPE")
    resource = values["RESOURCE.json"]
    require(resource["before"] == resource["after"] and resource["echild"] is True
            and resource["final_exit_zero_required"] is True and resource["physical_cost"] is None,
            "SCIENCE_RESOURCE_ECHILD")
    observed = resource["after"]
    require(observed["affinity"] == [0] and observed["limits"] ==
            {"as": [536870912, 536870912], "fsize": [4194304, 4194304]}
            and observed["aggregate_cgroup_observed"] is False and observed["physical_cost"] is None,
            "SCIENCE_ENFORCED_LIMITS")
    clock = resource["clock_before_final_output"]
    require(clock["closed"] is True and clock["expired"] is False
            and clock["cleanup_expired"] is False
            and clock["started_ns"] < clock["observed_ns"] < clock["cleanup_deadline_ns"]
            <= clock["started_ns"] + 210000000000, "ORIGINAL_PHASE_CLOCK")
    return {"schema": "hepta.gap22.retained-result-readback.v1", "passed": True,
            "checks": checks, "science_files": len(rows), "science_bytes": total,
            "candidate_calls": 22, "candidate_returns": 8, "candidate_refusals": 14,
            "candidate_totals": totals, "reference_calls": 8, "reference_steps": steps,
            "preseal_originals": 119, "events": 62, "original_scientific_modules_imported": 0,
            "new_candidate_or_reference_calls": 0, "physical_cost": None,
            "calibration_coverage": None, "physical_model_feasibility": None,
            "authority_requires_original_outer_exit_zero_and_complete_archive": True}
