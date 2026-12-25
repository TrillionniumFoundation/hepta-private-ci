"""Parent-only ray closure: original five gates, four robust gates, full saved physical work."""
import json
from baseline_io import close_preserving

SELECTED = ((7103, 0), (8207, 0), (9301, 0))
BASE_FILES = {"START.json", "DRIVER_RESULT.json", "MANIFEST.json", "RESULT.json",
              "INPUT_ORDER.json", "RAY_BINDINGS.json", "RAY_INPUT_ADMISSION.json"}
TRIAL_FILES = ("RESERVATION.json", "PROPOSAL.json", "CANDIDATE_BIAS.npz", "SUMMARY.json",
    "MODEL_ROLES.json", "WITNESSES_TRACE.jsonl.gz", "WITNESSES_COMPLETE.json",
    "DECISION.json", "ROBUST_DECISION.json", "TRIAL_RESULT.json")
PARENT_FILES = ["PARENT_INPUT_ADMISSION.json", "PARENT_BASELINE_PLAN.json",
    "PARENT_BASELINE_RESULT.json", "PARENT_ARRAY_PLAN.json", "PARENT_ARRAY_CHECKS.jsonl.gz",
    "PARENT_ARRAY_RESULT.json", "PARENT_MIXED_ROLE_RESULT.json", "PARENT_ROBUST_RESULT.json",
    "WORK_COMPARISON.json"]


def semantic(value):
    if type(value) is dict:
        return {k: semantic(v) for k, v in value.items()
                if k not in ("wall_ns", "cpu_ns", "read_wall_ns", "read_cpu_ns")}
    if type(value) is list:
        return [semantic(v) for v in value]
    return value


def expected_files(trials):
    names = set(BASE_FILES)
    for trial in trials:
        prefix = str(trial["seed"])+"/k"+str(trial["k"])+"/"
        names.update(prefix+n for n in TRIAL_FILES)
        for start in range(0, 512, 32):
            tail = str(start).zfill(3)
            names.update((prefix+"TRACE_"+tail+".jsonl.gz", prefix+"ARRAYS_"+tail+".npz"))
            if trial["summary"]["CE_evaluation_status"] == "evaluated":
                names.add(prefix+"CE_TRACE_"+tail+".jsonl.gz")
    return names


def close_checks(boot, output, primary, arrays, baseline, roles, robust, reference_observations):
    failures = []
    stream = arrays if hasattr(arrays, "stream") else getattr(arrays, "base", None)
    first = close_preserving(stream, failures, "parent_array_close")
    for name, value in (("PARENT_BASELINE_RESULT.json", baseline.report()),
                        ("PARENT_MIXED_ROLE_RESULT.json", roles.report()),
                        ("PARENT_ROBUST_RESULT.json", dict(robust.report(),
                            reference_observations=list(reference_observations)))):
        try:
            boot.save(output/name, dict(value, parent_first_error=None if primary is None else
                dict(type=type(primary).__name__, message=str(primary)), cleanup_failures=list(failures)))
        except BaseException as error:
            failures.append(dict(stage="save:"+name, type=type(error).__name__, message=str(error)))
            if first is None:
                first = error
    if failures:
        chosen = primary if primary is not None else first
        chosen.add_note("ray_parent_cleanup:"+json.dumps(failures, sort_keys=True))
    if primary is None and first is not None:
        raise first


