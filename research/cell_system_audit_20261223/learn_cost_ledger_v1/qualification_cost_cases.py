"""Artificial failure-accounting cases; never actual model or resource measurements."""
from copy import deepcopy
from hashlib import sha256
from cost_ledger import audit

U = "hia_local:20261223101"
NANO = 10**9
TEST_UNITS = tuple(f"{arm}:{seed}" for arm in (
    "frozen", "hia_local", "reverse_mode", "box_lsq", "two_sided", "last_row", "shuffled_credit"
) for seed in range(20261223101, 20261223109))

def require(ok, message):
    if not ok:
        raise AssertionError(message)

def phase(index, *, unit=U, start=0, duration=1, stage="train", generation=1):
    counts = {k: 0 for k in ("reader_completed_records", "native_returned", "host_refusals",
              "head_decodes", "source_rows", "attention_pairs", "publications", "journal_frames")}
    counts.update({k: {"reserved": 0, "lower": 0, "upper": 0, "exact": 0}
                   for k in ("reader_calls", "native_calls")})
    return {
        "phase_id": f"artificial-phase-{index}", "unit": unit, "category": "unit_science",
        "learning_generation": generation, "stage": stage, "clock_id": "artificial-clock-A",
        "started_ns": start, "finished_ns": start + duration,
        "observed_through_ns": start + duration, "status": "COMPLETE",
        "cpu_ns": 1, "cpu_coverage": "COMPLETE_PROCESS_TREE", "rss_bytes": 100,
        "rss_basis": "SIMULTANEOUS_TREE_PEAK", "cgroup_memory_peak_bytes": 200,
        "bytes_written": 32, "retained_unit_output_bytes": 100, "counts": counts,
        "receipt_sha256": sha256(f"ARTIFICIAL:{index}:{unit}:{stage}".encode()).hexdigest(),
    }

