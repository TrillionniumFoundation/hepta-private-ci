"""Independent exact LP certificate and stored-slot verification; does not solve any LP."""
from fractions import Fraction as F
import hashlib
from pathlib import Path
import struct
from bounded_npz import read_json
from candidate_gate import candidate
from direction_certificate import certificate,zero_optimum
from exact_cost import need,number,record
from preparation_io import Work,COUNTERS
from saved_streams import records,finish,strict_work

SEEDS=(7103,8207,9301)


def verify(gate,worker,config,receipt,result,checkpoint):
    reads=Work(lambda event:None)
    root=Path(config["cost_result_root"])
    totals=dict.fromkeys(COUNTERS,0)
    expected_reservations,expected_events=[],[]
    expected_certificates,states={},{}
    expected_files={"START.json","RESULT.json","DRIVER_RESULT.json","MANIFEST.json","WORK_EVENTS.jsonl.gz"}
    for seed in SEEDS:
        checkpoint()
        label=str(seed);name="COST_"+label+".json"
        pin=receipt["files"][name]
        cost=read_json(root/name,pin,reads,checkpoint,1<<24)
        totals["input_file_read_attempts"]+=1
        totals["input_file_read_returned"]+=1
        totals["input_bytes_read"]+=pin["bytes"]
        vectors=[tuple(number(v) for v in row) for row in cost["gradients"]]
        c=tuple(number(v) for v in cost["cost_gradient"])
        cert=gate.read_json(worker/("CERTIFICATE_"+label+".json"))
        lp=cert["LP"]
        primal,dual=tuple(map(number,lp["primal"])),tuple(map(number,lp["dual"]))
        proof=certificate(*vectors,c,F(1,16),(F(0),)*3,primal,dual)
        zero=zero_optimum(*vectors,c,F(1,16),dual) if number(proof["optimal_value"])==0 else None
        need(cert==dict(schema="hepta.hard-mac.direction-certificate.v1",seed=seed,
            cost_source=pin,cost_publication=receipt["publication"],
            original_bias_hex=cost["original_bias_hex"],gradients=cost["gradients"],
            cost_gradient=cost["cost_gradient"],LP=lp),"entire_saved_direction_identity")
        need(lp["schema"]=="hepta.hard-mac.exact-weak-box-LP.v1" and lp["complete"] is True
             and lp["profile"]=="weak_quality_pixel_cost" and number(lp["radius"])==F(1,16)
             and list(map(number,lp["margins"]))==[F(0)]*3
             and lp["certificate"]==proof and lp["zero_optimum_certificate"]==zero
             and lp["model_calls"]==lp["reverse_api_calls"]==0,"full_exact_primal_dual_or_polar")
        pivots=lp["pivots"]
        need(type(pivots) is int and 0<=pivots<=20000,"saved_pivot_cap")
        totals["LP_calls_attempted"]+=1
        def reserve(declared):
            row=dict(index=len(expected_reservations),declared=dict(seed=seed,**declared),
                complete=False,observed_before=dict(totals))
            expected_events.append(dict(event="reservation_before_work",**row))
            expected_reservations.append(row)
            return row
        def close(row):
            row.update(complete=True,observed_after=dict(totals))
            expected_events.append(dict(event="reservation_closed",**row))
        initial=reserve(dict(phase="LP_initialization_and_certificate",registered_scalar_upper=20000))
        stream=records(worker/label/"LP_PIVOTS.jsonl.gz",pivots,checkpoint) if pivots else None
        previous_value=F(0);previous_operations=0;last=None
        for index in range(pivots):
            event=next(stream)
            need(set(event)=={"index","entering","leaving","step","objective","arithmetic"}
                 and event["index"]==index and type(event["entering"]) is int
                 and type(event["leaving"]) is int
                 and 0<=event["entering"]<259 and 0<=event["leaving"]<259
                 and event["entering"]!=event["leaving"] and number(event["step"])>=0
                 and number(event["objective"])>=previous_value,"complete_saved_pivot_record")
            arithmetic=event["arithmetic"]
            need(type(arithmetic["registered_scalar_attempted"]) is int
                 and previous_operations<=arithmetic["registered_scalar_attempted"]<=700000000
                 and arithmetic["registered_scalar_attempted"]==arithmetic["registered_scalar_returned"]
                 and type(arithmetic["maximum_fraction_bits"]) is int
                 and 0<=arithmetic["maximum_fraction_bits"]<=16384,"saved_pivot_arithmetic_caps")
            row=reserve(dict(phase="LP_pivot",index=index,entering=event["entering"],
                             registered_scalar_upper=34316))
            totals["LP_pivots_reserved"]+=1
            totals["LP_pivots_completed"]+=1
            close(row)
            previous_value=number(event["objective"])
            previous_operations=arithmetic["registered_scalar_returned"]
            last=event
        if stream is not None:
            finish(stream)
            expected_files.add(label+"/LP_PIVOTS.jsonl.gz")
        totals["LP_calls_returned"]+=1
        close(initial)
        need(previous_value==number(proof["optimal_value"]),"last_pivot_matches_certified_value")
        state=lp["state"]
        need(state["status"]=="complete" and state["complete"] is True
             and state["completed_pivots"]==pivots and state["last_pivot"]==last
             and state["certificate"]==proof and state["current_objective"]==proof["optimal_value"]
             and state["arithmetic"]==lp["arithmetic"] and "active_reservation" not in state,
             "complete_saved_solver_state")
        basic=state["basic_variables"]
        need(len(basic)==len(set(basic))==131 and all(type(v) is int and 0<=v<259 for v in basic),
             "complete_saved_basis_inventory")
        need(all(type(lp[k]) is int and lp[k]>=0 and state[k]==lp[k]
                 for k in ("wall_ns","cpu_ns")),"actual_solver_cost_fields")
        arithmetic=lp["arithmetic"]
        need(previous_operations<=arithmetic["registered_scalar_attempted"]==
             arithmetic["registered_scalar_returned"]<=700000000
             and 0<=arithmetic["maximum_fraction_bits"]<=16384,"final_scalar_caps")
        qualified=0
        positive=proof["classification"]=="positive_reference_direction"
        for k in range(8):
            proposal=candidate(cost["original_bias_hex"],primal,vectors+[c],k)
            proposal.update(schema="hepta.root-law-bias.hard-mac-candidate.v1",seed=seed,
                qualified=proposal["algebraically_eligible"] and positive,
                actual_directional_products=proposal["actual_products"],
                new_gradient_calls=0,no_positive_reference_direction=not positive)
            raw=struct.pack("<64d",*[float.fromhex(v) for v in proposal["proposed_bias_hex"]])
            proposal["candidate_bias_sha256"]=hashlib.sha256(raw).hexdigest()
            name="CANDIDATE_"+label+"_"+str(k)+".json"
            need(gate.read_json(worker/name)==proposal,"entire_single_round_candidate_and_actual_products")
            expected_files.add(name)
            qualified+=proposal["qualified"]
            totals["candidate_slots_formed"]+=1
        summary=dict(seed=seed,LP_classification=proof["classification"],
            exact_LP_value=proof["optimal_value"],candidate_count=8,qualified_count=qualified,
            all_candidates_from_original=True,new_endpoint_calls=0,complete=True)
        need(gate.read_json(worker/("SEED_"+label+".json"))==summary,"entire_saved_seed_direction_summary")
        expected_files.update({"SEED_"+label+".json","CERTIFICATE_"+label+".json"})
        expected_certificates[label]=dict(cost_source=pin,LP=proof,algebraically_qualified=qualified)
        states[label]=state
    totals["input_file_read_attempts"]+=3
    totals["input_file_read_returned"]+=3
    totals["input_bytes_read"]+=sum(receipt["files"]["COST_"+str(seed)+".json"]["bytes"] for seed in SEEDS)
    reservations=strict_work(result,totals)
    need(reservations==expected_reservations,"every_dynamic_LP_work_reservation")
    stream=records(worker/"WORK_EVENTS.jsonl.gz",len(expected_events),checkpoint)
    for expected in expected_events:
        need(next(stream)==expected,"every_exact_prework_and_completion_event")
    finish(stream)
    need(result["completed_seeds"]==list(SEEDS) and result["certificates"]==expected_certificates
         and result["solver_states"]==states and result["LP_profile"]=="weak_quality_pixel_cost"
         and result["strict_margin_LP_executed"] is False,"all_three_saved_LP_certificates")
    need(all(result[k]==0 for k in ("new_model_calls","new_reverse_API_calls",
         "new_gradient_extractions","new_endpoint_calls")),"direction_scope")
    need(set(gate.inventory(worker))==expected_files,"exact_dynamic_direction_output_inventory")
    return dict(checked_seeds=list(SEEDS),exact_primal_dual_certificates=3,checked_slots=24,
        parent_work=reads.report(),new_LP_solves=0,new_model_calls=0,new_reverse_API_calls=0)
