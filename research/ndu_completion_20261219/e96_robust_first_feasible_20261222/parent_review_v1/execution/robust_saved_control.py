"""Independent fixed-slot schedule, ten retained rejects and at most fourteen new trials."""
from e96_saved_control import SEEDS, UNIT, CE_CAPACITY, TRIAL_FILES, candidate_plan
from robust_decision import combine


def expected_files(trials):
    from e96_saved_control import expected_files as old_files
    return old_files(trials) | {"CLOSED_ORIGIN_ADMISSION.json", "HISTORY_RESULT.json"} | {
        str(t["seed"])+"/k"+str(t["k"])+"/ROBUST_DECISION.json" for t in trials}


def check_control(boot, inner, result, frozen, helper, visit, retained):
    trials, tables = result["trials"], frozen["candidates"]
    boot.need(type(trials) is list and len(trials) <= 14 and len(retained) == 10,
              "bounded_new_trial_list_and_closed_history")
    selected, slots, events, reservations, reused = {}, {}, [], [], []
    events.append(dict(event="search_admitted", schema="hepta.e96.robust-first-feasible.search-event.v1",
        maximum_trials=14, retained_trials=10, original_slot_count=24, maximum_new_reverse_calls=0,
        upstream_reverse_API_calls=9216, seed_order=list(SEEDS), k_order=list(range(8)),
        schedule="k-major_then_seed_ascending"))
    position = 0
    for k in range(8):
        for seed in SEEDS:
            key, label, proposed = (seed, k), str(seed), tables[str(seed)][k]
            row = dict(seed=seed, k=k, state="planned", qualified=proposed["qualified"],
                word_reference_status=proposed["status"], physical_attempted=False, decision=None,
                retained_evidence_consumed=False, robust_decision=None, source_kind=None,
                actual_physical_work_this_run=False)
            slots[key] = row
            if label in selected:
                row["state"] = "not_run_after_first_accept"
                continue
            if not proposed["qualified"]:
                row["state"] = proposed["status"]
                continue
            if key in retained:
                old = retained[key]
                joined = combine(old["decision"], old["certificate"])
                boot.need(joined["accepted"] is False and joined["disposition"] == "rejected",
                          "closed_old_slot_rejected_under_new_nine_gates")
                row.update(state="retained_rejected", decision=old["decision"], robust_decision=joined,
                    retained_evidence_consumed=True, source_kind="closed_previous_run", source=old["source"])
                reused.append(dict(seed=seed, k=k))
                continue
            boot.need(position < len(trials), "no_lost_new_slot_before_first_robust_acceptance")
            trial = trials[position]
            boot.need(trial["seed"] == seed and trial["k"] == k and trial["complete"] is True
                and trial["baseline_reuse_kind"] == "hit" and trial["baseline_origin_k"] == 0,
                "fixed_order_never_replayed_slot_with_external_origin")
            reserved = {phase: dict(values) for phase, values in UNIT.items()}
            reserved["endpoint"] = {n: v//2 for n, v in reserved["endpoint"].items()}
            reservation = dict(index=position, seed=seed, k=k, complete=False, reserved=reserved,
                CE_capacity=CE_CAPACITY, CE_evaluated=None, baseline_reuse=True, cached_baseline_rows=None)
            prefix = str(seed)+"/k"+str(k)+"/"
            boot.need(helper.read_json(inner/(prefix+"RESERVATION.json")) == reservation,
                      "current_actual_work_reserved_before_launch")
            reservations.append(dict(reservation, complete=True,
                CE_evaluated=trial["summary"]["CE_evaluation_status"] == "evaluated", cached_baseline_rows=512))
            events.append(dict(event="trial_reserved_before_physical_work", reservation=reservation,
                qualified=proposed["qualified"], candidate_bias_sha256=dict(
                    old64=proposed["old_candidate_bias_sha256"], new32=proposed["new_candidate_bias_sha256"])))
            joined = combine(trial["decision"], trial["summary"]["robust_fixed_epsilon"])
            row.update(state=joined["disposition"], physical_attempted=True, decision=trial["decision"],
                robust_decision=joined, source_kind="new_owned_trial", actual_physical_work_this_run=True)
            if joined["accepted"]:
                selected[label] = k
            events.append(dict(event="trial_closed_and_selected_or_rejected", seed=seed, k=k,
                               decision=joined, selected={int(s): v for s, v in selected.items()}))
            position += 1
    boot.need(position == len(trials) and len(reused) == 10
              and {(v["seed"], v["k"]) for v in reused} == set(retained), "complete_original24_disposition")
    seeds = {}
    for seed in SEEDS:
        label = str(seed)
        rows = [slots[(seed, k)] for k in range(8)]
        unresolved = any(r["state"] in ("robust_unresolved", "word_reference_bounds_unresolved") for r in rows)
        status = "accepted" if label in selected else (
            "no_certified_slot_with_unresolved" if unresolved else "all_finite_slots_rejected")
        seeds[label] = dict(status=status, selected_k=selected.get(label),
            accepted_for_retained_training_domain=label in selected, selection_provisional=False,
            started=any(r["physical_attempted"] for r in rows), slots=rows,
            real_holdout_qualified=False, production_adopted=False)
    wanted = dict(schema="hepta.e96.robust-first-feasible.search.v1", complete=True, failed=None,
        active=None, cursor=24, order=[dict(seed=s, k=k) for k in range(8) for s in SEEDS], seeds=seeds,
        started_seeds=sorted({t["seed"] for t in trials}), physical_attempts=len(trials),
        completed_trials=len(trials), retained_trials=10, retained_order=reused,
        maximum_new_trials=14, maximum_historical_trials=10, old_five_gate_decisions_changed=False,
        real_holdout_qualified=False, production_adopted=False)
    boot.need(helper.read_json(inner/"SEARCH_RESULT.json") == result["search"] == wanted
        and result["endpoint_summaries"] == seeds and result["actual_work"]["reservations"] == reservations
        and result["actual_work"]["active_reservation"] is None, "independent_first_nine_gate_selection")
    def event(index, row):
        expected = events[index]
        if "selected" in expected:
            expected = dict(expected, selected={str(s): k for s, k in expected["selected"].items()})
        boot.need(row == expected, "complete_new_control_event_sequence")
    visit("SEARCH_EVENTS.jsonl.gz", len(events), event)
    return {s: v["accepted_for_retained_training_domain"] for s, v in seeds.items()}
