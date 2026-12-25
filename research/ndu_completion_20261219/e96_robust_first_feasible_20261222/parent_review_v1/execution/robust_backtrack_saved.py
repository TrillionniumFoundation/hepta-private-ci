"""Complete parent closure of the finite search; only saved bytes and exact arithmetic are consumed."""
import hashlib
import json
import struct
from baseline_io import close_preserving


def close_checks(boot, output, baseline, closure, primary, array_checker, roles, references, robust):
    failures=[]
    stream = array_checker if hasattr(array_checker, "stream") else getattr(array_checker, "base", None)
    first=close_preserving(stream,failures,"parent_array_close")
    if first is not None:failures[-1]["notes"]=list(getattr(first,"__notes__",[]))
    for name,value in (
        ("PARENT_BASELINE_RESULT.json",dict(progress=baseline.report(),closure=closure)),
        ("PARENT_MIXED_ROLE_RESULT.json",roles.report()),
        ("PARENT_ROBUST_RESULT.json",robust.report()),
        ("PARENT_MIXED_REFERENCE_RESULT.json",dict(observations=references,
            complete=primary is None and all(v["complete"] for v in references),
            new_model_exp_log_calls=0))):
        try:
            boot.save(output/name,dict(value,parent_first_error=None if primary is None else
                dict(type=type(primary).__name__,message=str(primary)),cleanup_failures=list(failures)))
        except BaseException as error:
            failures.append(dict(stage="save:"+name,type=type(error).__name__,message=str(error)))
            if first is None:first=error
    if failures:
        chosen=primary if primary is not None else first
        chosen.add_note("parent_saved_cleanup:"+json.dumps(failures,sort_keys=True,separators=(",",":")))
    if primary is None and first is not None:raise first

