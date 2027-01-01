"""Post-seal work/partial-state checks, independent of candidate helper calls."""
from .q_capture import decode
from .q_contract import CASE_IDS, ROW_IDS, POINT_IDS, POSITIVE_IDS, ROW_LIMITS
from .q_points import require
from .q_work import delta, solver_work
from .q_rows import inspect_record, match_return


def bridge_work(name, work, returned):
    if name == "R13_nonempty_work":
        require(work == {"prior": 1} and not returned, "NONEMPTY_WORK_UNCHANGED")
        return dict(meter_entered=False, work_unavailable=True)
    require(type(work) is dict and work["schema"] == "unsmoothed-head-bridge-work.v1"
        and work["entered"] == 1 and work["retention_failed"] is False, "BRIDGE_WORK_SCHEMA")
    batch = name in CASE_IDS[-4:]
    require(work["profile"] == ("MULTIMODAL_64_ROWS" if batch else "ONE_COMPLETE_ROW")
        and work["row_cap"] == (64 if batch else 1), "REAL_BATCH_PROFILE")
    limit = 4398 if name == "R31_batch_budget" else 346754 if batch else 5418
    require(work["operation_limit"] == limit, "FIXED_BRIDGE_LIMIT")
    kinds, attempts = work["by_kind"], work["attempted_by_kind"]
    require(set(kinds) == set(attempts) == set(ROW_LIMITS), "BRIDGE_KIND_SET")
    for k, cap in ROW_LIMITS.items():
        ceiling = cap * (64 if batch else 1) + (2 if batch and k == "checkpoint" else 0)
        require(type(kinds[k]) is int and type(attempts[k]) is int
            and 0 <= kinds[k] <= ceiling and kinds[k] <= attempts[k], "BRIDGE_KIND_CAP")
    require(sum(kinds.values()) == work["reserved_units"] <= limit
        and sum(attempts.values()) == work["attempted_units"]
        and work["maximum_integer_bits"] <= 1099, "BRIDGE_SUM_AND_BITS")
    require(work["measured_host_cost"] is None and work["producer_error_bound"] is None
        and work["ideal_head_error_bound"] is None and work["execution_permission"] == "DENY_ALL",
        "BRIDGE_UNKNOWN_SCOPE")
    completed, active = work["completed_rows"], work["active_row"]
    require(type(completed) is list and len(completed) == work["rows_completed"]
        and 0 <= work["rows_completed"] <= work["rows_attempted"] <= work["row_cap"],
        "COMPLETED_ROW_AXIS")
    sums = dict.fromkeys(ROW_LIMITS, 0)
    for row in completed:
        inspect_record(row)
        require(set(row["work"]) == set(ROW_LIMITS)
            and all(type(v) is int and 0 <= v <= ROW_LIMITS[k]
                    for k, v in row["work"].items()), "COMPLETED_ROW_WORK")
        for k in sums:
            sums[k] += row["work"][k]
    if active is not None:
        require(active["index"] == work["rows_attempted"] - 1
            and set(active["by_kind"]) == set(ROW_LIMITS), "ACTIVE_ROW_ID")
        if active["index"] >= work["rows_completed"]:
            for k in sums:
                sums[k] += active["by_kind"][k]
        else:
            require(active["index"] == work["rows_completed"] - 1
                and active["final_checkpoint_passed"] is True, "COMPLETED_ACTIVE_ROW")
    if batch:
        sums["checkpoint"] += 2 if name in ("P29_full_batch64", "R32_batch_final_callback") else 1
    require(sums == kinds, "CROSS_ROW_CUMULATIVE_COUNTERS")
    require(work["return_ready"] is returned
        and (work["first_failure"] is None) is returned, "BRIDGE_RETURN_VS_FAILURE")
    if returned:
        require(work["stage"] == "return"
            and work["rows_attempted"] == work["rows_completed"], "COMPLETE_BRIDGE_RETURN")
    if name in ROW_IDS[:8]:
        require(work["rows_completed"] == 1 and active["final_checkpoint_passed"], "SINGLE_ROW_DONE")
    if name == "P01_256_ones":
        require(work["maximum_integer_bits"] == 1099 and work["reserved_units"] == 4394,
                "P01_FULL_WIDTH_WORK")
    if name == "R12_missing_checkpoint":
        require(work["rows_attempted"] == 0 and work["reserved_units"] == 0, "MISSING_CALLBACK_FIRST")
    if name in ("R01_list_axis", "R02_short_axis", "R03_long_axis", "R14_first_checkpoint"):
        require(kinds["word_decode"] == 0 and kinds["checkpoint"] == 1, "FIRST_ROW_REJECTION")
    if name == "R15_final_checkpoint":
        require(work["stage"] == "row_final" and kinds["checkpoint"] == 7
            and active["arithmetic_complete"] and not active["final_checkpoint_passed"]
            and work["rows_completed"] == 0
            and active["counts_partial"] == (2796203, 5592405, 8388608), "ACTUAL_LAST_CALLBACK")
    if batch:
        expected = {"P29_full_batch64": (64, 64, 281218, 281218),
                    "R30_second_row_domain": (2, 1, 4398, 4398),
                    "R31_batch_budget": (2, 1, 4398, 4399),
                    "R32_batch_final_callback": (2, 2, 8790, 8790)}[name]
        require((work["rows_attempted"], work["rows_completed"], work["reserved_units"],
                 work["attempted_units"]) == expected, "FIXED_SHARED_BATCH_BOUNDARY")
        if name == "R31_batch_budget":
            require(active["words_decoded"] == 1
                and active["attempted_by_kind"]["word_decode"] == 2, "NO_BUDGET_RESET")
        if name == "R32_batch_final_callback":
            require(work["stage"] == "batch_final" and not returned
                and active["final_checkpoint_passed"], "COMPLETE_ROWS_WITHOUT_RETURN")
    return dict(meter_entered=True, known_reserved_units=work["reserved_units"],
                known_attempted_units=work["attempted_units"], rows_completed=len(completed))


