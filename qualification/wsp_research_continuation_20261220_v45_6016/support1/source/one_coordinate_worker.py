"""Complete exact147 support<=1 F32 families, then at most one stored posterior.
No second t, solver/native sweep, actor/value call, or alternate point after failure.
"""
import ctypes,gzip,hashlib,json,os,resource,struct,sys,time,traceback
from pathlib import Path
from fractions import Fraction as F
import coordinate_binding
import linear_coordinate_families
import f32_coordinate_interval
import freeze_coordinate_candidate
import load_shared_problem as common
import exact_shared_final
import runtime_guard
KEY="wsp601614-q147-onecoord-family-original46686-20261220-v1"
CPU0=time.process_time()
WALL0=time.monotonic()
OUTPUT=None
COUNTS={"training_steps":0,"solver_calls":0,"native_target_calls":0,"Actor_calls":0,
 "body_H_recomputations":0,"belief_clip_sigmoid_calls":0,"DP_calls":0,"new_labels":0,
 "witness_selection_calls":0,"candidate_checkpoints_created":0,"common_compiler_calls":0,
 "new_B_dot_products":0,"native_projection_postcheck_calls":0,"Aq_training_products":0,
 "AT_gradient_products":0,"additional_parameter_roundings_after_selection":0}
LAST={"stage":"module_loaded","ordinal":0}
STAGES={}

def need(ok, message):
    common.need(ok, message)

def pin(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}

def write_bytes(path, raw):
    need(type(raw) is bytes and len(raw) <= 4 << 20, "bounded immutable output")
    parent = Path(path).parent
    existing = [item for item in parent.iterdir() if item.is_file()]
    need(len(existing) < 40 and sum(item.stat().st_size for item in existing) + len(raw) <= 12 << 20,
         "raw retained scientific files fit12MiB before archival; no compression assumption")
    slack = Path(path).name.startswith("BASELINE_ORIGINAL_SLACKS.") and Path(path).name.endswith(".rationals")
    same = [item for item in existing if (item.name.startswith("BASELINE_ORIGINAL_SLACKS.") and item.name.endswith(".rationals")) == slack]
    need(sum(item.stat().st_size for item in same) + len(raw) <= ((10 << 20) if slack else ((2 << 20)-(64 << 10))),
         "separate10MiB slack and(2MiB-64KiB) other-output bounds; entry closing reserve")
    with Path(path).open("xb") as stream:
        stream.write(raw)
        stream.flush()
        os.fsync(stream.fileno())
    return {"path": Path(path).name, **pin(raw)}

def save(name, value, compressed=False):
    raw = (json.dumps(value, sort_keys=True, separators=(",", ":"),
                      allow_nan=False) + "\n").encode()
    return write_bytes(OUTPUT / name, gzip.compress(raw, mtime=0) if compressed else raw)

def budget(stage, ordinal=0):
    LAST.update(stage=stage, ordinal=ordinal)
    need(time.process_time() < 40 and time.monotonic() - WALL0 < 55,
         "unchanged internal whole-process CPU40/entry-wall55 bound")

class Stage:
    def __init__(self, name):
        self.name = name
    def __enter__(self):
        self.started = time.process_time(), time.monotonic()
        return self
    def __exit__(self, kind, value, trace):
        STAGES[self.name] = {"CPU_seconds": time.process_time() - self.started[0],
                            "wall_seconds": time.monotonic() - self.started[1],
                            "completed_block": kind is None}
        return False

