"""One fixed residual candidate and one alpha-zero control; never a new LP/DP."""
import hashlib
import struct

def need(ok, why):
    if not ok:
        raise ValueError(why)

def pin(raw):
    return {"bytes":len(raw),"sha256":hashlib.sha256(raw).hexdigest()}

def run_problem(body, evidence, core, counts, budget, fenv_sample, core_pin):
    targets=body["targets"]
    target_set=set(targets)
    xrows,qrows,legal=body["x85"],body["q6"],body["legal"]
    evidence.json("INPUT_BINDING.json",body["binding"])
    evidence.event("PREPASS_ENTER",{"fixed_target_rows":list(targets),"gate_calls":4})
    direction=core.decode_words(body["direction_raw"],86,counts,"prepass_direction_F64_words")
    target_rows=[];prepass_words={}
    for name in ("PREPASS_TRACE171.f64le","PREPASS_GATES.f64le"):
        evidence.start(name)
    for i in targets:
        budget()
        z,trace=core.dot85(direction,xrows[i],counts)
        evidence.append("PREPASS_TRACE171.f64le",trace)
        rawz=struct.pack("<d",z)
        evidence.append("PREPASS_GATES.f64le",rawz)
        prepass_words[i]=rawz
        target_rows.append({"legal":legal[i],"parent_q6":qrows[i],"gate":z})
    for name in ("PREPASS_TRACE171.f64le","PREPASS_GATES.f64le"):
        evidence.finish(name)
    fenv_sample("after_four_gate_prepass")
    alpha,k,rho,scale_records=core.choose_scale(target_rows,counts)
    evidence.json("SCALE_SELECTION.json",{
        "targets":list(targets),"alpha_word":format(core.bits_of(alpha),"016x"),
        "k":k,"rho":rho,"records":scale_records,
        "selection_family":"minimal finite 2**k with integer k>=0",
        "directions_considered":1,"additional_scale_after_failure":False})
    params=body["direction_raw"]+struct.pack("<d",alpha)
    control=body["direction_raw"]+bytes(8)
    core.tick(counts,"candidate_payloads_serialized")
    core.tick(counts,"control_payloads_serialized")
    evidence.save("RESIDUAL_PARAMETERS.f64le",params)
    core.tick(counts,"candidate_payloads_saved")
    evidence.save("CONTROL_PARAMETERS.f64le",control)
    core.tick(counts,"control_payloads_saved")
    common={"schema":"hepta.saved-parent-f64-residual-relu.v1",
        "parent_checkpoint":pin(body["parent_model_raw"]),
        "operator_source":core_pin,
        "inputs":{"x85":"one raw little-endian85-word vector",
                  "parent_q6":"one raw six-word parent output"},
        "output":"six raw little-endian F64 words",
        "changed_action":1,"changed_action_name":"WAIT",
        "runtime_state_ID_dependency":False,
        "active_additional_parameters":87,"parameter_bytes":696,
        "original_parent_width":48,"mixed_activation_width":49,
        "dense_counterpart_parameters":4414,"full_parent_parameters":4324,
        "old_head196_R4_or_fixedH46686_admission":False,
        "new_value_DP_or_all177_qualification":False}
    candidate_model={**common,"parameters":{"name":"RESIDUAL_PARAMETERS.f64le",**pin(params)},
                     "role":"unique candidate after four-point fixed scaling"}
    control_model={**common,"parameters":{"name":"CONTROL_PARAMETERS.f64le",**pin(control)},
                   "role":"same-structure alpha=+0 control; same gate work"}
    evidence.json("RESIDUAL_MODEL.json",candidate_model)
    evidence.json("CONTROL_MODEL.json",control_model)
    evidence.event("PARAMETERS_FROZEN",{"candidate":pin(params),"control":pin(control),
                                      "candidate_count":1,"control_count":1})

    # Control is evaluated first. Its complete 597 signed-error checks are a
    # precondition for entering the actual candidate stage, never a scale search.
    # If this fixed precondition fails, retain all control rows and skip the
    # candidate; never change u, alpha, target set, or numerical profile.
    cd,ca=core.load_parameters(evidence.readback("CONTROL_PARAMETERS.f64le",control),counts)
    exact_direction=core.exact_direction(body["direction_raw"],counts)
    fenv_sample("before_control597")
    evidence.event("CONTROL_ENTER",{"rows":597,"uses_serialized_loaded_parameters":True})
    control_actions=bytearray()
    control_traces=[]
    control_gates=[]
    gate_bad=[]
    trace_streams=("CONTROL_TRACE171.f64le","CONTROL_Q6.f64le","CONTROL_ACTIONS.u8")
    for name in trace_streams:evidence.start(name)
    for i in range(597):
        budget()
        q,z,trace=core.forward(cd,ca,xrows[i],qrows[i],counts)
        # Preserve returned raw outputs before any downstream comparison.
        evidence.append(trace_streams[0],trace)
        evidence.append(trace_streams[1],q)
        action=core.first_legal(q,legal[i],counts)
        evidence.append(trace_streams[2],bytes((action,)))
        control_actions.append(action);control_traces.append(trace)
        control_gates.append(struct.pack("<d",z))
        total,S,E=core.exact_bound(exact_direction,xrows[i],counts)
        actual=core.fraction_word(core.bits_of(z),counts)
        error=abs(actual-total)
        core.tick(counts,"exact_error_subtractions")
        margin=total if i in target_set else -total
        if i not in target_set:core.tick(counts,"exact_protected_margin_negations")
        checks={
            "exact_signed_margin_positive":margin>0,
            "strict_error_bound_below_signed_margin":margin>E,
            "actual_absolute_error_within_bound":error<=E,
            "actual_gate_has_required_strict_sign":z>0.0 if i in target_set else z<0.0,
            "control_preserves_parent_Q_raw":q==qrows[i],
            "four_prepass_gate_word_equal":i not in prepass_words or
                                           prepass_words[i]==control_gates[-1]}
        core.tick(counts,"gate_qualification_comparisons",6)
        if not all(checks.values()):gate_bad.append({"row":i,"checks":checks})
        evidence.row("GATE_BOUND",i,{
            "row":i,"target":i in target_set,"actual_gate_word":format(core.bits_of(z),"016x"),
            "signed_exact_margin":margin,"absolute_sum_S":S,
            "gamma171_S_plus_subnormal_error_bound":E,"actual_absolute_error":error,
            "parent_and_control_action":action,"checks":checks})
        if (i+1)%24==0:evidence.sync_streams(trace_streams)
    for name in trace_streams:evidence.finish(name)
    for case in body["cases"]:
        start,n=case["global_start"],case["states"]
        need(pin(bytes(control_actions[start:start+n]))==case["expected_parent_actions"],
             "actual alpha0 first-legal actions equal saved original actor actions")
    fenv_sample("after_control597")
    evidence.json("GATE_QUALIFICATION_SUMMARY.json",{
        "rows_completed":597,"bad_rows":gate_bad,"passed":not gate_bad,
        "strict_error_bound_and_actual_sign_both_required":True,
        "exact_dots_are_new597_diagnostics":True,
        "original_real_LP_margin_proof_not_recomputed_by_a_solver":True,
        "original_Actor_or_feature_reconstruction_calls":0})
    if gate_bad:
        return {"status":"FIXED_RESIDUAL_GATE_QUALIFICATION_FAILED",
                "passed":False,"science_completed":True,
                "candidate_constructed":True,"candidate_forward_stage_entered":False,
                "control_rows":597,"candidate_rows":0,"gate_bad_rows":gate_bad,
                "no_changed_scale_or_direction":True}

    d,a=core.load_parameters(evidence.readback("RESIDUAL_PARAMETERS.f64le",params),counts)
    fenv_sample("before_candidate597")
    evidence.event("CANDIDATE_ENTER",{"rows":597,"uses_serialized_loaded_parameters":True})
    candidate_actions=bytearray();bad_rows=[]
    streams=("CANDIDATE_TRACE171.f64le","CANDIDATE_Q6.f64le","CANDIDATE_ACTIONS.u8")
    for name in streams:evidence.start(name)
    scale_by_row=dict(zip(targets,scale_records))
    for i in range(597):
        budget()
        q,z,trace=core.forward(d,a,xrows[i],qrows[i],counts)
        evidence.append(streams[0],trace)
        evidence.append(streams[1],q)
        action=core.first_legal(q,legal[i],counts)
        evidence.append(streams[2],bytes((action,)))
        candidate_actions.append(action)
        expected=1 if i in target_set else control_actions[i]
        checks={
            "all171_gate_words_equal_control":trace==control_traces[i],
            "gate_word_equal_control":struct.pack("<d",z)==control_gates[i],
            "unchanged_five_Q_words":q[:8]==qrows[i][:8] and q[16:]==qrows[i][16:],
            "unchanged_Belief_terminal_words":q[32:48]==qrows[i][32:48],
            "all_protected_Q_words_preserved":i in target_set or q==qrows[i],
            "expected_first_legal_action":action==expected}
        if i in target_set:
            q1word=struct.unpack("<Q",q[8:16])[0]
            q1=core.fraction_word(q1word,counts)
            n=core.fraction_word(scale_by_row[i]["strict_successor_word"],counts)
            checks["stored_target_score_reaches_strict_successor"]=q1>=n
            core.tick(counts,"actual_target_strict_successor_checks")
        core.tick(counts,"paired_row_boolean_checks",len(checks))
        if not all(checks.values()):bad_rows.append({"row":i,"checks":checks})
        evidence.row("PAIRED_ROWS",i,{
            "row":i,"target":i in target_set,"parent_control_action":control_actions[i],
            "candidate_action":action,"desired_action":expected,
            "candidate_Q6_sha256":hashlib.sha256(q).hexdigest(),"checks":checks})
        if (i+1)%24==0:evidence.sync_streams(streams)
    for name in streams:evidence.finish(name)
    fenv_sample("after_candidate597")
    expected_counts={
        "gate_calls":1198,"gate_F64_multiplications":101830,"gate_F64_additions":103028,
        "residual_forward_calls":1194,"residual_F64_multiplications":4,
        "residual_F64_additions":4,"parent_Q_raw_returns":1190,
        "active_residual_returns":4,"actual_parameter_loads":2,
        "scale_selections":1,"exact_bound_rows":597,"exact_gate_products":50745,
        "exact_gate_sum_additions":51342,"exact_absolute_sum_additions":51342,
        "exact_error_bound_products":597,"exact_error_bound_additions":597,
        "exact_error_subtractions":597,"first_legal_decisions":1194}
    count_match={name:counts.get(name,0)==value for name,value in expected_counts.items()}
    policy_checks={
        "old33_all319_original_actions":bytes(candidate_actions[:319])==bytes(control_actions[:319]),
        "iid00_exact_saved_restore_policy":bytes(candidate_actions[319:])==body["target_policy"]}
    passed=not bad_rows and all(count_match.values()) and all(policy_checks.values())
    summary={"passed":passed,"control_rows":597,"candidate_rows":597,
        "gate_bad_rows":gate_bad,"paired_bad_rows":bad_rows,
        "policy_checks":policy_checks,"expected_named_counts":expected_counts,
        "named_count_matches":count_match,"candidate":candidate_model,"control":control_model,
        "parameter_payload":pin(params),"control_payload":pin(control),
        "new_weight_or_capacity_candidates":1,"same_structure_controls":1,
        "new_gate_calls":1198,"original_Actor_body_head_calls":0,
        "new_LP_DP_training_calls":0,"unchanged_original_checkpoint":pin(body["parent_model_raw"]),
        "fixed_law_value_implication_requires_the_separate_saved_causal_and_dominance_results":True,
        "global_NDU_or_original48width_or_old196budget_claimed":False}
    evidence.json("PAIRED_SUMMARY.json",summary)
    return {"status":"SAVED597_RESIDUAL_RELU_AND_ZERO_CONTROL_PASSED" if passed
                    else "SAVED597_RESIDUAL_RELU_POSTERIOR_FAILED",
            "passed":passed,"science_completed":True,
            "candidate_constructed":True,"candidate_forward_stage_entered":True,
            **summary}

