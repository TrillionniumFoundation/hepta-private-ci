"""Actual-call matrix for one fixed solver and at most two paid static8 cohorts."""
PHASE="natural_shared_margin_real8"

def roles(candidate,dual):
    n=1+int(candidate)
    result={"margin_preflight":1,"margin_observations":1,"margin_geometry":1,
        "margin_current_reference":1,"margin_current_check":1,"margin_features":1,
        "margin_current_words":1,"margin_current_certificate":1,
        "margin_current_certificate_actual":1,"margin_LP_problem":1,"margin_LP_once":1,
        "margin_LP_inspection":1,
        "bank_construct":1,"bank_observations":1,"bank_targets":1,"bank_postcheck":1,
        "tree_forward":n,"input_forward":n,"q_initial":n,"composed_forward":n,
        "readout_forward":n,"actor":n,"emit_all":n,"compose":8*n,
        "serialize":32*n,"decode":64*n+64,"memory_admit":32,
        "score_tree":n,"score_leaf":8*n,"conditional_actual":8*n,"objective_actual":n}
    if dual:result["margin_dual_upper"]=1
    if candidate:
        result.update({"margin_materialize":1,"head_owner":1,"core_owner":1,
            "margin_candidate_words":1,"margin_candidate_certificate":1,"margin_candidate_checks":1})
    return result

def measured(candidate):
    n=8*(1+int(candidate))
    return {"c0_scalar_forwards_returned":0,"c0_scalar_reverses_returned":0,
        "qvi_step_examples_returned":0,"complete_head_examples_returned":n,
        "complete_tree_examples_returned":n,"conditional_exp_terms_returned":n,
        "actual_objective_exp_terms_returned":n}

def report(meter,before,post,*,candidate,dual,solver,certificates):
    expected=roles(candidate,dual)
    wanted={k:{"requested":v,"attempted":v,"returned":v,"failed":0,"refused_before_call":0}
            for k,v in expected.items()}
    actual={k.split(":",1)[1]:v for k,v in meter.calls.items() if k.startswith(PHASE+":")}
    retained={k.split(":",1)[1]:v for k,v in meter.retained_by_role.items() if k.startswith(PHASE+":")}
    delta={k:v-before.get(k,0) for k,v in meter.measured.items()}
    checks={"actual_roles":actual==wanted,"all_returns_retained":retained==expected,
        "actual_rows":delta==measured(candidate),
        "one_LP":solver.counts()=={"linprog_attempted":1,"linprog_returned":1,
                                  "complete_result_retained":1,"automatic_retries":0},
        "certificates":len(certificates)==1+int(candidate) and
            all(c["exact_logits"]==752 and c["exact_margins"]==744 and
                c["counts"]["total"]<=c["counts"]["cap"] for c in certificates),
        "no_logging_errors":not meter.logging_errors,"no_open_calls":not meter.stack,
        "train_only":post is not None and post["target_reads"]==32 and
            post["new_foundation_forwards"]==0 and all(r["index"] in range(8,16) for r in post["reads"])}
    return {"passed":all(checks.values()),"checks":checks,"expected_roles":expected,
        "actual_calls":actual,"retained_by_role":retained,"measured_delta":delta,
        "candidate_generated":candidate,"dual_consumer_called":dual,
        "static_batches":1+int(candidate),"solver_counts":solver.counts(),
        "exact_logits_evaluated":752*len(certificates),"exact_margins_evaluated":744*len(certificates),
        "LP_constraint_matrix_assemblies":2,
        "new_C0":0,"new_QVI_ticks":0,"new_VJP":0,"new_eval_reads":0,
        "counts_are_named_calls_not_total_FLOPs_or_IO":True}
