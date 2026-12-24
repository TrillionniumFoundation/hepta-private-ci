"""Read original V4 metadata only; no scientific imports, scoring or model calls."""
from collections import Counter
import re
import phase_observations_v2 as phases
from collection_index_v2 import Lines

ARMS = ("frozen", "hia_local", "reverse_mode", "box_lsq", "two_sided",
        "last_row", "shuffled_credit")
SEEDS = tuple(range(20261223101, 20261223109))
MAX_NS = 1_200_000_000_000


def release_view(study, read):
    events = read(study / "CHAIN_EVENTS.json", optional=True) or []
    release = read(study / "E_RELEASE.json", optional=True)
    event = read(study / "E_RELEASE_EVENT.json", optional=True)
    prefix = events[:112]
    identities = {(x.get("arm"), x.get("seed"), x.get("generation")) for x in prefix}
    expected = {(a, s, g) for a in ARMS for s in SEEDS for g in (1, 2)}
    ok = (len(prefix) == 112 and identities == expected
          and all(x.get("kind") == "GENERATION_CLOSED" and x.get("ordinal") == i
                  for i, x in enumerate(prefix))
          and release is not None and event is not None
          and release.get("closed_units") == 56 and release.get("closed_generations") == 112
          and event.get("kind") == "E_RELEASED" and event.get("ordinal") == 112
          and len(events) > 112 and events[112] == event
          and sum(x.get("kind") == "E_RELEASED" for x in events) == 1)
    return {"events": events, "release": release, "event": event,
            "structural_release_observed": ok,
            "does_not_reauthorize_E": True}


def e_member(relative):
    parts = relative.split("/")
    return (len(parts) > 2 and parts[0] == "units"
            and (any(re.search(r"\.e[012]\.", p) for p in parts[2:])
                 or parts[-1].startswith(("E_SLOT_", "E_ORIGINAL_"))))


