"""Saved finite schedule, candidate identities and pre-admission records; no physical evaluation."""
SEEDS = (7103, 8207, 9301)
UNIT = {"reference": dict(attempts=0, dense=0, macs=0, reverse=0, nodes=0),
        "witness": dict(attempts=10, dense=82, macs=111872, reverse=0, nodes=34),
        "endpoint": dict(attempts=1024, dense=393216, macs=661946368, reverse=0, nodes=144384)}
CE_CAPACITY = dict(pair_rows=512, endpoint_CE_calls=1024, exp_keys=327680, staged_payload_bytes=13107200)
CHEAP = {"mean_quality_nondecrease", "mean_pixel_error_nonincrease", "mean_path_MAC_nonincrease"}
EXPENSIVE = {"root_net_CE_strict_increase", "actual_reference_Armijo_quarter"}
TRIAL_FILES = ("RESERVATION.json", "PROPOSAL.json", "CANDIDATE_BIAS.npz", "SUMMARY.json",
               "MODEL_ROLES.json", "WITNESSES_TRACE.jsonl.gz", "WITNESSES_COMPLETE.json",
               "DECISION.json", "TRIAL_RESULT.json")


def candidate_plan(boot, root, helper, exact, observation):
    from e96_endpoint_inputs import load_tables
    tables,sources,models=load_tables(root,boot.checkpoint,observation)
    return dict(schema="hepta.e96.fixed-robust-word-candidates.v1",
        candidates={str(seed):tables[seed] for seed in SEEDS},source_bindings=sources,
        model_bindings=models,reference_method="saved_numeric_direction_exact_actual_word_rows",
        parameter_dimension=96,radius="1/16",box_norm="infinity",mean_path_MAC_hard_constraint=True,
        k=list(range(8)),schedule="k-major_then_seed_ascending",
        new_model_evaluations_here=0,new_gradient_calls=0)


def expected_files(trials):
    expected = {"START.json", "DRIVER_RESULT.json", "MANIFEST.json", "RESULT.json",
                "INPUT_ORDER.json", "CANDIDATE_PLAN.json", "SEARCH_EVENTS.jsonl.gz", "SEARCH_RESULT.json",
                "DIRECTION_ADMISSION_PLAN.json", "DIRECTION_ADMISSION_RESULT.json"}
    for trial in trials:
        prefix = str(trial["seed"]) + "/k" + str(trial["k"]) + "/"
        expected.update(prefix + name for name in TRIAL_FILES)
        for start in range(0, 512, 32):
            expected.update(prefix + kind + "_" + str(start).zfill(3) + extension
                            for kind, extension in (("TRACE", ".jsonl.gz"), ("ARRAYS", ".npz")))
            if trial["summary"]["CE_evaluation_status"] == "evaluated":
                expected.add(prefix + "CE_TRACE_" + str(start).zfill(3) + ".jsonl.gz")
    return expected