def check_pairs(boot, output, plan, root, arithmetic, helper, admission):
    inner = output/"science"
    saved_work = boot.load("backtrack_saved_work", root/"execution/saved_work.py")
    rows = boot.load("ray_saved_rows", root/"execution/ray_saved_rows.py")
    exact = boot.load("backtrack_saved_math", root/"source/backtrack_math.py")
    files = boot.inventory(inner)
    boot.need(helper.read_json(inner/"MANIFEST.json") == {n:v for n,v in files.items() if n!="MANIFEST.json"},
              "entire_child_output_manifest")
    driver, result = [helper.read_json(inner/n) for n in ("DRIVER_RESULT.json", "RESULT.json")]
    boot.need(driver["passed"] is True and driver["phase"] == "science" and driver["science_called"] is True
        and driver["first_error"] is None and not driver["errors"]
        and driver["identity_before"] == driver["identity_after"]
        and result["schema"] == "ndu.fixed-training-ray.actual-result.v1"
        and result["passed"] is True and result["failure"] is None
        and result["work_plan_validated"] is True and result["plan"] == plan
        and result["fixed_pairs"] == [list(v) for v in SELECTED] and result["remaining_fixed_pairs"] == []
        and result["fixed_robust_epsilon"] == [1,512] and result["eta"] == 5
        and result["physical_baseline_cache_enabled"] is result["new_parameter_selection"] is False
        and result["old_results_modified"] is False
        and result["coefficient_profile"] == admission.profile
        and result["training_Armijo"] == "original_same_context_full96_actual_word_prediction"
        and not driver["io_after_result"]["errors"] and not result["io_before_final_result"]["errors"],
        "complete_fixed_training_comparison_not_production_adoption")
    trials = result["trials"]
    boot.need(type(trials) is list and [(t["seed"],t["k"]) for t in trials] == list(SELECTED),
              "all_three_pairs_in_original_frozen_order")
    ce_count = sum(t["summary"]["CE_evaluation_status"]=="evaluated" for t in trials)
    boot.need(set(files) == expected_files(trials) and len(files) == 7+42*3+16*ce_count
        and max(v["bytes"] for v in files.values()) <= 1<<27
        and sum(v["bytes"] for v in files.values()) <= plan["limits_proposed"]["output_limit_bytes"],
        "complete_bounded_training_ray_inventory")
    bindings = admission.bindings
    boot.need(helper.read_json(inner/"RAY_BINDINGS.json") == result["ray_bindings"] == bindings,
              "independent_original_training_bytes_and_complete_model_binding")
    ids = bindings["7103"]["input_ids"]
    order = helper.read_json(inner/"INPUT_ORDER.json")
    boot.need(order["ids"] == ids and order["indices"] == list(range(512))
        and order["source_rows"] == order["evaluated_rows"] == 512
        and order["training_data"] == admission.legacy["data"]
        and order["coefficient_profile"] == admission.profile and order["exact_F32_to_F64"] is True
        and order["unexposed_holdout"] is False, "same_original_512_order_without_new_normalization")
    expected_inputs = {"data":admission.legacy["data"]}
    for seed,_ in SELECTED:
        expected_inputs.update({str(seed)+"/"+r:p for r,p in admission.legacy["models"][str(seed)].items()})
    boot.need(result["input_before"] == result["input_after"] == expected_inputs
        and set(result["array_before"]) == {"public","targets","labels","ids"}
        and result["array_before"] == result["array_after"], "all_original_sources_and_training_arrays_unchanged")
    for name,key in (("public","x_sha256"),("targets","target_sha256"),
                     ("labels","label_sha256"),("ids","input_order_sha256")):
        boot.need(result["array_before"][name]["sha256"] == bindings["7103"]["input_identity"][key],
                  "actual_array_identity:"+name)
    reads = result["source_npz_reads"]
    boot.need(len(reads)==9 and len({r["path"] for r in reads})==9
        and {r["path"] for r in reads} == {p["path"] for n,p in expected_inputs.items() if n!="data"}
        and all(r["opened"] is r["returned"] is True for r in reads)
        and result["reverse_macs"] is None
        and result["new_reverse_API_calls"] == result["optimizer_steps"] ==
            result["explicit_sampler_draws"] == result["new_direction_calls"] == 0
        and result["upstream_reverse_API_calls"] == 9216
        and result["upstream_reverse_stages"] == dict(original_64_reference=4608,E96_reference=4608)
        and result["real_holdout_qualified"] is result["production_adopted"] is False
        and result["evaluated_source_rows"]==result["full_source_rows"]==512,
        "actual_model_read_and_work_scope")
    cleanup = result["model_cleanup"]
    boot.need(set(cleanup)=={"7103","8207","9301"}
        and all(all(r[k] is True for k in ("restored","observer_restored","gradients_clean"))
                and r["cleanup_role_copy_attempted"] is False for r in cleanup.values()),
        "complete21_restoration_without_unregistered_complete_trial_copy")
    original = boot.load("baseline_saved",root/"execution/baseline_saved.py")
    baseline_module = boot.load("ray_saved_baseline",root/"execution/ray_saved_baseline.py")
    boot.load("staged_payload_saved",root/"execution/staged_payload_saved.py")
    array_module = boot.load("ray_saved_arrays",root/"execution/ray_saved_arrays.py")
    role_module = boot.load("external_saved_roles",root/"execution/external_saved_roles.py")
    robust_module = boot.load("robust_saved_rows",root/"execution/robust_saved_rows.py")
    boot.load("e96_saved_reference",root/"execution/e96_saved_reference.py")
    baseline, roles = baseline_module.Checker(boot,result,ids,bindings), role_module.Checker(boot,inner,files,bindings)
    robust, work = robust_module.Checker(boot,arithmetic), saved_work.SavedWork(boot.need)
    traces, trial_checks, candidates, decisions = {}, {}, {}, {}
    reference_observations = []

    def visit(name,count,action):
        iterator, primary, failures = helper.records(boot,inner/name,count), None, []
        try:
            while True:
                try:
                    index,row = next(iterator)
                except StopIteration as end:
                    size = end.value
                    break
                action(index,row)
                robust.collect(name,row)
        except BaseException as error:
            primary = error
            raise
        finally:
            error = close_preserving(iterator,failures,"saved_stream:"+name)
            if error is not None:
                if primary is None:
                    raise error
                primary.add_note("saved_stream_close:"+json.dumps(failures,sort_keys=True))
        io = result["io_before_final_result"]
        boot.need(name not in traces and io["records_written"][name]==count
            and io["raw_reserved_bytes"][name]==size,"whole_training_ray_trace_and_exact_record_count")
        traces[name] = dict(records=count,uncompressed_bytes=size)
    arrays, primary = None, None
    try:
        boot.save(output/"PARENT_BASELINE_PLAN.json",dict(schema="ndu.training-ray-fresh-baseline.parent-plan.v1",
            physical_arrays=sorted(original.PHYSICAL),fixed_pairs=[list(v) for v in SELECTED],
            expected_physical_rows=1536,expected_origin_rows=0,expected_hit_rows=0,
            historical_origin_consumed=False,new_parent_model_calls=0,new_parent_exp_log_calls=0))
        arrays = array_module.Checker.__new__(array_module.Checker)
        array_module.Checker.__init__(arrays,boot,output,inner,trials,ids,files,boot.checkpoint,baseline)
        for trial in trials:
            seed,k = trial["seed"],trial["k"]
            label = str(seed)+"/k"+str(k)
            answer = rows.check_trial(boot,inner,trial,admission.tables[seed],ids,helper,arithmetic,
                work,visit,exact,arrays,baseline,roles,bindings[str(seed)],reference_observations)
            decision = robust.finish_trial(trial,inner,helper)
            boot.need(decision == trial["robust_decision"], "independent_all_nine_trial_gates")
            candidates[label], trial_checks[label], decisions[str(seed)] = answer["candidate"],answer,decision
        arrays.finish()
        baseline.finish()
        roles.finish(trials)
        robust.finish(result)
    except BaseException as error:
        primary = error
        raise
    finally:
        close_checks(boot,output,primary,arrays,baseline,roles,robust,reference_observations)
    registry = boot.load("ray_saved_registry",root/"execution/ray_saved_registry.py")
    comparison = registry.compare(work.report(),result,3,arrays.report(),baseline.report())
    boot.save(output/"WORK_COMPARISON.json",comparison)
    boot.need(comparison["all_checks_pass"],"full_saved_work_and_interval_usage_refold")
    io, final_io = result["io_before_final_result"], driver["io_after_result"]
    caps = dict(total_bytes=(1<<32)-(32<<20),file_bytes=1<<27,line_bytes=1<<24,
                stream_raw_bytes=1<<27,array_payload_bytes=1<<26)
    boot.need(io["caps"]==final_io["caps"]==caps
        and set(traces)==set(io["records_written"])==set(io["raw_reserved_bytes"])
        and sorted(traces)==io["streams_closed"] and len(traces)==51+16*ce_count
        and sum(v["records"] for v in traces.values())==1566+512*ce_count
        and all(final_io[k]==io[k] for k in ("records_written","raw_reserved_bytes","streams_closed")),
        "all_training_ray_streams_full_EOF_and_cost")
    tracked = {n:v for n,v in files.items() if n not in {"START.json","DRIVER_RESULT.json","MANIFEST.json"}}
    boot.need(sum(v["bytes"] for v in tracked.values())==final_io["compressed_written_bytes"]
        and sum(v["bytes"] for n,v in tracked.items() if n!="RESULT.json")==io["compressed_written_bytes"]
        and final_io["compressed_written_bytes"]<=caps["total_bytes"]
        and driver["ray_comparisons"]==result["ray_comparisons"]==decisions,
        "actual_output_bytes_and_all_fixed_decisions")
    boot.need(all(type(result[k]) is int and result[k]>=0 for k in
                  ("elapsed_before_result_ns","cpu_before_result_ns"))
        and all(type(driver[k]) is int and driver[k]>=0 for k in
                ("before_final_artifacts_wall_ns","before_final_artifacts_cpu_ns")),"saved_complete_actual_costs")
    return dict(files=files,traces=traces,folded_work=work.report()["totals"],candidates=candidates,
        ray_comparisons=decisions,trial_checks=trial_checks,completed_trials=3,
        mixed_parameter_roles=roles.report(),saved_array_work=arrays.report(),fresh_baseline=baseline.report(),
        robust_checks=robust.report(),extra_parent_files=PARENT_FILES,
        upstream_reverse_API_calls=9216,new_reverse_API_calls=0,
        coefficient_profile=admission.profile,reference_observations=reference_observations,
        training_Armijo="original_same_context_full96_actual_word_prediction",real_holdout_qualified=False,
        scope="Three fixed training k0 pairs per profile, all nine gates and negatives retained; no new direction, selection, model or exp/log in parent.")


