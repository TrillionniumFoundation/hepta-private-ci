"""One fixed 47-group scientific matrix; shared storage groups precede it."""
import qvi_batch as q
import hcsn_weighted_adapter
import ndu_weighted_driver
from nobj_support import Patch
from nobj_matrix import A_CASES,B_CASES,C_CASES,EXPECTED,total_calls
import nobj_continuous
import nobj_terminal_checks
import nobj_bank_checks
from n4_return_reader import read_captures

MEASURED={"c0_scalar_forwards_returned":226,"c0_scalar_reverses_returned":20,
    "qvi_step_examples_returned":5120,"complete_head_examples_returned":354,
    "complete_tree_examples_returned":34,"conditional_exp_terms_returned":26,
    "actual_objective_exp_terms_returned":18}

def run(m,fixture,fixture_capture,bank_root):
    m.major.append(fixture_capture)
    adapter=m.call("c0_adapter_construct",hcsn_weighted_adapter.HcsnWeightedAdapter,q,ndu_weighted_driver)
    with Patch(m,adapter) as patch:
        shared=nobj_continuous.run(m,fixture,adapter)
        terminal=nobj_terminal_checks.run(m,shared,adapter)
        bank=nobj_bank_checks.run(m,patch,fixture,shared,adapter,bank_root)
    actual=m.record();totals=total_calls(actual)
    mismatches={}
    if set(totals)!=set(EXPECTED):mismatches["role_set"]={"expected":sorted(EXPECTED),"actual":sorted(totals)}
    for label,(attempted,returned,failed) in EXPECTED.items():
        row=totals.get(label,{})
        if (row.get("attempted"),row.get("returned"),row.get("failed"))!=(attempted,returned,failed):
            mismatches[label]={"expected":[attempted,returned,failed],"actual":row}
        if row.get("refused_before_call")!=0 or row.get("requested")!=attempted:
            mismatches[label]={"expected":[attempted,returned,failed],"actual":row}
    names={"A":list(A_CASES),"B":list(B_CASES),"C":list(C_CASES)}
    observed={key:[row["case"] for row in m.rows[key]] for key in names}
    gate={"actual_call_totals":totals,"expected_checked_roles":EXPECTED,
        "mismatches":mismatches,"actual_measured":dict(m.measured),
        "expected_measured":MEASURED,"actual_case_names":observed,"expected_case_names":names,
        "actual_major_capture_count":len(m.major),"expected_major_capture_count":52,
        "actual_arithmetic":dict(m.ops),"expected_central_differences":11,"expected_scalar_promotion_checks":49152}
    m.snapshot("complete_matrix_gate_before_assert",gate)
    if (mismatches or m.measured!=MEASURED or observed!=names
            or any(row["passed"] is not True for rows in m.rows.values() for row in rows)
            or m.ops.get("central_difference_attempted")!=11
            or m.ops.get("central_difference_returned")!=11
            or m.ops.get("scalar_promotion_attempted")!=49152
            or m.ops.get("scalar_promotion_returned")!=49152
            or len(m.major)!=52 or len(set(m.major))!=52
            or actual["logging_errors"] or actual["open_call_ids"]):
        raise AssertionError("Actual fixed matrix, returned sizes or complete case set differs")
    readback=[]
    for name,returned in read_captures(m.store.root,m.major):
        row={"capture":name,"manifest":returned["manifest"],
            "exact_array_contents":len(returned["array_bytes"]),
            "exact_byte_contents":len(returned["byte_values"]),
            "class_instantiation_or_model_replay":False}
        m.store.event("full_readback",row);readback.append(row)
    return {"passed":True,"schema":"hepta.natural400.objective-terminal-bank.qualification.v1",
        "fixed_case_groups":47,"case_names":names,"cases":m.rows,"storage_groups_separate":True,
        "complete_objective_FDs":10,"isolated_preference_FDs":1,
        "comparisons":shared["comparisons"],"dynamic_trees":8,"static_trees":3,
        "qvi_rollouts":160,"qvi_forward_batched_ticks":2560,
        "qvi_forward_example_ticks":m.measured["qvi_step_examples_returned"],
        "physical_VJPs":3,"qvi_reverse_rollouts":40,"complete_reverse_batched_ticks_derived":640,
        "initial_reverse_calls":3,"input_reverse_calls":3,
        "actual_C0_scalar_forwards":m.measured["c0_scalar_forwards_returned"],
        "actual_C0_scalar_reverses":m.measured["c0_scalar_reverses_returned"],
        "explicit_terminal_and_actual_exp_terms":m.measured["conditional_exp_terms_returned"]+m.measured["actual_objective_exp_terms_returned"],
        "explicit_exp_counter_is_not_all_numpy_or_C0_arithmetic":True,
        "C0_forward_prefix_includes_one_deliberate_retention_callback_failure":True,
        "actual_call_totals":totals,"actual_counts":m.record(),
        "retained_major_readbacks":readback,"terminal_scope":{
            "normal_pairs":2,"additional_negative_pair_constructions":2,
            "fixed_epsilon_consumed_coordinates_per_pair":15288,
            "hard_FD_or_unbiased_nonlinear_gradient_claim":False,"Gaussian_rng_calls":0},
        "bank":bank,"foundation_encoder_calls":0,"parameter_updates":0,
        "old_qualification_replays":0,"Rust_executions":0,"HIA_calls":0,
        "natural_quality_success_claim":False,"independent_unseen_eval_claim":False,
        "outward_IEEE_proof_claim":False,"ordinary_stored_content_provenance_only":True}
