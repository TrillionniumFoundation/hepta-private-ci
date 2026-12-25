"""Three saved-reference LP entries and 24 predeclared slots; no endpoint or gradient."""
from pathlib import Path
import time
import traceback
import preparation_gate as gate
from margin_certificate import need,verify_saved,identical
from margin_simplex import solve
from strict_inputs import read,SEEDS
from strict_slots import form,verify
from strict_work import Work,FRACTION_ROLES

def execute(config,pins,output,checkpoint):
    wall,cpu=time.perf_counter_ns(),time.process_time_ns()
    work=Work(output);states={};finished=[];summaries={};first=None
    try:
        need(config["schema"]=="hepta.strict-margin.direction-inputs.v1"
             and config["seeds"]==list(SEEDS) and config["steps"]==list(range(8)),
             "fixed_three_seed_eight_step_protocol")
        output.json("FRACTION_ROLE_RESERVATION.json",FRACTION_ROLES)
        for seed in SEEDS:
            checkpoint();label=str(seed);state={}
            detail=dict(input_observation={},solver_state=state,independent_verification={},slots=[])
            states[label]=detail
            work.bump("seed_entries")
            data,reference=read(gate,config,seed,detail["input_observation"]);active=[]
            def reserve(item):
                active.append(work.reserve(seed,item))
            def emit(event):
                need(active and work.reservations[active[-1]]["declared"]["phase"]=="strict_margin_pivot",
                     "pivot_completion_matches_reservation")
                output.append(label+"/LP_PIVOTS.jsonl.gz",event)
                work.bump("pivot_completions");work.close(active.pop())
            lp=solve(*reference,checkpoint,reserve,emit,state)
            work.bump("solver_returns")
            need(len(active)==1 and work.reservations[active[0]]["declared"]["phase"]==
                 "strict_margin_initialization_and_certificate","one_initial_reservation_remains")
            work.close(active.pop())
            cert=dict(schema="hepta.strict-margin.direction-certificate.v1",seed=seed,
                original_reference=config["references"][label],source_publication=config["direction_publication"],
                original_bias_hex=data["original_bias_hex"],gradients=data["gradients"],
                cost_gradient=data["cost_gradient"],LP=lp)
            name="CERTIFICATE_"+label+".json";output.json(name,cert)
            saved=gate.read_json(output.root/name,output.files[name])
            need(identical(saved,cert),"full_saved_certificate_byte_semantics")
            work.bump("proof_verifications")
            status=verify_saved(*reference,saved["LP"]["certificate"],detail["independent_verification"])
            need(status==lp["status"] and lp["complete"] is True,"independent_saved_reference_status")
            output.json("VERIFICATION_"+label+".json",detail["independent_verification"])
            positive=status=="positive_reference_margin";qualified=[]
            for k in range(8):
                checkpoint()
                row=dict(schema="hepta.strict-margin.stored-slot.v1",seed=seed,k=k,
                    reference_input=config["references"][label],proof_file=output.files[name],
                    endpoint_evaluated=False,new_gradient_calls=0)
                detail["slots"].append(row)
                if positive:
                    producer,independent={},{}
                    row.update(status="forming",producer=producer,independent=independent)
                    work.bump("slot_form_calls")
                    slot=form(data["original_bias_hex"],lp["certificate"],reference,k,producer)
                    row["slot"]=slot
                    work.bump("slot_verifier_calls")
                    admissible=verify(data["original_bias_hex"],lp["certificate"],reference,k,slot,independent)
                    row.update(status="formed",qualified=admissible)
                    if admissible:qualified.append(k)
                else:
                    row.update(status="not_formed_no_positive_reference_margin",qualified=False,
                        reason=status,quantized_global_impossibility_claimed=False)
                output.json("CANDIDATE_"+label+"_"+str(k)+".json",row)
                work.bump("slot_records")
            summary=dict(seed=seed,complete=True,reference_status=status,
                maxmin_LP_solved=lp["maxmin_LP_solved"],slot_records=8,
                formed_slots=8 if positive else 0,qualified_slots=qualified,
                actual_endpoint_trials=0,no_finite_step_success_guarantee=True)
            output.json("SEED_"+label+".json",summary);summaries[label]=summary;finished.append(seed)
        need(finished==list(SEEDS) and work.actual["solver_returns"]==3
             and work.actual["slot_records"]==24
             and all(r["complete"] for r in work.reservations),"three_complete_reference_results_24_records")
        for pin in config["references"].values():
            checkpoint()
            need(gate.identity(Path(pin["path"]))=={k:pin[k] for k in ("bytes","sha256")},
                 "saved_reference_input_unchanged")
    except BaseException as error:
        first=dict(type=type(error).__name__,message=str(error),traceback=traceback.format_exc())
    finally:
        try:output.close()
        except BaseException as error:
            if first is None:first=dict(type=type(error).__name__,message=str(error),traceback=traceback.format_exc())
    return dict(schema="hepta.strict-margin.direction-result.v1",passed=first is None,failure=first,
        completed_seeds=finished,seed_summaries=summaries,states=states,work=work.report(),
        io_before_result=output.report(),wall_before_result_ns=time.perf_counter_ns()-wall,
        cpu_before_result_ns=time.process_time_ns()-cpu,new_models=0,new_gradients=0,
        new_cost_extractions=0,new_endpoint_calls=0,holdout_read=False,production_adopted=False,
        LP_objective="four-row normalized max-min reference margin; not root-primary optimality",
        actual_five_gates_evaluated=False,unknown_remainder_bounds_filled=False,
        remaining_seeds=[s for s in SEEDS if s not in finished])