def check(boot,output,plan,root,arithmetic):
    helper = boot.load("parent_saved_helpers",root/"execution/parent_complete_outputs.py")
    boot.load("e96_saved_roles",root/"execution/e96_saved_roles.py")
    boot.load("ray_training_arrays",root/"source/ray_training_arrays.py")
    module = boot.load("ray_inputs",root/"source/ray_inputs.py")
    admission, primary, answer, failures = module.Inputs.__new__(module.Inputs), None, None, []
    try:
        module.Inputs.__init__(admission,root,boot.checkpoint)
        config = helper.read_json(root/"RAY_INPUTS.json")
        admission.config = config
        admission.load(config)
        answer = check_pairs(boot,output,plan,root,arithmetic,helper,admission)
    except BaseException as error:
        primary = error
    finally:
        if getattr(admission,"loaded",False):
            try:
                admission.finish()
            except BaseException as error:
                failures.append(dict(stage="input_final_read",type=type(error).__name__,message=str(error)))
                if primary is None:
                    primary = error
        progress = admission.report() if hasattr(admission,"events") else dict(loaded=False,complete=False)
        if primary is None:
            try:
                child = helper.read_json(output/"science/RAY_INPUT_ADMISSION.json")
                result = helper.read_json(output/"science/RESULT.json")
                boot.need(child==result["ray_input_admission"] and semantic(child)==semantic(progress)
                          and child["complete"] is True,"independent_complete_source_reads_and_non_time_ledger")
            except BaseException as error:
                primary = error
        try:
            boot.save(output/"PARENT_INPUT_ADMISSION.json",dict(progress=progress,
                first_error=None if primary is None else dict(type=type(primary).__name__,message=str(primary)),
                cleanup_failures=failures))
        except BaseException as error:
            if primary is None:
                primary = error
            else:
                primary.add_note("input_admission_save:"+str(error))
    if primary is not None:
        raise primary
    answer["input_admission"] = progress
    return answer
