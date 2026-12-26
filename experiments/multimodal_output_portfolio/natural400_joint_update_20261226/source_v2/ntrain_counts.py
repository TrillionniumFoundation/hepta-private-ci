"""Predetermined complete call roles; observed prefixes never become planned counts."""
EXPECTED={
 "c0_adapter_construct":1,"frozen_C_train_recovery":1,"frozen_C_eval_recovery":1,
 "input_owner":5,"head_owner":5,"core_owner":5,"complete_checkpoint":6,
 "historical_static_report":1,"bank_observations":2,"bank_targets":2,"bank_postcheck":1,
 "tree_forward":42,"input_forward":42,"q_initial":42,"composed_forward":442,
 "readout_forward":442,"actor":442,"kernel_forward":200,"q_rollout":400,"q_step":6400,
 "emit_all":42,"compose":1232,"serialize":4928,"decode":9984,"memory_admit":64,
 "score_tree":42,"score_leaf":1232,"conditional_actual":1232,"objective_actual":42,
 "c0_forward":240,"pool_actual":10,"hard_report":10,"gaussian_block":32,
 "proposal_pair":168,"proposal_compose":336,"proposal_output_bars":168,
 "objective_proposal":4,"pool_proposal":1,"objective_cotangents":4,
 "tree_pullback":4,"head_pullback":84,"readout_pullback":84,"kernel_pullback":40,
 "q_pullback":80,"q_initial_pullback":4,"input_pullback":4,
 "flatten_complete_gradient":4,"pool_complete_gradient":1,"block_normalized_proposal":1,
 "proposed_parameters":3,"hard_trial_gate":6,"complete_hard_menu":1}
MEASURED={"c0_scalar_forwards_returned":480,"qvi_step_examples_returned":12800,
 "complete_head_examples_returned":896,"complete_tree_examples_returned":96,
 "conditional_exp_terms_returned":1232,"actual_objective_exp_terms_returned":896}
BANK={"observation":64,"embedding":16,"encoder-record":64,"encoder-vectors":64,"reward-target":64}

def totals(record):
    result={}
    for key,row in record["calls"].items():
        label=key.split(":",1)[1]
        total=result.setdefault(label,{k:0 for k in row})
        for key,value in row.items():total[key]+=value
    return result

def check(m,phase):
    if phase not in ("restore","feasible"):raise ValueError("Declared original hard phase")
    expected=dict(EXPECTED)
    if phase=="feasible":expected["c0_reverse"]=40
    measured={**MEASURED,"c0_scalar_reverses_returned":80 if phase=="feasible" else 0}
    actual=m.record();observed=totals(actual);mismatch={}
    for name in set(expected)|set(observed):
        want={k:(expected.get(name,0) if k in ("requested","attempted","returned") else 0)
              for k in ("requested","attempted","returned","failed","refused_before_call")}
        if observed.get(name)!=want:mismatch[name]={"expected":want,"actual":observed.get(name)}
    bank={}
    for row in m.bank_events:
        if row["operation"]=="bank_read" and row["phase"]=="returned":
            bank[row["kind"]]=bank.get(row["kind"],0)+1
    capture_counts={k:r["returned"] for k,r in actual["calls"].items() if r["returned"]}
    evidence={"actual_call_totals":observed,"expected_calls":expected,"mismatches":mismatch,
        "actual_measured":dict(m.measured),"expected_measured":measured,
        "actual_bank_reads":bank,"expected_bank_reads":BANK,
        "observed_phase":phase,"actual_counts":actual,
        "new_dynamic_N2_trees":20,"new_static_N2_trees":20,"new_static_N8_trees":2,
        "new_training_trees":33,"new_eval_trees":9,"original_qualifications_replayed":0,
        "fixed_parameter_trials":3,"physical_VJPs":4,"initial_VJPs":4,
        "all_call_costs_include_rejected_and_unchanged_candidates":True}
    m.keep("complete_training_matrix_before_assert",evidence)
    if (mismatch or m.measured!=measured or bank!=BANK or actual["logging_errors"]
        or actual["open_call_ids"] or actual["retained_by_role"]!=capture_counts
        or m.ops!={"batch_word_comparison_attempted":30,"batch_word_comparison_returned":30}):
        raise AssertionError("Actual bounded training matrix, retention or bank order differs")
    return evidence