def read_all(store, clock):
    records, aggregate = {}, dict(bridge_reserved=0, bridge_attempted=0,
        bridge_completed_rows=0, unmetered_bridge_ids=[], solver_reserved=0,
        solver_attempted=0, solver_by_kind={})
    for ordinal, name in enumerate(CASE_IDS):
        clock.check()
        prefix = "cases/" + name + "/"
        inp, ret, saved = (store.read(prefix + f) for f in
                           ("INPUT.json", "RETURNED.json", "WORK.json"))
        require(ret["input"] == store.identity(prefix + "INPUT.json")
            and ret["entered"] == store.identity(prefix + "ENTERED.json")
            and saved["retained_return"] == store.identity(prefix + "RETURNED.json"),
            "IMMUTABLE_CASE_LINKS")
        entered = store.read(prefix + "ENTERED.json")
        require(entered["ordinal"] == ordinal and entered["reference_imported"] is False,
                "ACTUAL_CALL_ORDER")
        case, work = decode(inp["case"]), decode(saved["original_work"])
        value = decode(ret["original_return"]) if ret["returned"] else None
        require(case.name == name and ret["returned"] is (name in POSITIVE_IDS)
            and not ret["failure"]["secondary_seen"]
            and not ret["failure"]["secondary_record_failed"], "SEALED_OUTCOME")
        observed = delta(saved["library_before"], saved["library_after"])
        if name in POINT_IDS:
            solver_work(work, observed, 80000000, inp["deadline_ns"])
            if name in POINT_IDS[2:]:
                require(not any(observed.values())
                    and not work["by_kind"].get("evaluation_attempt", 0), "POINT_FIRST_REJECT")
            aggregate["solver_reserved"] += work["reserved_units"]
            aggregate["solver_attempted"] += work["attempted_units"]
            for k, v in work["by_kind"].items():
                aggregate["solver_by_kind"][k] = aggregate["solver_by_kind"].get(k, 0) + v
            checked = dict(meter_entered=True, scope="SOLVER_ONLY")
        else:
            require(not any(observed.values()), "BRIDGE_USED_NO_P256")
            checked = bridge_work(name, work, ret["returned"])
            if checked["meter_entered"]:
                aggregate["bridge_reserved"] += work["reserved_units"]
                aggregate["bridge_attempted"] += work["attempted_units"]
                aggregate["bridge_completed_rows"] += work["rows_completed"]
                if ret["returned"]:
                    values = (value,) if name in ROW_IDS else value
                    require(len(values) == len(work["completed_rows"]), "COMPLETE_RETURN_TABLE")
                    for returned_row, record in zip(values, work["completed_rows"]):
                        match_return(returned_row, record)
            else:
                aggregate["unmetered_bridge_ids"].append(name)
        store.write(prefix + "CHECK.json", dict(name=name, passed=True,
            original_input=store.identity(prefix + "INPUT.json"),
            original_return=store.identity(prefix + "RETURNED.json"),
            original_work=store.identity(prefix + "WORK.json"),
            library_delta=observed, check=checked))
        records[name] = dict(case=case, value=value, work=work, observed=observed)
    require(aggregate["bridge_completed_rows"] == 76
        and aggregate["unmetered_bridge_ids"] == ["R13_nonempty_work"], "TOTAL_RETAINED_ROWS")
    return records, aggregate
