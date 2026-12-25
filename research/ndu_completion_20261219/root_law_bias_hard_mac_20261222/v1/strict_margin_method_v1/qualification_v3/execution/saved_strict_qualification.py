"""Read and independently check saved qualification; never call a solver or model."""
from fractions import Fraction as F
from margin_certificate import need,verify_saved,record,identical
from strict_slots import verify as verify_slot
from saved_streams import records,finish

def vector(*entries):
    result = [F(0)] * 64
    for index, value in entries:
        result[index] = F(value)
    return tuple(result)


def scaled(row, scale):
    return tuple(F(scale) * value for value in row)


def fixtures():
    z, x, y = vector(), vector((0, 1)), vector((1, 1))
    balanced = (x, vector((0, -1), (1, 1)), y, y)
    return (
        ("same_positive", (x, x, x, x), F(1)),
        ("four_coordinates", tuple(vector((i, 1)) for i in range(4)), F(1)),
        ("balanced_third", balanced, F(1, 3)),
        ("positive_scaling", tuple(scaled(v, s) for v, s in zip(balanced, (2, 3, 5, 7))), F(1, 3)),
        ("opposite_pair", (x, scaled(x, -1), y, y), F(0)),
        ("triangle_zero", (x, y, vector((0, -1), (1, -1)), x), F(0)),
        ("single_zero", (z, x, y, x), None),
        ("all_zero", (z, z, z, z), None),
    )


def arguments(rows):
    return rows[:3] + (tuple(-x for x in rows[3]),)



NAMES=[row[0] for row in fixtures()]+[
 "negative_weight","zero_weight_sum","wrong_kappa","outside_box","failed_margin","unknown_field",
 "missing_status","noncanonical_fraction","boolean_integer_alias","wrong_dual_bound","unknown_kind",
 "bounded_hex_admission","wrong_zero_index","zero_index_bool_alias","false_integer_alias",
 "float_input","wrong_dimension","interrupt_checkpoint","interrupt_reserve","interrupt_emit",
 "oversized_derived_norm_producer_and_verifier","slot_exact_k0","slot_even_halfway_lost",
 "slot_odd_halfway_one_inward","slot_huge_baseline_lost","slot_saved_boolean_alias_rejected"]

def fraction_report(report,complete=True,overflow=False):
    need(set(report)=={"checked_attempted","checked_returned","maximum_fraction_bits",
         "fraction_bit_cap","checked_value_cap","scope"},"proof_counter_fields")
    need(all(type(report[k]) is int for k in
         ("checked_attempted","checked_returned","maximum_fraction_bits","fraction_bit_cap","checked_value_cap")),
         "proof_counter_integer_types")
    need(0<=report["checked_returned"]<=report["checked_attempted"]<=20000
         and report["fraction_bit_cap"]==16384 and report["checked_value_cap"]==20000,"proof_counter_caps")
    if complete:need(report["checked_returned"]==report["checked_attempted"],"complete_proof_checks")
    need(report["maximum_fraction_bits"]==32766 if overflow else 0<=report["maximum_fraction_bits"]<=16384,
         "proof_observed_bit_extent")

