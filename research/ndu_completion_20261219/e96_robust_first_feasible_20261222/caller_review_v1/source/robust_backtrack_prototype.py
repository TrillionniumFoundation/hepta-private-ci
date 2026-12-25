"""Finite training-domain trials from one baseline; original caps and complete evidence remain."""
from pathlib import Path
import time
import torch
from e96_endpoint_inputs import load_tables, PLAN as ADMISSION_PLAN
from backtrack_math import SEEDS, need
from e96_backtrack_runtime import run_trial
from closed_origin import ClosedOrigin
from closed_history import History
from robust_decision import combine
from robust_search import Search
from robust_work import Work
from endpoint_pass import failure
from interval_math import COUNTS
from pinned_inputs import model_identity, public_rows
from prototype import identity, phase, teachers
from weight_inputs import admitted_model, inputs_snapshot


def history_report(history, loaded):
    if history is None:
        return dict(complete=False, source_admitted=False, IO=None)
    if loaded:
        return history.report()
    reads = getattr(history, "reads", None)
    return dict(complete=False, source_admitted=False,
                IO=None if reads is None else reads.report(),
                scope="Partial constructor retained by caller before any IO; no admitted old result.")


def execute(bindings, output, checkpoint, environment):
    wall, cpu = time.perf_counter_ns(), time.process_time_ns()
    work, reads, windows, trials = Work(checkpoint), [], [], []
    models, originals, edits, linear_bindings = {}, {}, {}, {}
    source_arrays, before_arrays, cleanup = {}, {}, {}
    before, after, after_arrays, search, first, complete = None, None, None, None, None, False
    direction_sources, interval_before = None, dict(COUNTS)
    direction_admission, baseline_cache, model_bindings = {}, None, None
    history, history_loaded = None, False
    try:
        with phase(windows, "fixed_training_inputs_and_saved_direction_admission"):
            checkpoint()
            before = inputs_snapshot(bindings)
            public, ids = public_rows(bindings["data"], reads)
            targets, labels = teachers(bindings["data"], reads)
            source_arrays.update(public=public, ids=ids, targets=targets, labels=labels)
            before_arrays = {name: identity(value) for name, value in source_arrays.items()}
            output.json("DIRECTION_ADMISSION_PLAN.json", ADMISSION_PLAN)
            tables, direction_sources, model_bindings = load_tables(
                Path(__file__).resolve().parent.parent, checkpoint, direction_admission)
            output.json("DIRECTION_ADMISSION_RESULT.json", direction_admission)
            output.json("INPUT_ORDER.json", dict(ids=ids.tolist(), indices=list(range(512)),
                training_data=bindings["data"], unexposed_holdout=False,
                teachers_role="offline scoring only; never supplied to live features"))
            output.json("CANDIDATE_PLAN.json", dict(schema="hepta.e96.fixed-robust-word-candidates.v1",
                candidates={str(s): tables[s] for s in SEEDS}, source_bindings=direction_sources,
                model_bindings=model_bindings,reference_method="saved_numeric_direction_exact_actual_word_rows",
                parameter_dimension=96,radius="1/16",box_norm="infinity",
                mean_path_MAC_hard_constraint=True,
                k=list(range(8)), schedule="k-major_then_seed_ascending",
                new_model_evaluations_here=0, new_gradient_calls=0))
            for seed in SEEDS:
                checkpoint()
                need(tables[seed][0]["input_ids"]==ids.tolist(),"same_word_and_physical_input_order")
                model, original, metadata = admitted_model(bindings, seed, reads)
                models[seed], originals[seed] = model, original
                linear_bindings[seed] = ("linear" in vars(model), vars(model).get("linear"))
                named = dict(model.named_parameters())
                expected = model_bindings[str(seed)]
                need(metadata["step"] == 600 and original == expected["identity"]
                     and [float(v).hex() for v in named["theta.image_refiner__2__bias"].detach()]
                         == expected["old_bias_hex"] == tables[seed][0]["old_original_bias_hex"]
                     and [float(v).hex() for v in named["theta.image_refiner__0__bias"].detach()]
                         == expected["new_bias_hex"] == tables[seed][0]["new_original_bias_hex"],
                     "both_saved_blocks_and_all_21_roles_bind_original_STEP600")
            need(len(reads) == 11 and all(r["opened"] and r["returned"] for r in reads)
                 and len({r["path"] for r in reads}) == 10, "eleven_reads_ten_original_inputs")
            frozen = Path(__file__).resolve().parent.parent
            history = History.__new__(History)
            History.__init__(history, frozen, checkpoint, environment)
            history_loaded = True
            retained = history.admit(tables, before, before_arrays, ids.tolist())
            baseline_cache = ClosedOrigin(frozen, output, before, before_arrays,
                models, originals, ids, checkpoint, history)
            baseline_cache.admit(public, targets, labels)
            search = Search(tables, retained)
            output.append("SEARCH_EVENTS.jsonl.gz", dict(event="search_admitted",
                schema="hepta.e96.robust-first-feasible.search-event.v1", maximum_trials=14,
                retained_trials=10, original_slot_count=24,
                maximum_new_reverse_calls=0, upstream_reverse_API_calls=9216,
                seed_order=list(SEEDS), k_order=list(range(8)), schedule="k-major_then_seed_ascending"))
        with phase(windows, "finite_actual_integer_qplus_candidate_trials"):
            while True:
                proposed = search.next()
                if proposed is None:
                    break
                cache_trial = baseline_cache.begin(proposed["seed"], proposed["k"])
                reservation = work.reserve(proposed["seed"], proposed["k"], cache_trial["kind"] == "hit")
                prefix = str(proposed["seed"]) + "/k" + str(proposed["k"]) + "/"
                output.json(prefix + "RESERVATION.json", reservation)
                output.append("SEARCH_EVENTS.jsonl.gz", dict(event="trial_reserved_before_physical_work",
                    reservation=reservation, qualified=proposed["qualified"],
                    candidate_bias_sha256=dict(old64=proposed["old_candidate_bias_sha256"],
                                               new32=proposed["new_candidate_bias_sha256"])))
                checkpoint()
                search.launched()
                trial, error = run_trial(proposed, models[proposed["seed"]], originals[proposed["seed"]],
                    public, targets, labels, ids, output, work, checkpoint, edits, baseline_cache)
                trials.append(trial)
                if error is not None:
                    search.fail(trial["failure"])
                    raise error
                need(trial["complete"], "trial_complete_before_selection")
                certificate = trial["summary"]["robust_fixed_epsilon"]
                robust_decision = combine(trial["decision"], certificate)
                output.json(prefix + "ROBUST_DECISION.json", robust_decision)
                baseline_cache.close_trial(trial)
                search.complete(trial["decision"], trial["restored"], trial["evidence_closed"], certificate)
                output.append("SEARCH_EVENTS.jsonl.gz", dict(event="trial_closed_and_selected_or_rejected",
                    seed=proposed["seed"], k=proposed["k"], decision=robust_decision,
                    selected=dict(search.selected)))
                checkpoint()
            selection = search.report()
            need(selection["complete"], "complete_finite_search_disposition")
            baseline_cache.finish()
            work.check(selection["completed_trials"])
            output.close_stream("SEARCH_EVENTS.jsonl.gz")
            need(not output.errors, "search_control_evidence_closed")
        complete = True
    except BaseException as error:
        first = failure(error)
        if baseline_cache is not None:
            baseline_cache.abort(error)
        if search is not None and search.failed is None:
            search.fail(first)
    finally:
        for seed, model in models.items():
            item = dict(restored=False, observer_restored=False, gradients_clean=False,
                        cleanup_role_copy_attempted=False)
            cleanup[str(seed)] = item
            try:
                if model_identity(model) != originals[seed] and seed in edits:
                    item["cleanup_role_copy_attempted"] = True
                    with torch.inference_mode():
                        edits[seed]("baseline")
                need(model_identity(model) == originals[seed], "final_original_model_bytes")
                item["restored"] = True
                need(not any(p.requires_grad or p.grad is not None for p in model.parameters()),
                     "no_new_gradient_state")
                item["gradients_clean"] = True
                owned, prior = linear_bindings[seed]
                item["observer_restored"] = (("linear" in vars(model) and vars(model)["linear"] is prior)
                                               if owned else "linear" not in vars(model))
                need(item["observer_restored"], "final_original_linear_binding")
            except BaseException as error:
                item["failure"] = failure(error)
                if first is None:
                    first = item["failure"]
        try:
            after = inputs_snapshot(bindings)
            after_arrays = {name: identity(value) for name, value in source_arrays.items()}
            need(before is not None and before == after and after_arrays == before_arrays,
                 "all_original_inputs_and_loaded_arrays_unchanged")
            if complete:
                need(len(cleanup) == 3 and all(all(row[k] is True for k in
                     ("restored", "observer_restored", "gradients_clean")) for row in cleanup.values()),
                     "all_original_models_restored")
            checkpoint()
        except BaseException as error:
            if first is None:
                first = failure(error)
        try:
            output.json("HISTORY_RESULT.json", history_report(history, history_loaded))
        except BaseException as error:
            if first is None:
                first = failure(error)
        if first is not None and search is not None and search.failed is None:
            search.fail(first)
        try:
            output.json("SEARCH_RESULT.json", search.report() if search is not None else
                        dict(complete=False, failed=first, candidates_not_admitted=True))
        except BaseException as error:
            if first is None:
                first = failure(error)
            if search is not None and search.failed is None:
                search.fail(first)
        output.close()
    passed = complete and first is None and not output.errors
    selection = search.report() if search is not None else dict(complete=False, failed=first, seeds={})
    return dict(schema="hepta.e96.robust-first-feasible.actual-result.v1", passed=passed, failure=first,
        search=selection, endpoint_summaries=selection["seeds"], trials=trials,
        actual_work=work.report(), phase_windows=windows, source_npz_reads=reads,
        direction_sources=direction_sources, direction_admission=direction_admission,
        model_bindings=model_bindings,model_cleanup=cleanup,
        input_before=before, input_after=after, array_before=before_arrays, array_after=after_arrays,
        all_witnesses_compared=sum(row["witnesses_compared"] for row in trials),
        interval_work={k: v - interval_before.get(k, 0) for k, v in COUNTS.items()},
        io_before_final_result=output.report(), elapsed_before_result_ns=time.perf_counter_ns() - wall,
        cpu_before_result_ns=time.process_time_ns() - cpu, reverse_macs=None,
        new_reverse_API_calls=0, upstream_reverse_API_calls=9216,
        upstream_reverse_stages=dict(original_64_reference=4608,E96_reference=4608),optimizer_steps=0,
        explicit_sampler_draws=0, integer_program_gradient_claimed=False,
        finite_eight_step_success_guaranteed=False, scientific_pass_is_not_proposal_acceptance=True,
        real_holdout_qualified=False, production_adopted=False,
        cheap_then_CE_enabled=True, physical_baseline_cache_enabled=True,
        baseline_reuse=None if baseline_cache is None else baseline_cache.report(),
        history=history_report(history, history_loaded), original_five_gates_unchanged=True,
        fixed_robust_epsilon=[1, 512], maximum_new_trials=14,
        old_result_files_modified=False, no_baseline_recomputation_fallback=True)