def execute(emit):
    passed = []

    def trial(name, records, check=None, rejection=None):
        report, error = None, None
        try:
            report = audit(deepcopy(records))
        except ValueError as exc:
            error = str(exc)
        try:
            if rejection is not None:
                require(error is not None and rejection in error, "expected rejection: " + rejection)
            else:
                require(error is None, "unexpected rejection: " + str(error))
                check(report)
        except BaseException as exc:
            emit(name, {"status": "FAIL", "artificial_only": True, "records": records,
                        "report": report, "rejection": error, "failure": repr(exc)})
            raise
        emit(name, {"status": "PASS", "artificial_only": True, "records": records,
                    "report": report, "rejection": error})
        passed.append(name)

    def check_empty(r):
        require(r["fixed_units"] == 56 and len(r["missing_units"]) == 56, "fixed missing denominator")
        require(not r["all_recorded_scientific_costs_complete"] and not r["scientific_completion_established"],
                "empty ledger cannot complete")
    trial("01_empty_preserves_56", [], check_empty)

    records = [phase(i, unit=u, stage="initial_load", generation=0) for i, u in enumerate(TEST_UNITS)]
    def check_full(r):
        require(r["units_with_records"] == 56 and not r["missing_units"], "all fixed units")
        require(r["all_recorded_scientific_costs_complete"], "all recorded costs supplied")
        require(not r["scientific_completion_established"], "cost completeness is not study completion")
    trial("02_recorded_costs_never_establish_science", records, check_full)

    records = [phase(0, duration=900*NANO), phase(1, start=900*NANO, duration=200*NANO, generation=2),
               phase(2, start=1100*NANO, duration=100*NANO+1, stage="E_adopted2", generation=2)]
    trial("03_whole_unit_budget_across_generations_and_E", records,
          lambda r: require(r["units"][U]["active_ns"] == 1200*NANO+1 and
                            r["units"][U]["budget_status"]["active_time"] == "VIOLATION", "whole budget"))

    trial("04_queue_gap_excluded_but_calendar_retained",
          [phase(0, start=100, duration=10), phase(1, start=10000, duration=20)],
          lambda r: require(r["units"][U]["active_ns"] == 30 and
            r["units"][U]["calendar_spans_by_clock"]["artificial-clock-A"]["observed_calendar_span_ns"]
            == 9920, "active/calendar separation"))

    p = phase(0, duration=15); p["status"] = "CANCELLED"
    trial("05_cancelled_cost_retained", [p], lambda r: require(
        r["units"][U]["active_ns"] == 15 and len(r["units"][U]["noncomplete_phases"]) == 1,
        "cancelled work is not free"))

    unknown = phase(0, start=10, duration=9)
    unknown.update(status="UNKNOWN", finished_ns=None, cpu_ns=4, bytes_written=12)
    unknown["counts"]["reader_calls"] = {"reserved": 16, "lower": 3, "upper": 16, "exact": None}
    unknown["counts"]["reader_completed_records"] = 3
    def check_unknown(r):
        c = r["units"][U]
        require(c["active_ns"] is None and c["active_ns_known_lower_bound"] == 9, "unknown wall")
        require(c["cpu_ns_complete_tree"] is None and c["cpu_ns_recorded_lower_bound"] == 4,
                "known process tree does not finish its future CPU")
        require(c["bytes_written"] is None and c["bytes_written_known_lower_bound"] == 12,
                "unfinished output is a lower bound")
        require(c["counts"]["reader_calls"] == {"reserved":16,"lower":3,"upper":16,"exact":None},
                "unknown Reader interval")
        require(c["budget_status"]["rss"] == c["budget_status"]["retained_output"] == "INCOMPLETE",
                "unfinished phase has no final resource pass")
    trial("06_unknown_batch_preserves_intervals_and_partial_costs", [unknown], check_unknown)
    trial("07_unresolved_unit_cannot_start_new_phase",
          [unknown, phase(1, start=30)], rejection="new phase after unresolved")

    p = phase(0)
    p["counts"]["reader_calls"]["reserved"] = 1025
    trial("08_reader_budget_charges_reserved_unknown_capacity", [p], lambda r: require(
        r["units"][U]["training_reader_budget"]["1"] == "VIOLATION", "reserved budget"))

    a, b = phase(0), phase(1, start=1, generation=2)
    a["counts"]["reader_calls"]["reserved"] = b["counts"]["reader_calls"]["reserved"] = 1024
    trial("09_reader_limit_is_per_generation", [a,b], lambda r: require(
        r["units"][U]["training_reader_reservation_by_generation"] == {"1":1024,"2":1024}
        and set(r["units"][U]["training_reader_budget"].values()) == {"WITHIN_RECORDED_RESERVATIONS"},
        "Reader per-generation cap differs from whole-unit time"))

    a, b = phase(0), phase(1, start=1)
    a["cpu_ns"], b["cpu_ns"], b["cpu_coverage"] = 100, 20, "WORKER_ONLY"
    trial("10_worker_CPU_not_whole_tree", [a,b], lambda r: require(
        r["units"][U]["cpu_ns_complete_tree"] is None and
        r["units"][U]["cpu_ns_recorded_lower_bound"] == 120, "partial tree CPU"))
    b["cpu_ns"], b["cpu_coverage"] = None, "UNKNOWN"
    trial("11_missing_CPU_not_zero", [a,b], lambda r: require(
        r["units"][U]["cpu_ns_complete_tree"] is None and
        r["units"][U]["cpu_ns_recorded_lower_bound"] == 100, "missing CPU"))

    p = phase(0); p.update(rss_bytes=1024**3, rss_basis="SINGLE_PROCESS_PEAK",
                           cgroup_memory_peak_bytes=3*1024**3)
    trial("12_cgroup_peak_not_RSS", [p], lambda r: require(
        r["units"][U]["budget_status"]["rss"] == "INCOMPLETE" and
        r["units"][U]["cgroup_memory_peak_bytes_max"] == 3*1024**3, "distinct memory measures"))

    a, b = phase(0), phase(1, start=1)
    a["rss_bytes"] = 1500000000; b["rss_bytes"] = 1600000000
    trial("13_phase_peaks_are_maximum_not_sum", [a,b], lambda r: require(
        r["units"][U]["rss_max_by_basis"] == {"SIMULTANEOUS_TREE_PEAK":1600000000} and
        r["units"][U]["budget_status"]["rss"].startswith("WITHIN_"), "sequential phase peak"))

    p = phase(0); p.update(rss_bytes=2147483649, rss_basis="SIMULTANEOUS_TREE_SAMPLED")
    trial("14_sampled_lower_bound_can_prove_violation", [p], lambda r: require(
        r["units"][U]["budget_status"]["rss"] == "VIOLATION", "observed lower bound"))

    p = phase(0); p.update(bytes_written=10**9, retained_unit_output_bytes=100)
    trial("15_written_IO_is_not_retained_space", [p], lambda r: require(
        r["units"][U]["budget_status"]["retained_output"].startswith("WITHIN_") and
        r["units"][U]["bytes_written"] == 10**9, "IO/space separation"))
    p["retained_unit_output_bytes"] = 134217729
    trial("16_retained_output_limit", [p], lambda r: require(
        r["units"][U]["budget_status"]["retained_output"] == "VIOLATION", "output limit"))

    a, b = phase(0), phase(1, start=1); b["retained_unit_output_bytes"] = 99
    trial("17_create_only_output_cannot_decrease", [a,b], rejection="retained output decreased")
    a, b = phase(0), phase(1, start=1); b["phase_id"] = a["phase_id"]
    trial("18_duplicate_phase_refused", [a,b], rejection="duplicate phase")
    b["phase_id"] = "different-phase"; b["receipt_sha256"] = a["receipt_sha256"]
    trial("19_reused_raw_receipt_refused", [a,b], rejection="same raw receipt")
    trial("20_overlapping_unit_phases_refused",
          [phase(0, start=10, duration=10),phase(1,start=19)], rejection="overlapping")

    a, b = phase(0, start=100, duration=10), phase(1, start=1, duration=2)
    b["clock_id"] = "artificial-clock-B"
    trial("21_different_monotonic_domains_not_subtracted", [a,b], lambda r: require(
        r["units"][U]["active_ns"] == 12 and
        len(r["units"][U]["calendar_spans_by_clock"]) == 2, "independent clock domains"))

    p = phase(0); p["unit"] = "hia_local:20261223109"
    trial("22_foreign_seed_refused", [p], rejection="fixed arm/seed")
    p = phase(0); p["counts"]["native_returned"] = True
    trial("23_boolean_counter_refused", [p], rejection="native_returned")
    p = phase(0); p["counts"]["reader_calls"] = {"reserved":16,"lower":3,"upper":16,"exact":3}
    trial("24_inconsistent_exact_interval_refused", [p], rejection="exact bounds")

    shared, failed, eng = phase(0,duration=7), phase(1,duration=2), phase(2,duration=100)
    shared.update(unit=None,category="shared_science",stage="build",
                  learning_generation=None,retained_unit_output_bytes=None)
    failed["status"]="FAILED"
    eng.update(unit=None,category="engineering",stage="qualification",
               learning_generation=None,retained_unit_output_bytes=None)
    def check_shared(r):
        require(r["scientific_totals_recorded_once"]["active_ns"] == 9 and
                r["engineering_cost_separate"]["active_ns"] == 100, "science/engineering separation")
        require(r["shared_allocation_denominator"] == 56 and
                r["shared_allocated_per_unit"]["active_ns"] == {"num":1,"den":8},
                "shared cost assigned once over fixed 56")
        require(len(r["missing_units"]) == 55, "failed unit is present, others still missing")
    trial("25_shared_cost_once_fixed_denominator", [shared,failed,eng], check_shared)

    p = phase(0); p.update(unit=None,category="engineering",learning_generation=None,
                           retained_unit_output_bytes=None)
    trial("26_train_cannot_hide_as_engineering", [p], rejection="hidden as engineering")

    records = [phase(i,start=i,stage=stage,generation=i)
               for i,stage in enumerate(("E_theta0","E_adopted1","E_adopted2"))]
    for p in records:
        p["counts"]["reader_calls"] = {"reserved":1,"lower":1,"upper":1,"exact":1}
        p["counts"]["reader_completed_records"] = 1
    trial("27_all_three_E_slots_count_actual_invocations", records, lambda r: require(
        r["units"][U]["counts"]["reader_calls"]["exact"] == 3 and
        r["units"][U]["counts"]["reader_completed_records"] == 3, "no E slot cost caching"))

    a, b = phase(0), phase(1,unit="hia_local:20261223102")
    a.update(rss_basis="TREE_PEAK_UPPER_BOUND",rss_bytes=2147483648)
    b.update(rss_basis="TREE_PEAK_UPPER_BOUND",rss_bytes=2147483649)
    trial("28_upper_memory_bound_has_one_sided_meaning", [a,b], lambda r: require(
        r["units"][U]["budget_status"]["rss"].startswith("WITHIN_") and
        r["units"]["hia_local:20261223102"]["budget_status"]["rss"] == "INCOMPLETE" and
        not r["units"][U]["recorded_costs_complete"], "upper bound is not an exact peak or lower bound"))

    shared.update(status="UNKNOWN",finished_ns=None,observed_through_ns=11,cpu_ns=5,bytes_written=9)
    trial("29_unfinished_shared_work_not_free_or_exact", [shared], lambda r: require(
        r["scientific_totals_recorded_once"]["active_ns"] is None and
        r["scientific_totals_recorded_once"]["active_ns_known_lower_bound"] == 11 and
        r["shared_allocated_per_unit"]["cpu_ns_complete_tree"] is None and
        r["shared_allocated_per_unit"]["bytes_written"] is None, "shared unknown future cost"))
    p = phase(0); p.update(cpu_ns=123,cpu_coverage="UNKNOWN")
    trial("30_unidentified_CPU_cannot_be_known_lower_bound", [p], rejection="unidentified CPU")

    records = [phase(i,unit=u,stage="initial_load",generation=0) for i,u in enumerate(TEST_UNITS)]
    eng = phase(99,duration=100)
    eng.update(unit=None,category="engineering",stage="qualification",learning_generation=None,
               retained_unit_output_bytes=None,status="UNKNOWN",finished_ns=None)
    trial("31_scientific_completeness_does_not_claim_engineering", records+[eng], lambda r: require(
        r["all_recorded_scientific_costs_complete"] and "all_recorded_costs_complete" not in r and
        r["engineering_cost_separate"]["active_ns"] is None, "explicit completeness scope"))
    return passed
