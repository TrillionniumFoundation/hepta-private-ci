"""Read complete three-seed evidence; exact independent checks without a new LP."""
from margin_certificate import need,verify_saved,identical
from strict_inputs import read,SEEDS
from strict_slots import verify as verify_slot
from saved_streams import records,finish
from saved_strict_state import verify_state,proof_counts,fees,observed

FRACTION_ROLES={"schema":"hepta.strict-margin.fraction-role-reservation.v1","fraction_bit_cap":16384,"checked_values_per_instance":20000,"worker_instances":{"input_parse":3,"independent_proof":3,"slot_form":24,"slot_verify":24},"producer_proof":"Separately reserved once per LP by its initialization callback.","parent_instances":{"input_parse":3,"independent_proof":3,"slot_verify":24,"terminal_state":3,"pivot_record":60000},"parent_pivot_record_checked_values":2,"scope":"Checked Fraction results, not scalar mul/sub/div, total CPU, or all Python operations."}

CAPS=dict(seed_entries=3,solver_returns=3,pivot_reservations=60000,pivot_completions=60000,
          proof_verifications=3,slot_records=24,slot_form_calls=24,slot_verifier_calls=24)

def verify(gate,worker,config,pins,result,checkpoint):
    need(result["schema"]=="hepta.strict-margin.direction-result.v1" and result["passed"] is True
         and result["failure"] is None and result["completed_seeds"]==list(SEEDS)
         and result["remaining_seeds"]==[] and set(result["states"])==set(map(str,SEEDS)),
         "complete_three_seed_result")
    need(identical(gate.read_json(worker/"FRACTION_ROLE_RESERVATION.json"),FRACTION_ROLES),
         "fixed_separate_checked_Fraction_role_reservation")
    totals=dict.fromkeys(CAPS,0);reservations=[];events=[];parent=[];summaries={}
    expected_files={"FRACTION_ROLE_RESERVATION.json","START.json","RESULT.json","DRIVER_RESULT.json","MANIFEST.json","WORK_EVENTS.jsonl.gz"}
    def reserve(seed,item):
        row=dict(id=len(reservations),seed=seed,declared=dict(item),complete=False)
        events.append(dict(kind="reserve",record=dict(row)));reservations.append(row)
        return row
    def close(row):
        row["complete"]=True;events.append(dict(kind="close",id=row["id"]))
    for seed in SEEDS:
        checkpoint();label=str(seed);input_obs={}
        data,reference=read(gate,config,seed,input_obs);totals["seed_entries"]+=1
        detail=result["states"][label]
        need(set(detail)=={"input_observation","solver_state","independent_verification","slots"},
             "closed_seed_state_fields")
        old_input=detail["input_observation"]
        need(set(old_input)==set(input_obs) and old_input["complete"] is True
             and identical(old_input["input_file"],input_obs["input_file"])
             and type(old_input["read_bytes"]) is int and old_input["read_bytes"]==input_obs["read_bytes"]
             and identical(old_input["fraction_checks"],input_obs["fraction_checks"]),
             "saved_input_parse_observation")
        proof_counts(old_input["fraction_checks"]);fees(old_input)
        name="CERTIFICATE_"+label+".json";cert=gate.read_json(worker/name);lp=cert["LP"]
        need(identical(cert,dict(schema="hepta.strict-margin.direction-certificate.v1",seed=seed,
            original_reference=config["references"][label],source_publication=config["direction_publication"],
            original_bias_hex=data["original_bias_hex"],gradients=data["gradients"],
            cost_gradient=data["cost_gradient"],LP=lp)),"entire_saved_new_direction_identity")
        independent={};status=verify_saved(*reference,lp["certificate"],independent)
        need(lp["status"]==status and identical(detail["solver_state"],lp["state"]),
             "independent_proof_and_worker_state")
        child_verification=gate.read_json(worker/("VERIFICATION_"+label+".json"))
        need(identical(child_verification,detail["independent_verification"])
             and identical(child_verification["fraction_checks"],independent["fraction_checks"]),
             "saved_child_independent_verifier")
        observed(child_verification,status);totals["proof_verifications"]+=1
        pivot_events,state_check=verify_state(lp,worker,label,checkpoint)
        initial=reserve(seed,dict(phase="strict_margin_initialization_and_certificate",
            registered_scalar_upper=20000,proof_fraction_checks_upper=20000))
        for event in pivot_events:
            row=reserve(seed,dict(phase="strict_margin_pivot",index=event["index"],
                entering=event["entering"],registered_scalar_upper=34842))
            totals["pivot_reservations"]+=1;totals["pivot_completions"]+=1;close(row)
        totals["solver_returns"]+=1;close(initial)
        if pivot_events:expected_files.add(label+"/LP_PIVOTS.jsonl.gz")
        proof_pin=gate.identity(worker/name);positive=status=="positive_reference_margin"
        qualified=[];slot_observations=[];saved_slots=[]
        for k in range(8):
            checkpoint();slot_name="CANDIDATE_"+label+"_"+str(k)+".json"
            wrapper=gate.read_json(worker/slot_name);saved_slots.append(wrapper)
            common=dict(schema="hepta.strict-margin.stored-slot.v1",seed=seed,k=k,
                reference_input=config["references"][label],proof_file=proof_pin,
                endpoint_evaluated=False,new_gradient_calls=0)
            if positive:
                obs={}
                eligible=verify_slot(data["original_bias_hex"],lp["certificate"],reference,k,
                                     wrapper["slot"],obs)
                observed(wrapper["producer"],"formed");observed(wrapper["independent"],"verified")
                need(wrapper["producer"]["qualified"] is eligible
                     and wrapper["independent"]["qualified"] is eligible
                     and identical(wrapper["independent"]["fraction_checks"],obs["fraction_checks"]),
                     "same_saved_slot_independent_checks")
                expected=common|dict(status="formed",producer=wrapper["producer"],
                    independent=wrapper["independent"],slot=wrapper["slot"],qualified=eligible)
                totals["slot_form_calls"]+=1;totals["slot_verifier_calls"]+=1
                slot_observations.append(dict(k=k,observation=obs))
                if eligible:qualified.append(k)
            else:
                expected=common|dict(status="not_formed_no_positive_reference_margin",qualified=False,
                    reason=status,quantized_global_impossibility_claimed=False)
            need(identical(wrapper,expected),"complete_saved_slot_wrapper_and_scope")
            totals["slot_records"]+=1;expected_files.add(slot_name)
        need(identical(detail["slots"],saved_slots),"full_saved_slot_state")
        summary=dict(seed=seed,complete=True,reference_status=status,
            maxmin_LP_solved=lp["maxmin_LP_solved"],slot_records=8,
            formed_slots=8 if positive else 0,qualified_slots=qualified,
            actual_endpoint_trials=0,no_finite_step_success_guarantee=True)
        need(identical(gate.read_json(worker/("SEED_"+label+".json")),summary),"complete_seed_summary")
        summaries[label]=summary;expected_files.update({name,"VERIFICATION_"+label+".json","SEED_"+label+".json"})
        parent.append(dict(seed=seed,input_observation=input_obs,proof_observation=independent,
            state_checks=state_check,slot_observations=slot_observations))
    expected_work=dict(caps=CAPS,actual=totals,reservations=reservations,unknown_fields_allowed=False,
        model_calls=0,gradient_calls=0,
        scope="Worker seed/callback/word-slot counts only; proof/solver Fraction and CPU/IO scopes separate.")
    need(identical(result["work"],expected_work),"all_closed_dynamic_work_reservations_and_counts")
    need(all(totals[k]<=CAPS[k] for k in CAPS),"all_registered_work_caps")
    stream=records(worker/"WORK_EVENTS.jsonl.gz",len(events),checkpoint)
    for expected in events:need(identical(next(stream),expected),"every_durable_prework_and_completion_event")
    finish(stream)
    need(identical(result["seed_summaries"],summaries)
         and all(type(result[k]) is int and result[k]==0 for k in
             ("new_models","new_gradients","new_cost_extractions","new_endpoint_calls"))
         and result["holdout_read"] is False and result["production_adopted"] is False
         and result["actual_five_gates_evaluated"] is False and result["unknown_remainder_bounds_filled"] is False
         and result["LP_objective"]=="four-row normalized max-min reference margin; not root-primary optimality",
         "complete_reference_only_scope")
    need(all(type(result[k]) is int and result[k]>=0 for k in
         ("wall_before_result_ns","cpu_before_result_ns")),"worker_observed_fees")
    need(set(gate.inventory(worker))==expected_files,"closed_complete_three_seed_output_inventory")
    return dict(checked_seeds=list(SEEDS),exact_reference_proofs=3,checked_slot_records=24,
        formed_word_slots=totals["slot_form_calls"],parent_observations=parent,
        new_LP_solves=0,new_models=0,new_gradients=0,new_cost_extractions=0,new_endpoint_calls=0,
        scope="Parent reads and exact verifies saved evidence; does not replay a simplex or endpoint.")