def profile(np):
    import threadpoolctl
    pools = threadpoolctl.threadpool_info()
    need(pools and all(item["num_threads"] == 1 for item in pools), "actual single-thread BLAS")
    need(len(list(Path("/proc/self/task").iterdir())) == 1, "one actual process thread")
    libm = ctypes.CDLL("libm.so.6")
    libm.fegetround.argtypes = []
    libm.fegetround.restype = ctypes.c_int
    rounding_mode = libm.fegetround()
    common.add(COUNTS, "fegetround_observations")
    need(rounding_mode == 0, "actual FE_TONEAREST")
    core = np._core if hasattr(np, "_core") else np.core
    paths = {str(Path(sys.executable).resolve()), str(Path(np.__file__).resolve()),
             str(Path(core._multiarray_umath.__file__).resolve())}
    paths.update(str(Path(item["filepath"]).resolve()) for item in pools)
    pins = [{"path": name, **pin(Path(name).read_bytes())} for name in sorted(paths)]
    # Metadata only: avoids platform.platform's optional subprocess fallback.
    return {"Python": sys.version, "NumPy": np.__version__, "uname": list(os.uname()),
            "runtime_file_pins": pins, "threadpools": pools, "actual_threads": 1,
            "fegetround": rounding_mode, "byteorder": sys.byteorder,
            "float64_bytes": struct.calcsize("<d"),
            "same_profile_as_historical_training_claimed": False,
            "actual_Actor_or_NumPy_exp_error_qualification_claimed": False}

def forbid_extra_science():
    forbidden = {"native_sweep", "run_native_q147", "exact_projection_check", "dual_reference",
                 "native_multisweep", "run_native_q147_continuation", "compact_codec",
                 "train_same_rows_adam", "q147_shared_adam_worker", "compile_same_q147_rows",
                 "compile_only_worker", "original_compiler", "native_endpoint_worker", "freeze_native_endpoint", "anchor_segment_worker", "segment_plan", "freeze_segment_candidate", "scipy", "torch", "jax", "tensorflow"}
    need(not any(name.split(".", 1)[0] in forbidden for name in sys.modules),
         "no optimizer, native caller, compiler or model framework inherited")
    attempts = []
    def audit(event, args):
        if event == "import" and args and str(args[0]).split(".", 1)[0] in forbidden:
            attempts.append("forbidden_science_import:" + str(args[0]))
            raise PermissionError("endpoint consumer cannot rerun planning or training")
    sys.addaudithook(audit)
    return attempts

def verify_sources(protocol):
    directory=Path(__file__).resolve().parent
    modules={"one_coordinate_worker","coordinate_binding","linear_coordinate_families",
        "f32_coordinate_interval","freeze_coordinate_candidate","rational_f32",
        "exact_f32_round","exact_shared_final","load_shared_problem","runtime_guard",
        "shared_q147_codec","shared_rows"}
    expected={name+".py" for name in modules}|{"METHOD_FOR_REVIEW_ZH.md"}
    need({x["name"] for x in protocol["source_files"]}==expected
         and len(protocol["source_files"])==len(expected),"closed reviewed13-source bundle")
    for item in protocol["source_files"]:
        path=directory/item["name"]
        need(path.is_file() and not path.is_symlink()
             and pin(path.read_bytes())=={k:item[k] for k in ("bytes","sha256")},"complete reviewed source "+item["name"])
    for name in modules:
        need(name in sys.modules and Path(sys.modules[name].__file__).resolve()==directory/(name+".py"),
             "only reviewed module origin "+name)

def read_inputs(root,protocol):
    data={}
    for item in protocol["data_inputs"]:
        name=item["name"];path=root/name
        need(Path(name).name==name and name not in data and path.is_file() and not path.is_symlink(),
             "unique regular original shared input")
        raw=path.read_bytes()
        need(pin(raw)=={k:item[k] for k in ("bytes","sha256")},"complete original input "+name)
        data[name]=raw
    need(set(data)==set(common.rational_codec.SHARED_NAMES),"all eight original shared files")
    extras=[]
    for field,name in (("baseline_evidence","ONE_COORDINATE_BASELINE.zip"),
                       ("interval_qualification","RANK_BALL18_QUALIFICATION.zip")):
        item=protocol[field];path=root/name
        need(item["name"]==name and path.is_file() and not path.is_symlink(),"fixed separate evidence role")
        raw=path.read_bytes()
        need(pin(raw)=={k:item[k] for k in ("bytes","sha256")},"complete evidence input "+name)
        extras.append(raw)
    return data,extras[0],extras[1]

def serial(value):
    if isinstance(value,F):return str(value)
    if type(value) is dict:return {k:serial(v) for k,v in value.items()}
    if type(value) in (list,tuple):return [serial(x) for x in value]
    return value