def verify(gate,worker,config,pins,result,checkpoint):
    need(result["schema"]=="hepta.strict-margin.qualification-result.v1" and result["passed"] is True
         and result["failure"] is None,"complete_qualification_result")
    q=gate.read_json(worker/"QUALIFICATION.json")
    need(identical(q,result["qualification"]) and q["schema"]=="hepta.strict-reference-margin.boundaries.v3"
         and q["complete"] is True and q["all_expected_outcomes"] is True
         and [r["name"] for r in q["cases"]]==NAMES,"entire_fixed_34_case_result")
    by={r["name"]:r for r in q["cases"]};parent=[]
    work=result["callback_work"]
    need(set(work)=={"reserve_calls","emit_calls","registered_scalar_upper","proof_fraction_checks_upper"}
         and all(type(v) is int and v>=0 for v in work.values())
         and work["reserve_calls"]+work["emit_calls"]<=100000,"qualification_callback_registry")
    emitted=[];reserved=[];stream=records(worker/"QUALIFICATION_EVENTS.jsonl.gz",
        work["reserve_calls"]+work["emit_calls"],checkpoint)
    for event in stream:
        need(set(event)=={"kind","record"},"qualification_event_fields")
        if event["kind"]=="reserve":reserved.append(event["record"])
        else:
            need(event["kind"]=="emit","qualification_event_known_kind");emitted.append(event["record"])
    need(len(reserved)==work["reserve_calls"] and len(emitted)==work["emit_calls"]
         and sum(x["registered_scalar_upper"] for x in reserved)==work["registered_scalar_upper"]
         and sum(x.get("proof_fraction_checks_upper",0) for x in reserved)==work["proof_fraction_checks_upper"],
         "complete_callback_counts_and_units")
    need(identical([x["record"] for x in emitted if x["event"]=="qualification_case"],q["cases"])
         and identical([x["record"] for x in emitted if x["event"]=="qualification_verifier"],
                       q["independent_verifier_observations"]),"all_saved_case_and_verifier_events")
    for name,original,expected in fixtures():
        checkpoint();row=by[name];lp=row["result"];state=lp["state"];obs={}
        status=verify_saved(*arguments(original),lp["certificate"],obs);parent.append(dict(case=name,observation=obs))
        need(row["outcome"]=="accepted_expected_certificate" and lp["complete"] is True
             and state["complete"] is True and state["status"]=="complete" and lp["status"]==status,
             "complete_synthetic_reference_result")
        if expected is None:
            need(lp["maxmin_LP_solved"] is False and lp["certificate"]["kind"]=="zero_reference_row"
                 and lp["pivots"]==0,"actual_zero_row_result")
        else:
            need(lp["maxmin_LP_solved"] is True and lp["certificate"]["kappa"]==record(expected),
                 "hand_derived_fixture_optimum")
            basic=state["basic_variables"]
            need(len(basic)==len(set(basic))==132 and all(type(x) is int and 0<=x<261 for x in basic),
                 "saved_basis_extent")
            need(state["current_objective"]==lp["certificate"]["kappa"],"saved_objective_value")
        need(state["certificate"]==lp["certificate"] and "active_reservation" not in state
             and state["arithmetic"]==lp["arithmetic"],"complete_solver_state")
        arithmetic=lp["arithmetic"]
        need(type(lp["pivots"]) is int and 0<=lp["pivots"]<=20000
             and all(type(arithmetic[k]) is int for k in
                 ("registered_scalar_attempted","registered_scalar_returned","maximum_fraction_bits","checked_values"))
             and 0<=arithmetic["registered_scalar_attempted"]==arithmetic["registered_scalar_returned"]<=700000000
             and 0<=arithmetic["maximum_fraction_bits"]<=16384
             and arithmetic["checked_values"]>=arithmetic["registered_scalar_returned"],"saved_tableau_caps")
        local=[dict((k,v) for k,v in item.items() if k!="case") for item in reserved if item["case"]==name]
        need(identical(local,row["reservations"]) and len(local)==lp["pivots"]+1
             and local[0]==dict(phase="strict_margin_initialization_and_certificate",
                 registered_scalar_upper=20000,proof_fraction_checks_upper=20000)
             and arithmetic["registered_scalar_attempted"]<=sum(x["registered_scalar_upper"] for x in local),
             "durable_initial_and_pivot_reservations")
        events=[x["record"] for x in emitted if x["event"]=="qualification_pivot" and x["case"]==name]
        need(len(events)==row["full_pivot_events_emitted"]==lp["pivots"]
             and (not events or state["last_pivot"]==events[-1]),"full_completed_pivot_events")
        fraction_report(state["certificate_fraction_checks"])
        for field in ("wall_ns","cpu_ns"):
            need(type(lp[field]) is int and lp[field]>=0 and state[field]==lp[field],"actual_solver_fees")
    for name in NAMES[8:25]:
        need(by[name]["outcome"] in ("rejected_expected_bad_certificate","rejected_expected_bad_input")
             and set(by[name]["failure"])=={"type","message"},"expected_invalid_input_record")
    for name in ("interrupt_checkpoint","interrupt_reserve","interrupt_emit"):
        row=by[name];state=row["state"]
        need(row["outcome"]=="unresolved_and_no_resume" and state["complete"] is False
             and state["status"]=="unresolved_incomplete" and "certificate" not in state,
             "interrupted_state_not_admitted")
    overflow=by["oversized_derived_norm_producer_and_verifier"]
    need(overflow["outcome"]=="both_roles_reject_derived_fraction"
         and overflow["producer_state"]["complete"] is False
         and overflow["producer_state"]["arithmetic"]["maximum_fraction_bits"]==32766,
         "derived_producer_overflow_preserved")
    d=1<<16383;large=vector((0,F(1,d-1)),(1,F(1,d)));obs={}
    try:verify_saved(*arguments((large,)*4),by["balanced_third"]["result"]["certificate"],obs)
    except ValueError as error:need(str(error)=="fraction_bit_cap","exact_independent_overflow")
    else:raise ValueError("independent_derived_overflow_not_rejected")
    fraction_report(obs["fraction_checks"],False,True);parent.append(dict(case="derived_overflow",observation=obs))
    same=fixtures()[0][1];proof=by["same_positive"]["result"]["certificate"]
    examples=(("slot_exact_k0","0x0.0p+0",True,[]),
      ("slot_even_halfway_lost","0x1.0000000000000p+49",False,[]),
      ("slot_odd_halfway_one_inward","0x1.0000000000001p+49",False,[0]),
      ("slot_huge_baseline_lost","0x1.0000000000000p+53",False,[]))
    for name,first,eligible,inward in examples:
        checkpoint();row=by[name];bias=["0x0.0p+0"]*64;bias[0]=first;obs={}
        actual=verify_slot(bias,proof,arguments(same),0,row["slot"],obs)
        need(actual is eligible and row["slot"]["inward_adjustments"]==inward
             and row["outcome"]=="exact_word_boundary_verified","fixed_word_boundary")
        fraction_report(row["producer"]["fraction_checks"]);fraction_report(row["independent"]["fraction_checks"])
        parent.append(dict(case=name,observation=obs))
    bad=dict(by["slot_exact_k0"]["slot"]);bad["qualified"]=1;obs={}
    try:verify_slot(bad["original_bias_hex"],proof,arguments(same),0,bad,obs)
    except ValueError as error:need(str(error)=="complete_exact_saved_slot","independent_slot_type_rejection")
    else:raise ValueError("independent_slot_alias_accepted")
    parent.append(dict(case="slot_alias",observation=obs))
    need(q["synthetic_solver_entry_calls"]==15 and q["fresh_solver_calls_attempted"]==12
         and q["synthetic_solver_calls_returned"]==8 and q["rejected_state_reuse_entries"]==3
         and q["synthetic_complete_maxmin_LPs"]==6 and q["synthetic_zero_row_results"]==2
         and q["synthetic_word_slots_formed"]==4 and q["synthetic_word_verifications"]==5,
         "finite_role_counts")
    need(all(result[k]==0 for k in ("new_real_seed_LPs","new_models","new_gradients","new_endpoints"))
         and result["holdout_read"] is False,"qualification_scope")
    need(set(gate.inventory(worker))=={"START.json","QUALIFICATION.json","QUALIFICATION_EVENTS.jsonl.gz",
         "RESULT.json","DRIVER_RESULT.json","MANIFEST.json"},"closed_qualification_output_inventory")
    return dict(cases=34,independent_observations=parent,new_LP_solves=0,new_models=0,
        real_seed_inputs_read=0,scope="Saved finite synthetic evidence and exact math; no endpoint qualification.")
