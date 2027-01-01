"""Read retained TV24 originals; no fixture, candidate, reference or solver imports."""
import hashlib
import json
from fractions import Fraction
from pathlib import Path
from actions_io import bounded_read, exact_path, identity, inventory
from route_support import BASE, require


def pairs(items):
    out = {}
    for key, value in items:
        require(key not in out, "JSON_DUPLICATE_KEY")
        out[key] = value
    return out


def decode(value, depth=0):
    require(depth <= 32, "EXACT_JSON_DEPTH")
    if type(value) is list:
        require(len(value) <= 4096, "EXACT_JSON_SEQUENCE")
        return [decode(x, depth + 1) for x in value]
    if type(value) is dict:
        if set(value) == {"$integer"}:
            text = value["$integer"]
            require(type(text) is str and len(text) <= 2468, "INTEGER_TEXT")
            result = int(text)
            require(abs(result).bit_length() <= 8192, "INTEGER_BITS")
            return result
        if set(value) == {"$fraction"}:
            pair = value["$fraction"]
            require(type(pair) is list and len(pair) == 2 and all(
                type(x) is str and len(x) <= 2468 for x in pair), "FRACTION_TEXT")
            n, d = map(int, pair)
            require(d > 0 and max(abs(n).bit_length(), d.bit_length()) <= 8192,
                    "FRACTION_BITS")
            result = Fraction(n, d)
            require((result.numerator, result.denominator) == (n, d), "REDUCED_FRACTION")
            return result
        if set(value) == {"$tuple"}:
            items = decode(value["$tuple"], depth + 1)
            require(type(items) is list, "TUPLE_ITEMS")
            return tuple(items)
        require(len(value) <= 2048 and all(type(k) is str and not k.startswith("$")
                for k in value), "EXACT_MAPPING")
        return {k: decode(v, depth + 1) for k, v in value.items()}
    require(value is None or type(value) in (bool, int, str), "EXACT_JSON_SCALAR")
    if type(value) is int:
        require(abs(value).bit_length() <= 8192, "PLAIN_INTEGER_BITS")
    return value


