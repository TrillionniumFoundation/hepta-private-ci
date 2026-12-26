"""Declared operator matrix. Mathematical named counts remain separate."""
PHASE="natural_shared_text_real8"

def roles(*,rounded,candidate):
    n=2 if candidate else 1
    result={"shared_preflight":1,"shared_observations":1,"shared_geometry":1,
        "shared_current_reference":1,"shared_current_check":1,"shared_features":1,
        "shared_labels":1,"shared_text_distance_table":8,"shared_exact_plan":1,
        "bank_construct":1,"bank_observations":1,"bank_targets":1,"bank_postcheck":1,
        "tree_forward":n,"input_forward":n,"q_initial":n,"composed_forward":n,
        "readout_forward":n,"actor":n,"emit_all":n,"compose":8*n,
        "serialize":32*n,"decode":64*n+64,"memory_admit":32,
        "score_tree":n,"score_leaf":8*n,"conditional_actual":8*n,"objective_actual":n}
    if rounded:result["shared_rounded_plan"]=1
    if candidate:
        result.update({"shared_materialize":1,"head_owner":1,"core_owner":1,
                       "shared_strict_interval":1,"shared_candidate_checks":1})
    return result

def measured(candidate):
    n=16 if candidate else 8
    return {"c0_scalar_forwards_returned":0,"c0_scalar_reverses_returned":0,
        "qvi_step_examples_returned":0,"complete_head_examples_returned":n,
        "complete_tree_examples_returned":n,"conditional_exp_terms_returned":n,
        "actual_objective_exp_terms_returned":n}

def report(meter,before,post,*,rounded,candidate,labels,interval,construction):
    expected=roles(rounded=rounded,candidate=candidate)
    wanted={k:{"requested":v,"attempted":v,"returned":v,"failed":0,"refused_before_call":0}
            for k,v in expected.items()}
    actual={k.split(":",1)[1]:v for k,v in meter.calls.items() if k.startswith(PHASE+":")}
    retained={k.split(":",1)[1]:v for k,v in meter.retained_by_role.items() if k.startswith(PHASE+":")}
    delta={k:v-before.get(k,0) for k,v in meter.measured.items()}
    checks={"actual_calls":actual==wanted,"all_returns_retained":retained==expected,
        "actual_physical_rows":delta==measured(candidate),
        "eight_exact_tables":labels["table_returns"]==8 and labels["ascii_label_comparisons"]==752,
        "bounded_DP":0<=labels["dp_cells"]<=8*62*63,
        "construction_call_count":len(construction.calls)==1+int(rounded),
        "interval_branch":interval is None if not candidate else
            interval["enclosures_requested"]==26 and interval["enclosures_returned"]==26
            and interval["series_steps_returned"]==832,
        "no_logging_errors":not meter.logging_errors,"no_open_calls":not meter.stack,
        "train_only":post is not None and post["target_reads"]==32 and
            post["new_foundation_forwards"]==0 and all(r["index"] in range(8,16) for r in post["reads"])}
    return {"passed":all(checks.values()),"checks":checks,"expected_roles":expected,
        "actual_calls":actual,"measured_delta":delta,"rounded_called":rounded,
        "candidate_generated":candidate,"static_batches":1+int(candidate),
        "all_label_DP_cells":labels["dp_cells"],"mathematical_stage_returns":len(construction.stages),
        "new_C0":0,"new_QVI_ticks":0,"new_VJP":0,"new_eval_reads":0,
        "counts_not_total_FLOPs_or_storage_work":True}
