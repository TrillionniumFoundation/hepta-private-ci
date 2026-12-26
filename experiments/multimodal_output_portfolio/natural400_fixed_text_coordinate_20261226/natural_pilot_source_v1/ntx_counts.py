"""Complete fixed paid-call matrix, plus original returned primitive prefixes."""
PHASE="natural_text_single_position"
def expected_roles(candidate=True):
    roles={"text_preflight":1,"bank_construct":1,"bank_observations":1,
      "text_input_geometry":1,"tree_forward":2,"input_forward":2,"q_initial":2,
      "composed_forward":2,"readout_forward":2,"actor":2,"emit_all":2,"compose":16,
      "serialize":64,"decode":192,"memory_admit":32,"bank_targets":1,"score_tree":2,
      "score_leaf":16,"conditional_actual":16,"objective_actual":2,"text_baseline_check":1,
      "text_input_binding":1,"text_exact_and_f64_proposal":1,"text_materialize":1,
      "head_owner":1,"core_owner":1,"text_strict_interval_gate":1,
      "text_candidate_checks":1,"bank_postcheck":1}
    if not candidate:
        for name in ("tree_forward","input_forward","q_initial","composed_forward","readout_forward",
                     "actor","emit_all","score_tree","objective_actual"):roles[name]=1
        for name in ("compose","score_leaf","conditional_actual"):roles[name]=8
        roles["serialize"]=32;roles["decode"]=128
        for name in ("text_materialize","head_owner","core_owner","text_strict_interval_gate","text_candidate_checks"):
            del roles[name]
    return roles

def report(meter,before,post,proposal,retainer,interval):
    candidate=proposal["selected_code"] is not None
    roles=expected_roles(candidate)
    n=16 if candidate else 8
    actual={k.split(":",1)[1]:v for k,v in meter.calls.items() if k.startswith(PHASE+":")}
    wanted={k:{"requested":v,"attempted":v,"returned":v,"failed":0,"refused_before_call":0}
            for k,v in roles.items()}
    retained={k.split(":",1)[1]:v for k,v in meter.retained_by_role.items() if k.startswith(PHASE+":")}
    measured={k:v-before.get(k,0) for k,v in meter.measured.items()}
    wantmeasured={"c0_scalar_forwards_returned":0,"c0_scalar_reverses_returned":0,
      "qvi_step_examples_returned":0,"complete_head_examples_returned":n,
      "complete_tree_examples_returned":n,"conditional_exp_terms_returned":n,
      "actual_objective_exp_terms_returned":n}
    observations=retainer.snapshot()
    expected_primitives={"exp_attempts":760,"exp_returns":760,"fsum_attempts":95,"fsum_returns":95}
    checks={"actual_roles":actual==wanted,"every_call_return_acknowledged":retained==roles,
      "actual_physics_and_objective":measured==wantmeasured,
      "all8_tables_and95_scores":proposal["exact_cohort"]["table_returns"]==8 and
          proposal["exact_cohort"]["candidate_returns"]==95,
      "proposal_primitive_counts":proposal["primitive_counts"]==expected_primitives,
      "proposal_retained_callbacks":observations["callbacks_entered"]==1919 and
          observations["captures_acknowledged"]==1919 and
          observations["returned_values_observed_at_callback"]["exp_returns"]==760 and
          observations["returned_values_observed_at_callback"]["fsum_returns"]==95 and
          observations["returned_values_observed_at_callback"]["distance_returns"]==8,
      "strict_gate_branch":(interval is None if not candidate else
          interval["enclosures_requested"]==26 and interval["enclosures_returned"]==26
          and interval["series_steps_returned"]==832),
      "train_only":post is not None and post["target_reads"]==32 and post["new_foundation_forwards"]==0
          and all(r["index"] in range(8,16) for r in post["reads"]),
      "no_logging_errors":not meter.logging_errors,"no_open_calls":not meter.stack}
    return {"passed":all(checks.values()),"checks":checks,"phase":PHASE,
      "actual_calls":actual,"expected_calls":wanted,"measured_delta":measured,
      "proposal_primitive_counts":proposal["primitive_counts"],
      "proposal_retention":observations,"interval_counts":None if interval is None else {
        "enclosures_returned":interval["enclosures_returned"],
        "series_steps_returned":interval["series_steps_returned"],
        "directed_divisions_returned":interval["directed_divisions_returned"]},
      "branch":"candidate" if candidate else "incumbent",
      "static_batches":2 if candidate else 1,"generated_examples":n,"generated_payloads":4*n,
      "modality_head_examples":4*n,"abstract_static_path_work":15*n,
      "new_qvi_ticks":0,"new_C0":0,"new_VJP":0,"new_foundation":0,
      "new_eval_semantic_reads":0,"new_QP_solves":0,
      "counts_are_not_all_flops_libm_or_elapsed_cost":True}