def check_control(boot, inner, result, frozen, helper, visit):
    trials, tables = result["trials"], frozen["candidates"]
    boot.need(type(trials) is list and len(trials) <= 24, "finite_actual_trial_list")
    selected, slots, events, reservations = {}, {}, [], []
    events.append(dict(event="search_admitted", schema="hepta.root-law-bias.search-event.v1",
        maximum_trials=24, maximum_new_reverse_calls=0, upstream_reverse_API_calls=9216,
        seed_order=list(SEEDS), k_order=list(range(8)), schedule="k-major_then_seed_ascending"))
    position, origin_k = 0, {}
    for k in range(8):
        for seed in SEEDS:
            label = str(seed)
            proposed = tables[label][k]
            row = dict(seed=seed, k=k, state="planned", qualified=proposed["qualified"],
                       word_reference_status=proposed["status"],physical_attempted=False, decision=None)
            slots[(seed, k)] = row
            if label in selected:
                row["state"] = "not_run_after_first_accept"
                continue
            if not proposed["qualified"]:
                row["state"] = proposed["status"]
                continue
            boot.need(position < len(trials), "no_unresolved_trial_in_complete_search")
            trial = trials[position]
            boot.need(trial["seed"] == seed and trial["k"] == k and trial["complete"] is True,
                      "step_major_first_acceptance_trial_order")
            hit=seed in origin_k
            if not hit:
                origin_k[seed]=k
            reserved={phase:dict(values) for phase,values in UNIT.items()}
            if hit:
                reserved["endpoint"]={key:value//2 for key,value in UNIT["endpoint"].items()}
            boot.need(trial["baseline_reuse_kind"]==("hit" if hit else "origin")
                      and trial["baseline_origin_k"]==origin_k[seed],"same_fixed_origin_in_trial_schedule")
            reservation = dict(index=position, seed=seed, k=k, complete=False, reserved=reserved,
                               CE_capacity=CE_CAPACITY, CE_evaluated=None,
                               baseline_reuse=hit,cached_baseline_rows=None)
            prefix = str(seed) + "/k" + str(k) + "/"
            boot.need(helper.read_json(inner / (prefix + "RESERVATION.json")) == reservation,
                      "durable_reservation_before_physical_trial")
            events.append(dict(event="trial_reserved_before_physical_work", reservation=reservation,
                qualified=proposed["qualified"], candidate_bias_sha256=dict(old64=proposed["old_candidate_bias_sha256"],new32=proposed["new_candidate_bias_sha256"])))
            reservations.append(dict(reservation, complete=True,
                                     CE_evaluated=trial["summary"]["CE_evaluation_status"] == "evaluated",
                                     cached_baseline_rows=512*int(hit)))
            decision = trial["decision"]
            checks = decision["checks"]
            boot.need(set(checks) == CHEAP | EXPENSIVE and type(decision["accepted"]) is bool
                      and all(type(checks[key]) is bool for key in CHEAP), "saved_mean_gate_types")
            if all(checks[key] for key in CHEAP):
                boot.need(all(type(value) is bool for value in checks.values())
                          and decision["accepted"] is all(checks.values())
                          and decision["disposition"] == ("accepted" if decision["accepted"] else "evaluated_rejected"),
                          "fully_evaluated_saved_trial_disposition")
            else:
                boot.need(all(checks[key] is None for key in EXPENSIVE)
                          and decision["accepted"] is False and decision["disposition"] == "cheap_rejected",
                          "intentional_short_circuit_not_technical_failure")
            row.update(state=decision["disposition"], physical_attempted=True, decision=decision)
            if decision["accepted"]:
                selected[label] = k
            events.append(dict(event="trial_closed_and_selected_or_rejected", seed=seed, k=k,
                               decision=decision, selected=dict(selected)))
            position += 1
    boot.need(position == len(trials), "no_extra_trials_after_first_acceptance")
    seeds = {}
    for seed in SEEDS:
        label = str(seed)
        rows=[slots[(seed,k)] for k in range(8)]
        started=any(r["physical_attempted"] for r in rows)
        unknown=[r["k"] for r in rows if r["word_reference_status"]=="word_reference_bounds_unresolved"]
        status=("accepted" if label in selected else "not_accepted_with_word_reference_unresolved"
                if unknown else "all_attempted_endpoints_rejected" if started else "all_word_slots_rejected")
        seeds[label] = dict(status=status,
            selected_k=selected.get(label), accepted_for_retained_training_domain=label in selected,
            selection_provisional=False,started=started,
            word_reference_qualified_slots=[r["k"] for r in rows if r["qualified"]],
            word_reference_unresolved_slots=unknown,slots=rows,
            real_holdout_qualified=False, production_adopted=False)
    wanted = dict(complete=True, failed=None, active=None, cursor=24,
        order=[dict(seed=seed, k=k) for k in range(8) for seed in SEEDS], seeds=seeds,
        started_seeds=sorted({t["seed"] for t in trials}),
        physical_attempts=len(trials), completed_trials=len(trials),
        real_holdout_qualified=False, production_adopted=False)
    boot.need(helper.read_json(inner / "SEARCH_RESULT.json") == result["search"] == wanted
              and result["endpoint_summaries"] == seeds
              and result["actual_work"]["reservations"] == reservations
              and result["actual_work"]["active_reservation"] is None,
              "independent_complete_search_and_closed_reservations")

    def event(index, row):
        boot.need(row == events[index], "exact_persisted_search_event_order")
    visit("SEARCH_EVENTS.jsonl.gz", len(events), event)
    return {label: value["accepted_for_retained_training_domain"] for label, value in seeds.items()}
