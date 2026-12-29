"""Successful matrix for the one fixed composition; actual prefixes remain authoritative."""
PHASE = "accepted_text_image_combination"
ROLES = {
    "tree_forward":2,"input_forward":2,"q_initial":2,"composed_forward":2,
    "readout_forward":2,"actor":2,"emit_all":2,"compose":16,"serialize":64,"decode":192,
    "score_tree":2,"score_leaf":16,"conditional_actual":16,"objective_actual":2,
    "memory_admit":32,"bank_construct":1,"bank_observations":1,"bank_targets":1,"bank_postcheck":1,
    "combined_preflight":1,"combined_observations":1,"combined_materialize":1,
    "head_owner":1,"core_owner":1,"combined_references":1,"text_current_check":1,
    "combined_candidate_check":1,"combined_real_gate":1}
RESTORATION = {"c0_adapter_construct":1,"input_owner":3,"head_owner":3,"core_owner":3}
MEASURED = {"c0_scalar_forwards_returned":0,"c0_scalar_reverses_returned":0,
    "qvi_step_examples_returned":0,"complete_head_examples_returned":16,
    "complete_tree_examples_returned":16,"conditional_exp_terms_returned":16,
    "actual_objective_exp_terms_returned":16}

def expected_calls():
    return {phase+":"+role:{"requested":n,"attempted":n,"returned":n,"failed":0,"refused_before_call":0}
        for phase,roles in ((PHASE,ROLES),("restoration",RESTORATION)) for role,n in roles.items()}

def report(meter, post, callback_start, certificate, interval_prefixes):
    actual=meter.record(); expected=expected_calls()
    completed=[row["prefix"]["answer"] for row in interval_prefixes if "label" in row]
    checks={"all_actual_calls":actual["calls"]==expected,
        "all_returns_acknowledged":actual["retained_by_role"]=={k:v["returned"] for k,v in expected.items()},
        "all_measured_returns":actual["measured_after_complete_retention"]==MEASURED,
        "no_unreported_arithmetic_program":actual["arithmetic"]=={},
        "no_logging_errors":actual["logging_errors"]==[],"no_open_calls":actual["open_call_ids"]==[],
        "no_C0_callbacks":meter.c0_records[callback_start:]==[],
        "train_only":post is not None and post["target_reads"]==32 and post["new_foundation_forwards"]==0
            and all(row["index"] in range(8,16) for row in post["reads"]),
        "all26_enclosures_and_aggregate_saved":len(interval_prefixes)==27 and len(completed)==26
            and all(row is not None for row in completed)
            and interval_prefixes[-1].get("operation")=="complete_or_partial_real_CE_gate"
            and interval_prefixes[-1].get("result")==certificate,
        "fixed26_by32_series":certificate["enclosures_requested"]==26
            and certificate["enclosures_returned"]==26 and certificate["series_steps_returned"]==832,
        "actual_integer_divisions_consistent":certificate["directed_divisions_returned"]==
            sum(row["directed_divisions_returned"] for row in completed)
            and 1768<=certificate["directed_divisions_returned"]<=1818,
        "no_float_interval_exp":certificate["math_exp_calls"]==0 and certificate["math_log_calls"]==0}
    return {"passed":all(checks.values()),"checks":checks,"actual":actual,"expected_calls":expected,
        "actual_interval_prefixes":len(interval_prefixes),"actual_enclosures":len(completed),
        "actual_directed_divisions":certificate["directed_divisions_returned"],
        "actual_interval_series_steps":certificate["series_steps_returned"],
        "complete_static_batches":2,"complete_static_examples":16,"four_modality_payloads":64,
        "paid_static_path_units_sum":240,"tariff_not_measured_runtime":True,
        "planned_counts_do_not_replace_failure_prefix":True}