def summary(study, index, h, out):
    read = index.read
    problems = []
    issue_count = 0
    issues = Lines(out / "SUMMARY_ISSUES.jsonl", 16 * 1024**2)
    def check(ok, message):
        nonlocal issue_count
        if not ok:
            issue_count += 1
            issues.append({"ordinal": issue_count, "message": message})
            if len(problems) < 128:
                problems.append(message)
    def get(name):
        return read(study / name, optional=True)
    release = release_view(study, read)
    events = release["events"]
    scientific, terminal, gross = (get(x) for x in (
        "SCIENTIFIC_RESULT.json", "CONTROLLER_TERMINAL.json", "GROSS_AND_SHARED_COST.json"))
    overhead, start, accounting = (get(x) for x in (
        "MEASUREMENT_OVERHEAD.json", "B1_ORIGINAL_START.json", "ACCOUNTING_SCOPE_B1.json"))
    generation_events = [x for x in events if x.get("kind") == "GENERATION_CLOSED"]
    e_events = [x for x in events if x.get("kind") == "E_RECORDED"]
    check(all(x.get("ordinal") == i for i, x in enumerate(events)), "event ordinal sequence")
    generation_ids = [(x.get("arm"), x.get("seed"), x.get("generation")) for x in generation_events]
    check(len(set(generation_ids)) == len(generation_ids), "duplicate generation event")
    expected_ids = {(a, s, g) for a in ARMS for s in SEEDS for g in (1, 2)}
    check(set(generation_ids) <= expected_ids, "unregistered arm/seed/generation")
    all_closed = set(generation_ids) == expected_ids
    original_records = set()
    retained = {}
    retained_e_slots = 0
    for ai, arm in enumerate(ARMS):
        for si, seed in enumerate(SEEDS):
            unit = f"units/a{ai}.s{si}"
            previous = None
            for g in (1, 2):
                rec = get(f"{unit}/GENERATION_{g}_RECORD.json")
                evt = get(f"{unit}/GENERATION_{g}_EVENT.json")
                key = (arm, seed, g)
                if rec is not None:
                    original_records.add(key)
                if evt is not None:
                    found = [x for x in generation_events if
                             (x.get("arm"), x.get("seed"), x.get("generation")) == key]
                    check(len(found) == 1 and found[0] == evt, f"retained event differs: {unit}/g{g}")
                if rec is not None and evt is not None:
                    check(rec["outcome"] == evt["outcome"] and rec["parent"] == evt["parent"]
                          and rec["candidate"] == evt["candidate"], f"record/event binding: {unit}/g{g}")
                    if g == 2 and previous is not None:
                        check(rec["parent"] == previous["retained"], f"gen2 actual parent: {unit}")
                    if rec["outcome"] == "ACCEPT":
                        check(rec.get("next_use") is not None and evt["retained"] == rec["candidate"],
                              f"accepted candidate/next-use: {unit}/g{g}")
                    previous = evt
                elif rec is not None or evt is not None:
                    check(False, f"partial retained generation closure: {unit}/g{g}")
            state = get(f"{unit}/RETAINED_STATES.json")
            if state is not None:
                retained[(arm, seed)] = state
                check(len(state.get("states", [])) == 3, f"three retained heads: {unit}")
                for g in (1, 2):
                    found = [x for x in generation_events if
                             (x.get("arm"), x.get("seed"), x.get("generation")) == (arm, seed, g)]
                    if len(found) == 1 and len(state.get("states", [])) == 3:
                        check(state["states"][g]["canonical_head"] == found[0]["retained"],
                              f"retained selected head: {unit}/g{g}")
            if release["structural_release_observed"]:
                all_slots = get(f"{unit}/E_ORIGINAL_SLOTS.json")
                for slot in (0, 1, 2):
                    saved = get(f"{unit}/E_SLOT_{slot}.json")
                    matches = [x for x in e_events if
                               (x.get("arm"), x.get("seed"), x.get("slot")) == (arm, seed, slot)]
                    if saved is not None:
                        retained_e_slots += 1
                        check(len(matches) == 1 and matches[0] == saved["event"],
                              f"original E slot event: {unit}/{slot}")
                        if state and len(state.get("states", [])) == 3:
                            check(saved["head"] == state["states"][slot]["canonical_head"],
                                  f"original retained E head: {unit}/{slot}")
                if all_slots is not None:
                    check(len(all_slots.get("slots", [])) == 3, "original three E pins: " + unit)
    # These are link checks on original projections, not a second numeric gate.
    if release["structural_release_observed"]:
        check(all_closed, "E release before all original generation events")
        check(len(e_events) <= 168, "too many E events")
        e_ids = [(x.get("arm"), x.get("seed"), x.get("slot")) for x in e_events]
        check(len(e_ids) == len(set(e_ids)), "duplicate original E slot")
        check(all(x.get("ordinal", -1) > 112 for x in e_events), "E event chronology")
    elif e_events:
        check(False, "E events exist without a complete original release sequence")
    phase = phases.summarize(study, index, check, out)
    bounds, raw_counts = phase["bounds"], phase["raw_counts"]
    science_cost = {"known_observed_scientific_prefix_ns": None, "exact_complete_scientific_ns": None,
                    "whole_cgroup_cpu_ns": None, "physical_write_bytes": None,
                    "historical_total_active_ns": None, "interval_partition_matches": None}
    if gross is not None:
        rows = gross["unit_envelopes"]
        expected_clock = None if start is None else start["original_before"]["clock_id"]
        unit_sum, intervals, lower_bound = {}, [], False
        for row in rows:
            if "gross_active_ns" in row:
                elapsed = row["gross_active_ns"]
                before, after = row["original_before"], row["actual_after_end_write"]
                check(expected_clock is not None and before["clock_id"] == after["clock_id"] == expected_clock,
                      "same original envelope clock")
                intervals.append((before["clock"]["monotonic_ns"], after["clock"]["monotonic_ns"]))
                check(elapsed == intervals[-1][1] - intervals[-1][0], "envelope delta")
                lower_bound |= row.get("status") != "KNOWN_RETURN"
            else:
                elapsed = row["gross_active_ns_known_lower_bound"]
                lower_bound = True
                # FAILURE has the original BEGIN pin; no guessed start replaces it.
                check(expected_clock is not None and row["actual_after"]["clock_id"] == expected_clock,
                      "same original failed envelope clock")
                end = row["actual_after"]["clock"]["monotonic_ns"]
                intervals.append((end - elapsed, end))
            unit_sum[row["unit"]] = unit_sum.get(row["unit"], 0) + elapsed
        prior = gross["prior_shared_costs"]
        check(expected_clock is not None and prior["original_before"]["clock_id"] ==
              prior["actual_after"]["clock_id"] == expected_clock, "same original setup clock")
        intervals.append((prior["original_before"]["monotonic_ns"],
                          prior["actual_after"]["clock"]["monotonic_ns"]))
        shared = prior["active_ns"]
        for row in gross["shared_measurement_intervals"]:
            check(row["before"]["clock_id"] == row["after"]["clock_id"] == expected_clock,
                  "same original shared clock")
            a, b = row["before"]["clock"]["monotonic_ns"], row["after"]["clock"]["monotonic_ns"]
            check(row["actual_wall_ns"] == b - a, "shared interval delta")
            intervals.append((a, b))
            shared += row["actual_wall_ns"]
        check(shared == gross["total_shared_science_ns"], "shared sum")
        check(set(unit_sum) == set(gross["all_unit_budgets"]), "unit budget coverage")
        for key, row in gross["all_unit_budgets"].items():
            lhs = 56 * unit_sum[key] + shared
            check(row["unit_gross_ns"] == unit_sum[key] and row["shared_science_ns"] == shared
                  and row["integer_budget_lhs"] == lhs and row["integer_budget_rhs"] == 56 * MAX_NS
                  and row["within"] == (lhs <= 56 * MAX_NS), "allocated original budget: " + key)
        ordered = sorted(intervals)
        contiguous = bool(ordered) and all(a <= b for a, b in ordered) and all(
            ordered[i-1][1] == ordered[i][0] for i in range(1, len(ordered)))
        prefix = sum(unit_sum.values()) + shared
        check(not contiguous or prefix == ordered[-1][1] - ordered[0][0], "non-overlap science sum")
        if terminal and start:
            origin = start["original_before"]
            check(ordered[0][0] == origin["monotonic_ns"], "original prospective origin")
            measured = terminal["measured_metadata_elapsed_ns"]
            check(contiguous and prefix + measured ==
                  terminal["observed_through_monotonic_ns"] - origin["monotonic_ns"],
                  "scientific plus measured metadata prefix")
        science_cost.update(
            known_observed_scientific_prefix_ns=prefix,
            exact_complete_scientific_ns=prefix if contiguous and not lower_bound else None,
            interval_partition_matches=contiguous, known_unit_gross_ns=unit_sum,
            known_shared_science_ns=shared, envelope_count=len(rows),
            unknown_envelope_present=lower_bound,
            measured_metadata_elapsed_ns=None if not terminal else terminal["measured_metadata_elapsed_ns"],
            measurement_short_prefix_ns=None if not overhead else overhead["wall_ns"],
            final_terminal_write_unobserved=True)
        if start and gross["shared_measurement_intervals"]:
            first_cpu = start["original_before"]["cpu_usage_ns"]
            last_cpu = gross["shared_measurement_intervals"][-1]["after"]["cpu_usage_ns"]
            check(last_cpu >= first_cpu, "original cgroup CPU counter order")
            science_cost["whole_cgroup_cpu_observed_prefix_ns"] = last_cpu - first_cpu
            science_cost["whole_cgroup_cpu_ns"] = (
                last_cpu - first_cpu if contiguous and not lower_bound else None)
    structural = None if scientific is None else scientific.get("structural_report")
    h_success = (h.get("state") == "succeeded" and h.get("exit_code") == 0
                 and h.get("output_complete") is True and h.get("output_durable") is True
                 and h.get("cancelled") is False and h.get("timed_out") is False)
    cost_units = {} if scientific is None else scientific.get("cost_report", {}).get("units", {})
    reported_cost_gate = (len(cost_units) == 56 and all(
        not row["unresolved_phases"] and all(v != "VIOLATION" for v in row["budget_status"].values())
        for row in cost_units.values()))
    complete = (phase["root_cost_file_present"] and h_success and reported_cost_gate and issue_count == 0 and scientific is not None and terminal is not None
                and scientific.get("status") == "RECORDED_PENDING_GROSS_BUDGET_AND_OUTER_TERMINAL"
                and terminal.get("status") == "RETURNED_COMPLETE_PENDING_H_TERMINAL"
                and terminal.get("gross_plus_shared_science_budget_within") is True
                and structural is not None and structural.get("closed_generations") == 112
                and structural.get("complete_E_units") == 56 and structural.get("unresolved_units") == 0
                and gross is not None and len(gross["unit_envelopes"]) == 120
                and science_cost["interval_partition_matches"] is True
                and not science_cost["unknown_envelope_present"]
                and all_closed and len(original_records) == 112 and len(retained) == 56
                and retained_e_slots == 168 and len(events) == 281 and len(e_events) == 168
                and release["structural_release_observed"]
                and all(v["exact"] is not None for v in bounds.values()))
    issue_pin = issues.finish()
    return {
        "schema": "hepta.research.b2-v4-original-result-observation.v2",
        "status": "ORIGINAL_COMPLETE_GATES_OBSERVED_PENDING_RAW_REVIEW" if complete else
                  "ORIGINAL_INCOMPLETE_OR_FAILURE",
        "external_h_original": h, "original_controller_status": None if not terminal else terminal["status"],
        "original_scientific_status": None if not scientific else scientific["status"],
        "fixed_denominators": {"units": 56, "seeds_per_arm": 8, "generations": 112},
        "generation_closures": len(generation_events),
        "outcomes": dict(Counter(x["outcome"] for x in generation_events)),
        "original_release_structure_observed": release["structural_release_observed"],
        "E_RELEASE_file_present": release["release"] is not None,
        "E_RELEASE_EVENT_file_present": release["event"] is not None,
        "reported_phase_cost_gate": reported_cost_gate,
        "E_slot_events": len(e_events), "retained_E_slot_files": retained_e_slots,
        "event_count": len(events),
        "retained_three_state_files": len(retained), "source_path_count": phase["study_file_count"],
        "phase_BEGIN_count": phase["phase_BEGIN_count"], "phase_COST_count": phase["phase_COST_count"],
        "original_phase_statuses": phase["phase_statuses"],
        "phase_count_observations": phase["phase_count_observations"],
        "counts_from_original_phase_reservations": bounds,
        "count_interval_scope": "retained original phase BEGIN/COST rows only; missing overall coverage is not zero",
        "whole_run_exact_counts_claimed": complete,
        "raw_file_count_crosschecks_not_added_to_cost_counts": raw_counts,
        "cost_scope": science_cost, "original_accounting_scope": accounting,
        "original_structural_report_without_recomputing_metrics": structural,
        "metadata_consistency_issue_count": issue_count,
        "metadata_consistency_issues_first_128": problems, "all_metadata_issues": issue_pin,
        "claims": {"new_reader_or_native_calls": 0, "new_numeric_qualification": False,
                   "new_scoring_or_selection": False, "E_dataset_opened": False,
                   "runtime_provenance_reverified_by_this_collector": False,
                   "production_adoption_or_RSI_verified": False,
                   "seven_fixed_methods_are_not_seven_cell_types": True},
        "nested_not_additive": [
            "phase/A2/native wall and CPU are within gross; do not add them again",
            "whole_unit_gross_active_ns is cumulative; sum only original envelope increments",
            "MEASUREMENT_OVERHEAD.wall_ns is within controller measured_metadata_elapsed_ns",
            "retained logical bytes and RSS are stocks/peaks, not cumulative writes",
            "historical unknown and the final terminal write remain unknown"]
    }
