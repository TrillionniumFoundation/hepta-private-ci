"""Saved finite schedule, candidate identities and pre-admission records; no physical evaluation."""
SEEDS = (7103, 8207, 9301)
UNIT = {"reference": dict(attempts=0, dense=0, macs=0, reverse=0, nodes=0),
        "witness": dict(attempts=10, dense=82, macs=111872, reverse=0, nodes=34),
        "endpoint": dict(attempts=1024, dense=393216, macs=661946368, reverse=0, nodes=144384)}
TRIAL_FILES = ("RESERVATION.json", "PROPOSAL.json", "CANDIDATE_BIAS.npz", "SUMMARY.json",
               "MODEL_ROLES.json", "WITNESSES_TRACE.jsonl.gz", "WITNESSES_COMPLETE.json",
               "DECISION.json", "TRIAL_RESULT.json")


def candidate_plan(boot, root, helper, exact):
    index = helper.read_json(root / "fixed_directions/INDEX.json")
    expected = {"fixed_directions/" + kind + "_" + str(seed) + ".json"
                for kind in ("CERTIFICATE", "CANDIDATES") for seed in SEEDS}
    boot.need(index["schema"] == "hepta.root-law-bias.backtrack-input-index.v1"
              and index["no_new_model_or_LP_execution"] is True and set(index["files"]) == expected,
              "fixed_saved_direction_inventory")
    identity, tables = {}, {}
    for seed in SEEDS:
        docs = []
        for kind in ("CERTIFICATE", "CANDIDATES"):
            name = "fixed_directions/" + kind + "_" + str(seed) + ".json"
            observed = boot.identity(root / name)
            boot.need(observed == index["files"][name] and observed["bytes"] <= 65536,
                      "bounded_frozen_direction_document")
            identity[name] = observed
            docs.append(helper.read_json(root / name))
        certificate, saved = docs
        boot.need(certificate["seed"] == seed and saved["seed"] == seed
                  and saved["schema"] == "hepta.interior-guard-patch.candidates.v1"
                  and saved["same_original_bias"] is True
                  and saved["certificate"] == "CERTIFICATE_" + str(seed) + ".json"
                  and len(saved["checks"]) == 8, "complete_predeclared_candidate_table")
        admitted = exact.admit(certificate)
        tables[str(seed)] = []
        for k in range(8):
            proposed = exact.candidate(admitted, k)
            exact.match_saved(proposed, saved["checks"][k])
            tables[str(seed)].append(proposed)
    sources = dict(files=identity, original_lp_source=index["original_lp_source"],
        interior_result_source=index["interior_result_source"], original_proposals=index["original_proposals"],
        reused_reverse_API_calls=4608, new_reverse_API_calls=0, actual_endpoint_evaluations_here=0,
        no_USPS_result_selection=True)
    return dict(schema="hepta.root-law-bias.fixed-candidates.v1", candidates=tables, source_bindings=sources,
        beta="1/1048576", k=list(range(8)), schedule="k-major_then_seed_ascending",
        new_model_evaluations_here=0, new_gradient_calls=0)


def expected_files(trials):
    expected = {"START.json", "DRIVER_RESULT.json", "MANIFEST.json", "RESULT.json",
                "INPUT_ORDER.json", "CANDIDATE_PLAN.json", "SEARCH_EVENTS.jsonl.gz", "SEARCH_RESULT.json"}
    for trial in trials:
        prefix = str(trial["seed"]) + "/k" + str(trial["k"]) + "/"
        expected.update(prefix + name for name in TRIAL_FILES)
        for start in range(0, 512, 32):
            expected.update(prefix + kind + "_" + str(start).zfill(3) + extension
                            for kind, extension in (("TRACE", ".jsonl.gz"), ("ARRAYS", ".npz")))
    return expected


def check_control(boot, inner, result, frozen, helper, visit):
    trials, tables = result["trials"], frozen["candidates"]
    boot.need(type(trials) is list and len(trials) <= 24, "finite_actual_trial_list")
    selected, slots, events, reservations = {}, {}, [], []
    events.append(dict(event="search_admitted", schema="hepta.root-law-bias.search-event.v1",
        maximum_trials=24, maximum_new_reverse_calls=0, upstream_reverse_API_calls=4608,
        seed_order=list(SEEDS), k_order=list(range(8)), schedule="k-major_then_seed_ascending"))
    position = 0
    for k in range(8):
        for seed in SEEDS:
            label = str(seed)
            proposed = tables[label][k]
            row = dict(seed=seed, k=k, state="planned", qualified=proposed["qualified"],
                       physical_attempted=False, decision=None)
            slots[(seed, k)] = row
            if label in selected:
                row["state"] = "not_run_after_acceptance"
                continue
            if not proposed["qualified"]:
                row["state"] = "qualification_rejected"
                continue
            boot.need(position < len(trials), "no_unresolved_trial_in_complete_search")
            trial = trials[position]
            boot.need(trial["seed"] == seed and trial["k"] == k and trial["complete"] is True,
                      "step_major_first_acceptance_trial_order")
            reservation = dict(index=position, seed=seed, k=k, complete=False, reserved=UNIT)
            prefix = str(seed) + "/k" + str(k) + "/"
            boot.need(helper.read_json(inner / (prefix + "RESERVATION.json")) == reservation,
                      "durable_reservation_before_physical_trial")
            events.append(dict(event="trial_reserved_before_physical_work", reservation=reservation,
                qualified=proposed["qualified"], candidate_bias_sha256=proposed["candidate_bias_sha256"]))
            reservations.append(dict(reservation, complete=True))
            decision = trial["decision"]
            boot.need(type(decision["accepted"]) is bool and decision["accepted"] is all(decision["checks"].values()),
                      "boolean_saved_trial_disposition")
            row.update(state="accepted" if decision["accepted"] else "evaluated_rejected",
                       physical_attempted=True, decision=decision)
            if decision["accepted"]:
                selected[label] = k
            events.append(dict(event="trial_closed_and_selected_or_rejected", seed=seed, k=k,
                               decision=decision, selected=dict(selected)))
            position += 1
    boot.need(position == len(trials), "no_extra_trials_after_first_acceptance")
    seeds = {}
    for seed in SEEDS:
        label = str(seed)
        seeds[label] = dict(status="accepted" if label in selected else "all_rejected",
            selected_k=selected.get(label), accepted_for_retained_training_domain=label in selected,
            selection_provisional=False, slots=[slots[(seed, k)] for k in range(8)],
            real_holdout_qualified=False, production_adopted=False)
    wanted = dict(complete=True, failed=None, active=None, cursor=24,
        order=[dict(seed=seed, k=k) for k in range(8) for seed in SEEDS], seeds=seeds,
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