def check_counts(has_candidate,selection):
    required={
        "one_coordinate_baseline_bindings_started":1,"one_coordinate_baseline_bindings_completed":1,
        "saved_arithmetic_qualification_bindings":1,"saved_interval_qualification_bindings":1,
        "bound_baseline_finite_F64_head_words":196,"bound_baseline_original_F32_lift_checks":147,
        "shared_problem_load_completed":1,"shared_integer_decoder_calls":1,
        "original_rational_values_decoded":38483,
        "saved_old_constant_predicates_checked":11094,"saved_new_constant_predicates_checked":6022,
        "saved_fixed_B_trust_predicates_checked":16404,
        "coordinate_baseline_slack_calls":1,"coordinate_baseline_slack_pass_completed":1,
        "coordinate_baseline_F32_words_decoded":147,"coordinate_baseline_box_predicates":147,
        "coordinate_baseline_full196_norm_summands":196,"coordinate_baseline_radius_checks":1,
        "coordinate_baseline_Q147_objective_summands":147,
        "coordinate_baseline_rhs_storage_bound_checks":13165,"coordinate_baseline_original_slacks":13165,
        "baseline_slack_rationals_encoded":13165,"baseline_slack_parts_written":2,
        "complete_147_linear_family_passes":1,"complete_147_linear_family_passes_completed":1,
        "all_original_rows_in_family_analysis":13165,"logical_dense_row_coordinate_slots_covered":1935255,
        "exact_coordinate_remaining_radius_derivations":147,
        "complete_147_family_selection_calls":1,"complete_147_family_selection_completed":1,
        "analytic_coordinate_families_considered":147}
    need(all(COUNTS.get(k)==v for k,v in required.items()),"complete all147 original family accounting")
    n=selection["nonempty_families"]
    need(0<=n<=147 and COUNTS.get("implicit_one_coordinate_family_optima",0)==n
         and COUNTS.get("full_Q147_objective_scalar_replacements",0)==n,
         "all nonempty implicit parameter hypotheses are explicitly counted")
    one=1 if has_candidate else 0
    exact={"candidate_freeze_intents":one,"candidate_checkpoint_write_intents":one,
        "candidate_checkpoints_created":one,"candidate_storage_word_identity_checks":147*one,
        "F32_exact_F64_lifts":147*one,"actual_F32_to_F64_lift_word_checks":147*one,
        "stored_reloaded_head_word_checks":196*one,"stored_original_outer_box_coordinate_checks":147*one,
        "stored_candidate_L2_objective_summands":147*one,
        "final_exact_candidate_checks_started":one,"final_exact_candidate_checks_completed":one,
        "final_original_active_comparisons":13165*one,"final_original_old_active_comparisons":8865*one,
        "final_original_new_active_comparisons":4300*one,"final_head_radius_checks":one,
        "final_head_norm_summands":196*one}
    need(all(COUNTS.get(k,0)==v for k,v in exact.items()),"one-or-zero candidate and complete original posterior")
    need(COUNTS.get("selected_coordinate_storage_word_changes",0)<=one,"literal at most one changed coordinate")
    need(COUNTS.get("coordinate_baseline_Q_exact_forms",0)<=26330
         and COUNTS.get("coordinate_baseline_Q_exact_terms",0)<=1290170
         and COUNTS.get("final_Q_exact_dot_products",0)<=26330
         and COUNTS.get("final_Q_exact_dot_terms",0)<=1290170,"finite separately counted exact linear forms")
    need(COUNTS.get("original_nonzero_row_coordinate_pairs",0)<=1290170
         and COUNTS.get("original_nonzero_row_coordinate_pairs",0)+COUNTS.get("original_zero_row_coordinate_pairs",0)==1935255
         and COUNTS.get("exact_ratio_cross_comparisons",0)<=COUNTS.get("original_nonzero_row_coordinate_pairs",0),
         "logical complete coverage not confused with actual arithmetic")
    need(COUNTS.get("auxiliary_direct_rational_RN32_intents",0)==COUNTS.get("auxiliary_direct_rational_RN32_completed",0)
         ==COUNTS.get("auxiliary_RN32_neighbour_checks",0)<=588
         and COUNTS.get("ball_lower_binary_search_steps",0)<=147*32
         and COUNTS.get("ball_upper_binary_search_steps",0)<=147*32
         and COUNTS.get("exact_ball_squared_comparisons",0)<=147*71,
         "bounded complete rank/ball arithmetic including all auxiliary roundings")
    need(all(COUNTS[k]==0 for k in ("training_steps","solver_calls","native_target_calls","Actor_calls",
        "body_H_recomputations","belief_clip_sigmoid_calls","DP_calls","new_labels","witness_selection_calls",
        "common_compiler_calls","new_B_dot_products","native_projection_postcheck_calls",
        "Aq_training_products","AT_gradient_products","additional_parameter_roundings_after_selection")),
        "no additional training/native/model/rounding or changed witness")