def validate(root, run):
    checks = 0

    def check(value, label):
        nonlocal checks
        checks += 1
        require(value, "TV24_" + label)

    def document(name):
        raw = bounded_read(exact_path(root, name), 1048576)
        return decode(json.loads(raw, object_pairs_hook=pairs,
            parse_constant=lambda x: (_ for _ in ()).throw(ValueError("NONFINITE")),
            parse_float=lambda x: (_ for _ in ()).throw(ValueError("FLOAT_ORIGINAL"))))

    rows, size = inventory(root)
    by_name = {row["path"]: row for row in rows}
    writer_path = BASE / "SCIENCE_WRITER_CONTRACT_V1.json"
    check(identity(writer_path) == run["writer_contract"], "WRITER_CONTRACT_PIN")
    contract = json.loads(bounded_read(writer_path))
    names = contract["normal_names"]
    check(len(rows) == 122 and sorted(by_name) == names, "EXACT_122_NAMES")
    check(size <= 8388608 and all(r["bytes"] <= 524288 for r in rows),
          "SCIENCE_NORMAL_BOUNDS")
    check("FAILED.json" not in by_name and "SOURCE_AFTER_FAILURE.json" not in by_name,
          "NO_FAILURE_ORIGINAL")

    def linked(row, expected=None):
        check(type(row) is dict and set(row) == {"path", "bytes", "sha256"}, "LINK_SHAPE")
        if expected is not None:
            check(row["path"] == expected, "LINK_NAME")
        check(row == by_name.get(row["path"]), "ORIGINAL_LINK")
        return document(row["path"])

    index = document("ORIGINALS.json")
    index_names = [r["path"] for r in index["files"]]
    check(len(index_names) == len(set(index_names)) == 120, "INDEX_120")
    check(set(index_names) == set(names) - {"ORIGINALS.json", "COMPLETE.json"},
          "INDEX_PRE_SELF_SET")
    for row in index["files"]:
        linked(row)
    attempts = index["write_attempts"]
    check(len(attempts) == 120 and [r["path"] for r in attempts] == index_names,
          "INDEX_ATTEMPT_ORDER")
    for row in attempts:
        check({k: row[k] for k in ("path", "bytes", "sha256")} == by_name[row["path"]]
              and row["phase"] == "CLOSED_AND_READ_BACK"
              and row["complete"] is True and row["closed"] is True
              and row["prefix_is_final"] is True and row["prefix_bytes"] == row["bytes"],
              "INDEX_COMPLETE_WRITES")
    check(index["reserved_bytes"] == sum(r["bytes"] for r in index["files"]),
          "PRE_SELF_RESERVED_BYTES")
    check(index["includes_full_exact_originals"] is True
          and index["self_and_terminal_are_in_outer_Runtime_inventory"] is True,
          "INDEX_SCOPE")
    q, terminal = document("QUALIFICATION.json"), document("COMPLETE.json")
    check(q["status"] == "PASS_EXACT_FINITE_CDF_QUALIFICATION", "QUALIFICATION_STATUS")
    check(terminal["phase_complete"] is True and terminal["success_requires_actual_exit_zero"]
          is True and terminal["prefix_alone_is_not_final"] is True, "COMPLETE_SCOPE")
    linked(terminal["qualification"], "QUALIFICATION.json")
    linked(terminal["originals"], "ORIGINALS.json")
    generation = run["science_generation"]
    check(all(x["source_generation"] == generation for x in (q, terminal, index)),
          "SOURCE_GENERATION_LINKS")
    before = linked(q["source_before"], "SOURCE_BEFORE.json")
    after = linked(q["source_after"], "SOURCE_AFTER.json")
    check(before == after and before["generation"] == generation, "SOURCE_BEFORE_AFTER")
    check(len(before["files"]) == 10 and before["schema"] ==
          "hepta.tv24-qualification-source.v1", "ACTIVE_TEN_SOURCES")
    for row, expected in zip(before["files"], contract["active_sources"]):
        raw = row["text"].encode("utf-8")
        check({k: row[k] for k in ("path", "bytes", "sha256")} == expected
              and len(raw) == expected["bytes"]
              and hashlib.sha256(raw).hexdigest() == expected["sha256"]
              and bounded_read(BASE / "science" / row["path"]) == raw, "SOURCE_TEXT")
    env = linked(q["environment"], "ENVIRONMENT.json")
    check(env["python"] == run["environment"]["python_version"]
          and str(Path(env["executable"]).resolve()) == run["environment"]["python_executable"],
          "PYTHON_BINDING")
    check(env["pure_stdlib"] is True and env["requested_cpus"] == 1
          and env["required_outer_seconds"] == 60
          and env["resource_limits"]["address_space_bytes"] == [536870912, 536870912]
          and env["resource_limits"]["cpu_seconds"] == [60, 60], "SCIENCE_RESOURCES")
    check(env["scientific_deadline_ns"] - env["started_ns"] == 30000000000
          and 0 <= q["actual_elapsed_ns"] < 30000000000
          and q["process_id"] == env["process_id"], "SCIENTIFIC_CLOCK")
    fixed = linked(q["fixtures"], "FIXTURE_SPECIFICATIONS.json")
    ids = contract["case_ids"]
    check(fixed["fixed_public_calls"] == 24 and fixed["fixed_reference_calls"] == 10
          and fixed["prepared_before_candidate_import"] is True
          and [x["case_id"] for x in fixed["cases"]] == ids, "FROZEN_CASES")
    seal = linked(q["candidate_originals_seal"], "CANDIDATE_SEAL.json")
    check(seal["passed"] is True and all(v is True for v in seal["checks"].values())
          and seal["all_48_candidate_originals_read_back_before_reference_import"] is True
          and seal["references_imported"] is False
          and [x["case_id"] for x in seal["cases"]] == ids, "CANDIDATE_SEAL")
    order = {name: i for i, name in enumerate(index_names)}
    check(max(order[name + suffix] for name in ids
          for suffix in ("_INTENT.json", "_OUTCOME.json")) < order["CANDIDATE_SEAL.json"]
          < min(order[name + "_REFERENCE_INTENT.json"] for name in ids[:10]),
          "SEAL_BEFORE_REFERENCES")
    candidate_totals = dict(public_calls=0, checkpoint_attempts=0, sort_pair_decisions=0,
        sort_assignments=0, cdf_coordinates=0, verification_coordinates=0)
    candidates = {}
    for i, (row, spec, error_name) in enumerate(zip(seal["cases"], fixed["cases"],
                                                  contract["expected_errors"])):
        name = ids[i]
        intent = linked(row["intent"], name + "_INTENT.json")
        out = linked(row["outcome"], name + "_OUTCOME.json")
        check(row["passed"] is True and out["passed"] is True and out["call_started"] is True
              and out["checks"] and all(v is True for v in out["checks"].values()),
              "CANDIDATE_STORED_CHECKS")
        check(intent["specification"] == out["specification"] == spec
              and out["case_id"] == name and intent["public_calls_before"] == i
              and intent["initial_work"] == spec["initial_work"]
              and intent["shared_deadline_ns"] == env["scientific_deadline_ns"],
              "CANDIDATE_INPUT_LINKS")
        work, meter = out["work"], out["meter"]
        check(0 <= meter["checkpoint_attempts"] <= 306
              and out["elapsed_ns"] >= 0 and out["cpu_elapsed_ns"] >= 0, "CANDIDATE_WORK")
        if i < 10:
            result = out["result"]
            check(out["error"] is None and result is not None and work["completed"] is True,
                  "RETURN_BRANCH")
            check(all(result[k] == spec[k] for k in ("counts", "values", "radius", "box", "beta")),
                  "RESULT_INPUTS")
            check(all(result[k] is None for k in ("scalar_F_value", "inverse_h_value",
                  "global_dag_extrema", "statistical_confidence", "actual_host_cost"))
                  and result["execution_permission"] == "DENY_ALL", "RESULT_NULL_SCOPE")
            check(all(result[k] is False for k in ("uniqueness_claimed",
                  "cross_node_rectangularity_verified", "actual_observation_identity_verified",
                  "complete_joint_axis_verified", "legacy_32bit_consumer_admitted")), "RESULT_FALSE_SCOPE")
        else:
            check(out["result"] is None and out["error"]["type"] == error_name, "REJECTION_BRANCH")
            if name == "R14":
                check(work == {"occupied": 1} and meter["checkpoint_attempts"] == 0,
                      "PREEXISTING_WORK_UNCHANGED")
            else:
                check(work["completed"] is False, "PARTIAL_WORK_NOT_COMPLETED")
        if name != "R14":
            check(work["checkpoints_attempted"] == meter["checkpoint_attempts"], "WORK_METER")
        if name in ("R09", "R10"):
            check(meter["checkpoint_attempts"] == spec["stop_at"], "INJECTED_STOP")
        candidate_totals["public_calls"] += int(out["call_started"])
        candidate_totals["checkpoint_attempts"] += meter["checkpoint_attempts"]
        for key in tuple(candidate_totals)[2:]:
            candidate_totals[key] += work.get(key, 0)
        candidates[name] = out
    cl = seal["ledger"]
    check(cl == q["candidate_ledger"] and cl["public_calls"] == 24 and cl["returned"] == 10
          and cl["raised"] == 14 and cl["passed"] == 24
          and cl["checkpoint_attempts"] == candidate_totals["checkpoint_attempts"] <= 7344
          and cl["frozen_public_cap"] == 24 and cl["frozen_checkpoint_cap"] == 7344, "CANDIDATE_TOTALS")
    refs = linked(q["reference_summary"], "REFERENCE_SUMMARY.json")
    check(refs["passed"] is True and all(v is True for v in refs["checks"].values())
          and [x["case_id"] for x in refs["records"]] == ids[:10], "REFERENCE_SUMMARY")
    totals = dict(public_calls=0, checkpoint_attempts=0, groups_completed=0,
        pivot_attempts=0, eliminated_rows=0, constraint_evaluations=0,
        completed_moves=0, batches_emitted=0)
    batch_count = group_count = 0
    for i, row in enumerate(refs["records"]):
        name = ids[i]
        intent = linked(row["intent"], name + "_REFERENCE_INTENT.json")
        out = linked(row["outcome"], name + "_REFERENCE_OUTCOME.json")
        check(row["passed"] is True and out["passed"] is True and out["error"] is None
              and out["call_started"] is True and all(v is True for v in out["checks"].values()),
              "REFERENCE_STORED_CHECKS")
        check(out["specification"] == intent["specification"] == fixed["cases"][i]
              and out["candidate"] == intent["candidate"] == seal["cases"][i]["outcome"]
              and intent["public_calls_before"] == i and out["batches"] == row["batches"]
              and intent["shared_deadline_ns"] == env["scientific_deadline_ns"], "REFERENCE_LINKS")
        work, result = out["partial_work"], out["result"]
        check(work["completed"] is True and work["checkpoints_attempted"] ==
              out["meter"]["checkpoint_attempts"] and result["nonlinear_F_evaluated"] is False,
              "REFERENCE_WORK")
        expected_batches = contract["batch_counts"].get(name, 0)
        check(len(row["batches"]) == expected_batches, "BATCH_COUNT")
        records = 0
        for ordinal, batch_pin in enumerate(row["batches"]):
            batch = linked(batch_pin, name + "_VERTICES_%02d.json" % ordinal)
            check(batch["case_id"] == name and batch["ordinal"] == ordinal
                  and 1 <= len(batch["records"]) <= 64, "BATCH_IDENTITY")
            records += len(batch["records"])
        batch_count += len(row["batches"])
        candidate = candidates[name]["result"]
        den = candidate["denominator"]
        worst = tuple(Fraction(x, den) for x in candidate["worst_cdf_numerators"])
        best = tuple(Fraction(x, den) for x in candidate["best_cdf_numerators"])
        check(result["order"] == candidate["sorted_positions"], "REFERENCE_ORDER")
        if name == "P10":
            check(not row["batches"] and len(work["moves"]) == work["completed_moves"] == 510
                  and all(x["complete"] is True for x in work["moves"])
                  and work["checkpoints_attempted"] == 514, "TRANSPORT_ORIGINAL_MOVES")
            check(result["worst_cdf"] == worst and result["best_cdf"] == best
                  and result["worst"] == tuple(Fraction(x, den) for x in candidate["worst_numerators"])
                  and result["best"] == tuple(Fraction(x, den) for x in candidate["best_numerators"]),
                  "TRANSPORT_RETAINED_VALUES")
        else:
            check(records == work["groups_attempted"] == work["groups_completed"] ==
                  result["active_sets"] == contract["group_counts"][name]
                  and not work["pending_records"]
                  and result["vertex_count"] == len(work["vertices"]) > 0, "COMPLETE_ACTIVE_SET_RECORDS")
            check(result["maximum_cdf"] == worst and result["minimum_cdf"] == best
                  and result["linear_prefix_extrema_only"] is True, "VERTEX_RETAINED_PREFIXES")
            group_count += records
        totals["public_calls"] += int(out["call_started"])
        totals["checkpoint_attempts"] += out["meter"]["checkpoint_attempts"]
        for key in tuple(totals)[2:]:
            totals[key] += work.get(key, 0)
    rl = refs["ledger"]
    check(rl == q["reference_ledger"] and rl["public_calls"] == rl["returned"] ==
          rl["passed"] == 10 and rl["checkpoint_attempts"] == totals["checkpoint_attempts"] == 10534,
          "REFERENCE_LEDGER")
    check(rl["active_sets_completed"] == group_count == 2501
          and rl["transport_moves_completed"] == totals["completed_moves"] == 510
          and rl["emitted_batch_attempts"] == rl["emitted_batches_saved"] == batch_count == 45,
          "REFERENCE_ACTIVITY_TOTALS")
    check(q["actual_work_from_full_originals"] ==
          {"candidate": candidate_totals, "reference": totals}, "ORIGINAL_WORK_SUMS")
    check(all(q[k] is None for k in ("natural_calibration", "future_drift",
          "global_coupled_row_extrema", "inverse_h_numeric_enclosure",
          "net_natural_utility_improvement")) and q["actual_legacy_32bit_consumer_admission"] is False,
          "QUALIFICATION_NULL_SCOPE")
    check(q["external_native_calls"] == q["model_forward_calls"] == q["training_updates"] == 0,
          "NO_EXTERNAL_SCIENCE")
    return {"schema": "hepta.tv24.retained-original-readback.v1", "passed": True,
        "checks": checks, "science_files": len(rows), "science_bytes": size,
        "case_ids": ids, "candidate_ledger": cl, "reference_ledger": rl,
        "actual_work_from_full_originals": q["actual_work_from_full_originals"],
        "source_generation": generation, "new_candidate_calls": 0, "new_reference_calls": 0,
        "originals_pre_self_entries": 120, "retained_active_set_groups": group_count,
        "retained_vertex_batches": batch_count, "scope": q["claim_scope"],
        "natural_calibration": None, "global_coupled_row_extrema": None,
        "net_natural_utility_improvement": None,
        "final_authority_requires_original_tool_exit_zero_and_ECHILD": True}