def check(boot, output, plan, root, arithmetic):
    inner = output / "science"
    helper = boot.load("parent_saved_helpers", root / "execution/parent_complete_outputs.py")
    saved_work = boot.load("backtrack_saved_work", root / "execution/saved_work.py")
    rows = boot.load("e96_saved_rows", root / "execution/e96_saved_rows.py")
    boot.load("e96_saved_control", root / "execution/e96_saved_control.py")
    control = boot.load("robust_saved_control", root / "execution/robust_saved_control.py")
    exact = boot.load("backtrack_saved_math", root / "source/backtrack_math.py")
    files = boot.inventory(inner)
    boot.need(helper.read_json(inner / "MANIFEST.json") == {n: v for n, v in files.items() if n != "MANIFEST.json"},
              "complete_finite_search_inner_manifest")
    driver, result = [helper.read_json(inner / n) for n in ("DRIVER_RESULT.json", "RESULT.json")]
    boot.need(driver["passed"] is True and driver["phase"] == "science" and driver["science_called"] is True
              and driver["first_error"] is None and not driver["errors"]
              and driver["identity_before"] == driver["identity_after"]
              and result["schema"] == "hepta.e96.robust-first-feasible.actual-result.v1"
              and result["original_five_gates_unchanged"] is True
              and result["fixed_robust_epsilon"] == [1, 512] and result["maximum_new_trials"] == 14
              and result["old_result_files_modified"] is False
              and result["no_baseline_recomputation_fallback"] is True
              and result["cheap_then_CE_enabled"] is result["physical_baseline_cache_enabled"] is True
              and result["passed"] is True and result["failure"] is None
              and result["work_plan_validated"] is True and result["plan"] == plan
              and not driver["io_after_result"]["errors"] and not result["io_before_final_result"]["errors"],
              "actual_complete_child_and_finite_search")
    trials = result["trials"]
    ce_count = sum(t["summary"]["CE_evaluation_status"] == "evaluated" for t in trials)
    boot.need(type(trials) is list and len(trials) <= 14
              and set(files) == control.expected_files(trials) and len(files) == 12 + 42 * len(trials) + 16 * ce_count
              and max(v["bytes"] for v in files.values()) <= 1 << 27
              and sum(v["bytes"] for v in files.values()) <= plan["limits_proposed"]["output_limit_bytes"],
              "exact_bounded_variable_trial_inventory")
    from e96_endpoint_inputs import PLAN as ADMISSION_PLAN, compare as compare_observations
    boot.need(exact.identical(helper.read_json(inner/"DIRECTION_ADMISSION_PLAN.json"),ADMISSION_PLAN),
              "durable_child_admission_reservation")
    boot.save(output/"PARENT_DIRECTION_ADMISSION_PLAN.json",ADMISSION_PLAN)
    independent_admission={}
    try:
        frozen = control.candidate_plan(boot, root, helper, exact, independent_admission)
    except BaseException:
        try:
            boot.save(output/"PARENT_DIRECTION_ADMISSION_RESULT.json",independent_admission)
        except BaseException as save_error:
            independent_admission["save_failure"]=dict(type=type(save_error).__name__,message=str(save_error))
        raise
    boot.save(output/"PARENT_DIRECTION_ADMISSION_RESULT.json",independent_admission)
    child_admission=helper.read_json(inner/"DIRECTION_ADMISSION_RESULT.json")
    boot.need(exact.identical(child_admission,result["direction_admission"]),
              "entire_saved_child_direction_admission")
    admission_comparison=compare_observations(child_admission,independent_admission)
    boot.need(exact.identical(helper.read_json(inner / "CANDIDATE_PLAN.json"), frozen)
              and exact.identical(result["direction_sources"], frozen["source_bindings"])
              and exact.identical(result["model_bindings"],frozen["model_bindings"]),
              "all_saved_candidates_match_fixed_word_certificate")
    ids = helper.read_json(inner / "INPUT_ORDER.json")["ids"]
    boot.need(len(ids) == len(set(ids)) == 512 and all(type(v) is int for v in ids)
              and hashlib.sha256(struct.pack("<512q", *ids)).hexdigest() == result["array_before"]["ids"]["sha256"]
              and set(result["array_before"]) == {"public", "ids", "targets", "labels"}
              and len(result["input_before"]) == 10
              and result["input_before"] == result["input_after"] and result["array_before"] == result["array_after"],
              "same_complete_training_input_order_and_arrays")
    reads = result["source_npz_reads"]
    boot.need(len(reads) == 11 and len({r["path"] for r in reads}) == 10
              and all(r["opened"] is r["returned"] is True for r in reads)
              and {r["path"] for r in reads} == {r["path"] for r in result["input_before"].values()}
              and result["reverse_macs"] is None
              and result["new_reverse_API_calls"] == result["optimizer_steps"] == result["explicit_sampler_draws"] == 0
              and result["upstream_reverse_API_calls"] == 9216
              and result["upstream_reverse_stages"]==dict(original_64_reference=4608,E96_reference=4608)
              and result["integer_program_gradient_claimed"] is result["finite_eight_step_success_guaranteed"] is False
              and result["real_holdout_qualified"] is result["production_adopted"] is False
              and result["scientific_pass_is_not_proposal_acceptance"] is True,
              "training_only_fixed_source_reads_and_honest_gradient_scope")
    cleanup = result["model_cleanup"]
    boot.need(set(cleanup) == {"7103", "8207", "9301"}
              and all(all(row[k] is True for k in ("restored", "observer_restored", "gradients_clean"))
                      and row["cleanup_role_copy_attempted"] is False for row in cleanup.values()),
              "all_models_restored_without_extra_unrecorded_complete_trial_copy")
    traces = {}
    robust_module=boot.load("robust_saved_rows",root/"execution/robust_saved_rows.py")
    robust=robust_module.Checker(boot,arithmetic)

    def visit(name, count, action):
        iterator = helper.records(boot, inner / name, count)
        while True:
            try:
                index, row = next(iterator)
            except StopIteration as end:
                size = end.value
                break
            action(index, row)
            robust.collect(name, row)
        io = result["io_before_final_result"]
        boot.need(name not in traces and io["records_written"][name] == count
                  and io["raw_reserved_bytes"][name] == size, "saved_trial_stream_count_and_full_bytes")
        traces[name] = dict(records=count, uncompressed_bytes=size)
    work, candidates, trial_checks = saved_work.SavedWork(boot.need), {}, {}
    original_baseline=boot.load("baseline_saved",root/"execution/baseline_saved.py")
    boot.load("closed_saved_io",root/"execution/closed_saved_io.py")
    baseline_module=boot.load("closed_baseline_saved",root/"execution/closed_baseline_saved.py")
    baseline=baseline_module.Checker(boot,root,inner,result,files,ids)
    boot.load("staged_payload_saved",root/"execution/staged_payload_saved.py")
    array_module=boot.load("hard_mac_saved_arrays",root/"execution/saved_hard_mac_arrays.py")
    boot.load("e96_saved_reference",root/"execution/e96_saved_reference.py")
    role_module=boot.load("e96_saved_roles",root/"execution/e96_saved_roles.py")
    role_checker=role_module.Checker(boot,inner,files,frozen["model_bindings"])
    array_checker,baseline_closure,baseline_error=None,None,None
    reference_observations=[]
    try:
        boot.save(output/"PARENT_BASELINE_PLAN.json",dict(schema="hepta.e96.closed-origin.parent-plan.v1",
            physical_arrays=sorted(original_baseline.PHYSICAL),first_complete_trial_per_seed=False,
            original_source=result["baseline_reuse"]["key_fields"]["source_freeze"],
            current_source=driver["identity_before"]["source"]["files"]["SOURCE_FREEZE.json"],
            child_read_caps=original_baseline.CAPS,started_seeds=sorted({t["seed"] for t in trials}),
            expected_origin_rows=0,external_closed_origins=3,external_origin_rows=1536,
            expected_hit_rows=len(trials)*512,historical_forward_in_current_totals=False,
            new_model_calls=0,new_exp_log_calls=0))
        baseline.admit(driver,frozen["candidates"])
        boot.need(helper.read_json(inner/"HISTORY_RESULT.json")==result["history"]
            and helper.read_json(inner/"CLOSED_ORIGIN_ADMISSION.json")==result["baseline_reuse"]["bridge"],
            "entire_saved_child_history_and_external_origin_bridge")
        acceptance=control.check_control(boot,inner,result,frozen,helper,visit,baseline.retained)
        array_checker=array_module.Checker.__new__(array_module.Checker)
        array_module.Checker.__init__(array_checker,boot,output,inner,trials,ids,files,boot.checkpoint,baseline)
        for trial in trials:
            seed,k=trial["seed"],trial["k"]
            proposed=frozen["candidates"][str(seed)][k]
            answer=rows.check_trial(boot,inner,trial,proposed,ids,helper,arithmetic,work,visit,exact,array_checker,baseline,
                                    role_checker,reference_observations)
            joined=robust.finish_trial(trial,inner,helper)
            label=str(seed)+"/k"+str(k)
            candidates[label],trial_checks[label]=answer["candidate"],dict(answer,robust_decision=joined)
        array_checker.finish()
        baseline_closure=baseline.finish()
        role_checker.finish(trials)
        robust.finish(result)
    except BaseException as error:
        baseline_error=error
        raise
    finally:
        close_checks(boot,output,baseline,baseline_closure,baseline_error,
                     array_checker,role_checker,reference_observations,robust)
    cache_proof=array_checker.report()
    registry=boot.load("robust_saved_registry",root/"execution/robust_saved_registry.py")
    count, actual, stored = len(trials), work.report(), result["actual_work"]
    comparison = registry.compare(actual, result, count, cache_proof, baseline_closure)
    boot.save(output / "WORK_COMPARISON.json", comparison)
    boot.need(comparison["all_checks_pass"], "full_actual_saved_work_refold_v2")
    io, final_io = result["io_before_final_result"], driver["io_after_result"]
    caps = dict(total_bytes=(1 << 32) - (32 << 20), file_bytes=1 << 27, line_bytes=1 << 24,
                stream_raw_bytes=1 << 27, array_payload_bytes=1 << 26)
    boot.need(io["caps"] == final_io["caps"] == caps
              and set(traces) == set(io["records_written"]) == set(io["raw_reserved_bytes"])
              and sorted(traces) == io["streams_closed"] and len(traces) == 1 + 17 * count + 16 * ce_count
              and sum(v["records"] for v in traces.values()) == 1 + 524 * count + 512 * ce_count
              and all(final_io[key] == io[key] for key in
                      ("records_written", "raw_reserved_bytes", "streams_closed")),
              "every_full_evidence_stream_closed_under_original_caps")
    tracked = {n: v for n, v in files.items() if n not in {"START.json", "DRIVER_RESULT.json", "MANIFEST.json"}}
    boot.need(sum(v["bytes"] for v in tracked.values()) == final_io["compressed_written_bytes"]
              and sum(v["bytes"] for n, v in tracked.items() if n != "RESULT.json") == io["compressed_written_bytes"]
              and final_io["compressed_written_bytes"] <= caps["total_bytes"]
              and driver["proposal_acceptance"] == acceptance, "actual_final_bytes_and_first_candidate_acceptance")
    boot.need(all(type(result[k]) is int and result[k] >= 0 for k in
                  ("elapsed_before_result_ns", "cpu_before_result_ns"))
              and all(type(driver[k]) is int and driver[k] >= 0 for k in
                      ("before_final_artifacts_wall_ns", "before_final_artifacts_cpu_ns")), "actual_child_costs_retained")
    return dict(files=files, traces=traces, folded_work=actual["totals"], candidates=candidates,
        acceptance=acceptance, trial_checks=trial_checks, completed_trials=count,
        direction_admission=admission_comparison,mixed_parameter_roles=role_checker.report(),
        mixed_reference_checks=reference_observations,
        historical_same_candidate_comparison_applicable=False,
        saved_array_work=cache_proof, baseline_reuse=baseline_closure,
        robust_checks=robust.report(),retained_closed_trials=10,old_results_unchanged=True,
        extra_parent_files=["PARENT_ARRAY_PLAN.json",
            "PARENT_ARRAY_CHECKS.jsonl.gz","PARENT_ARRAY_RESULT.json","WORK_COMPARISON.json",
            "PARENT_DIRECTION_ADMISSION_PLAN.json","PARENT_DIRECTION_ADMISSION_RESULT.json",
            "PARENT_MIXED_ROLE_RESULT.json","PARENT_MIXED_REFERENCE_RESULT.json",
            "PARENT_BASELINE_PLAN.json","PARENT_BASELINE_RESULT.json","PARENT_ROBUST_RESULT.json"],
        upstream_reverse_API_calls=9216, new_reverse_API_calls=0,
        scope="Ten actual closed old slots remain original; at most14 new first-feasible nine-gate trials, independent same-weight robust arithmetic, complete external origins, current read/decode/refold costs, original five gates/full96 Armijo/two-block restoration. No new parent model/gradient/exp/log.")