def run(root,protocol,output,entry_wall0):
    global OUTPUT,WALL0
    OUTPUT,WALL0=Path(output),entry_wall0
    root=Path(root)
    need(protocol["scientific_key"]==KEY and protocol["draft_not_runnable"] is False
         and protocol["matrix_shape"]==[13165,147] and protocol["all_venues_combined_scientific_executions"]==1
         and protocol["maximum_candidates"]==1 and protocol["maximum_analytic_families"]==147
         and protocol["maximum_implicit_parameter_hypotheses"]==147
         and protocol["maximum_new_baseline_active_slacks"]==13165
         and protocol["all_original_constraint_checks_including_radius"]==46686
         and protocol["maximum_final_Q_exact_forms"]==26330 and protocol["maximum_final_Q_exact_terms"]==1290170
         and protocol["maximum_baseline_Q_exact_forms"]==26330 and protocol["maximum_baseline_Q_exact_terms"]==1290170
         and protocol["maximum_auxiliary_rational_roundings"]==588
         and protocol["maximum_final_scalar_roundings"]==0,"one complete finite F32 coordinate-family contract")
    need(all(protocol[k]==0 for k in ("training_steps","solver_calls","native_target_calls","Actor_calls",
        "DP_calls","body_H_recomputations","new_labels","witness_selection_calls","maximum_common_compilations",
        "native_projection_postcheck_calls"))
         and protocol["automatic_retry"] is False and protocol["problem_source"]=="completed_common_shared8"
         and protocol["candidate_selection"]=="complete original support<=1 F32 family union minimum squared L2 to fixed R3 q0; tie lowest coordinate, within-family RN-even"
         and protocol["failed_candidate_allows_alternative_family_or_support"] is False
         and protocol["reference_objective_cap_is_acceptance_condition"] is False
         and protocol["final_zero_rule"]=="preserve baseline zero word when numerically zero; otherwise selected zero is +0"
         and protocol["output_raw_cap_bytes"]==12582912 and protocol["collect_max_bytes"]==33554432,
         "fixed objective/domain/zero convention; no alternate support or retroactive old-segment acceptance")
    need(OUTPUT.is_dir() and not any(OUTPUT.iterdir()),"new isolated scientific directory")
    save("INTENT.json",{"scientific_key":KEY,"protocol_sha256":protocol["_original_sha256"],
        "complete_analytic_families":147,"maximum_implicit_family_hypotheses":147,
        "maximum_new_checkpoint_files":1,"new_baseline_slacks":13165,"support_at_most":1,
        "original46686_unchanged":True,"all_prior_rejections_and_costs_preserved":True,
        "new_gradient_training_native_or_Actor_calls":0})
    result={"scientific_key":KEY,"scientific_completed":False,"candidate":None,
        "complete_family_union_analyzed":False,"complete_family_union_empty":None,
        "exact_original46686_passed":None,"stored_original_outer_box_passed":None,
        "original_contract_and_parameter_domain_passed":None,
        "family_L2_optimum_supported_by_stored_final_gate":False}
    code,denials,science_denials=2,[],[]
    try:
        with Stage("source_inputs_runtime_and_completed_baseline_binding"):
            limits_before=runtime_guard.limits()
            science_denials=forbid_extra_science()
            guard,denials=runtime_guard.runtime_denials_and_inventory()
            save("RUNTIME_GUARD.json",guard)
            data,evidence,qualification=read_inputs(root,protocol)
            verify_sources(protocol)
            baseline_words,baseline_model,baseline_raw,expected_failed,binding=coordinate_binding.bind(
                evidence,qualification,data,protocol,COUNTS,budget)
            save("COMPLETED_BASELINE_AND_QUALIFICATION_BINDING.json",binding)
            result["fixed_baseline_model"]=binding["baseline_model"]
            result["baseline_original_failure_count"]=binding["baseline_original_failure_count"]
            result["baseline_rejected_status_preserved"]=True
            result["historical_native_costs_preserved"]=binding["historical_native_costs_preserved"]
            result["old_anchor_reference_objective_cap_passed"]=binding["reference_objective_cap_passed"]
            budget("before_numpy_import")
            import numpy as np
            before=profile(np);save("ACTUAL_NUMERIC_PROFILE_BEFORE.json",before)
        with Stage("same_shared_decode_and_original_scalar_predicates"):
            compiled=common.load_problem(np,data,protocol,COUNTS,budget)
            need(compiled["report"]==binding["common_report"],"same unchanged common source problem")
            save("SHARED_SOURCE_DECODE_RESULT.json",compiled["decoder_report"])
            save("FIXED_CONSTANT_AND_B_TRUST_RESULT.json",compiled["fixed_gate_report"])
            save("ADMITTED_COMMON_COMPILE_RESULT.json",compiled["report"])
        with Stage("new_complete_baseline_slacks_and_parameter_domain"):
            base=linear_coordinate_families.baseline_slacks(compiled,baseline_words,expected_failed,COUNTS,budget)
            baseline_report=linear_coordinate_families.retain_baseline_slacks(
                compiled,base,COUNTS,save,write_bytes,OUTPUT)
            result["baseline_slack_result"]=baseline_report
            # The complete saved slack output is retained before this identity gate.
            need(base["expected_failed_binding_matches"],"all actual original baseline failed-row identities recur")
        with Stage("all147_complete_original_linear_family_intersections"):
            linear=linear_coordinate_families.complete_linear_families(compiled,base,COUNTS,budget)
            save("ALL_147_LINEAR_FAMILY_RESULTS.json",{"families":serial(linear),
                "all147_original_families_classified":True,
                "bounds_of_early_empty_family_may_be_partial_but_empty_witness_is_final":True,
                "unchanged_original_positive_margins":True})
        with Stage("complete_F32_ball_intervals_and_all147_family_optima"):
            selection=linear_coordinate_families.choose_complete_one_coordinate_family(
                compiled,base,linear,baseline_words,COUNTS,budget)
            save("ALL_147_F32_FAMILY_RESULTS.json",serial(selection))
            has_candidate=selection["winner"] is not None
            result["complete_family_union_analyzed"]=True
            result["complete_family_union_empty"]=not has_candidate
            result["analytic_families_considered"]=147
            result["implicit_family_parameter_hypotheses"]=selection["nonempty_families"]
            result["selected_family_optimum"]=serial(selection["winner"])
            save("SELECTED_ONE_COORDINATE_PLAN.json",{
                "complete_original_F32_family_union_analyzed":True,"support_at_most":1,
                "analytic_families_considered":147,
                "implicit_parameter_hypotheses":selection["nonempty_families"],
                "selected":serial(selection["winner"]),"empty":not has_candidate,
                "objective":"exact complete147 squared L2 from unchanged R3 q0",
                "cross_family_tie":"lowest coordinate ID","within_family_tie":"nearest-even numeric rank",
                "no_full_Q_or_NDU_global_optimality_claimed":True,
                "no_larger_support_or_alternate_point_after_failure":True})
        if has_candidate:
            with Stage("one_selected_coordinate_storage_full147_lift_and_full196_reload"):
                theta,candidate,domain=freeze_coordinate_candidate.freeze(
                    np,compiled,baseline_model,baseline_words,baseline_raw,selection,
                    COUNTS,budget,save,write_bytes,OUTPUT)
                result["candidate"]=candidate
                result["stored_original_outer_box_passed"]=domain["stored_original_outer_box_passed"]
                result["actual_changed_Q_storage_coordinates"]=domain["actual_changed_Q_storage_coordinates"]
                result["stored_squared_L2_from_R3_q0_exact"]=domain["stored_squared_L2_distance_from_R3_q0_exact"]
                result["same_stored_Q147_as_fixed_baseline"]=domain["same_stored_Q147_as_fixed_baseline"]
            with Stage("single_original46686_independent_exact_posterior"):
                exact=exact_shared_final.check(compiled,theta,COUNTS,budget)
                save("EXACT_ORIGINAL46686_RESULT.json",exact)
                result["exact_original46686_passed"]=exact["passed"]
                result["original_contract_and_parameter_domain_passed"]=(
                    exact["passed"] and domain["stored_original_outer_box_passed"])
                result["family_L2_optimum_supported_by_stored_final_gate"]=result["original_contract_and_parameter_domain_passed"]
                result["original_active_failure_count"]={"old":len(exact["old_failed_indices"]),
                                                        "new":len(exact["new_failed_indices"])}
        else:
            result["no_candidate_original_posterior_was_run"]=True
            save("NO_CANDIDATE_COMPLETE_EMPTY_FAMILY_RESULT.json",{
                "complete_original_F32_family_union_empty":True,"support_at_most":1,
                "analytic_families_considered":147,"implicit_parameter_hypotheses":0,
                "candidate_checkpoints_created":0,"final_original46686_evaluations":0,
                "does_not_exclude_two_coordinate_or_full_Q_or_value_feasibility":True,
                "does_not_authorize_support_expansion":True})
        with Stage("complete_source_input_profile_and_count_integrity"):
            d2,e2,q2=read_inputs(root,protocol)
            need(d2==data and e2==evidence and q2==qualification,"all original input bytes unchanged")
            verify_sources(protocol)
            need(runtime_guard.limits()==limits_before,"unchanged finite resource envelope")
            after=profile(np);save("ACTUAL_NUMERIC_PROFILE_AFTER.json",after)
            need(after==before and not denials and not science_denials,"unchanged actual numeric profile and no forbidden work")
            check_counts(has_candidate,selection)
            budget("complete_single_coordinate_family_diagnostic",147)
        result["scientific_completed"]=True
        if not has_candidate:
            result["status"]="COMPLETE_ORIGINAL_F32_SUPPORT1_FAMILY_UNION_EMPTY"
        elif result["original_contract_and_parameter_domain_passed"]:
            result["status"]="SINGLE_COORDINATE_F32_ORIGINAL_CONTRACT_PASSED"
        else:
            result["status"]="SINGLE_COORDINATE_F32_ORIGINAL_CONTRACT_REJECTED"
        result["input_source_pins_unchanged"]=True
        code=0
    except BaseException as error:
        result.update(status="FAILED_WITH_RETAINED_PREFIX",error_type=type(error).__name__,
                      error=str(error),traceback=traceback.format_exc())
    result.update(exit_code=code,counts=dict(COUNTS),stage_costs=STAGES,last_observed_stage=dict(LAST),
        process_CPU_seconds=time.process_time(),worker_increment_CPU_seconds=time.process_time()-CPU0,
        wall_seconds=time.monotonic()-WALL0,maxrss_KiB=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
        Python_denial_attempts=denials,extra_science_denial_attempts=science_denials,
        exact_baseline_and_final_linear_form_costs_are_counted=True,
        old25_and_new18_functional_cases_repeated=False,gradient_training=False,
        global_full_Q_or_NDU_optimality_claimed=False,actual_Actor_quality_qualified=False,
        NDU_or_root_value_qualified=False,OOS_qualified=False,deployment_eligible=False,
        automatic_retry=False,reference_objective_cap_is_acceptance_condition=False,
        prior_segment_rejection_and_no_further_t_rule_preserved=True,
        failure_or_empty_union_allows_larger_support=False,
        cost_scope="whole process CPU includes imports and partial blocks; entry/archive closing and outer costs separate")
    result["retained_outputs"]=[{"path":f.name,**pin(f.read_bytes())} for f in sorted(OUTPUT.iterdir()) if f.is_file()]
    saved=save("RESULT.json",result)
    print(json.dumps({"scientific_key":KEY,"scientific_completed":result["scientific_completed"],
        "status":result["status"],"exit_code":code,"counts":COUNTS,"RESULT":saved},sort_keys=True),flush=True)
    return code
