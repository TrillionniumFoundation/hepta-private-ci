"""Source only: one exact weak-profile LP per seed and a fixed eight-slot certificate table."""
from fractions import Fraction as F
import hashlib
from pathlib import Path
import struct
import time
import traceback
from bounded_npz import read_json,read_pinned
from exact_cost import need,number,record
from exact_box_lp import solve
from candidate_gate import candidate
from preparation_io import Work

SEEDS=(7103,8207,9301)


def execute(config,receipt,output,checkpoint):
    wall,cpu=time.perf_counter_ns(),time.process_time_ns()
    work=Work(lambda event:output.append("WORK_EVENTS.jsonl.gz",event))
    root=Path(config["cost_result_root"])
    zero_fields=("child_exit_code","parent_exit_code","actual_H_exit_code","actual_ref_exit_code")
    need(config["schema"]=="hepta.hard-mac.direction-input-paths.v1"
         and receipt["schema"]=="hepta.hard-mac.cost-publication-receipt.v1"
         and receipt["complete_cost_preparation"] is True
         and receipt["source_and_runtime_unchanged"] is True
         and all(type(receipt[k]) is int and receipt[k]==0 for k in zero_fields)
         and receipt["kernel_final_waitid"]=="ECHILD"
         and receipt["output_complete"] is receipt["output_durable"] is receipt["terminal_publication_confirmed"] is True
         and receipt["stdout_eof"] is receipt["stderr_eof"] is True
         and receipt["all_content_and_blob_equal"] is True
         and receipt["publication"]==receipt["actual_ref_commit"]
         and len(receipt["publication"])==40
         and all(c in "0123456789abcdef" for c in receipt["publication"]), "complete_cost_source_publication")
    finished,states,first,certificates,consumed=[],{},None,{},{}
    try:
        for seed in SEEDS:
            checkpoint()
            label=str(seed);name="COST_"+label+".json"
            cost=read_json(root/name,receipt["files"][name],work,checkpoint,1<<24)
            consumed[name]=receipt["files"][name]
            need(cost["schema"]=="hepta.hard-mac.saved-cost-vector.v1" and cost["seed"]==seed
                 and cost["rows"]==512 and cost["complete"] is True
                 and cost["actual_qplus_gradient_claimed"] is False
                 and cost["new_reverse_API_calls"]==cost["new_LP_calls"]==cost["new_endpoint_calls"]==0,
                 "one_complete_saved_cost_vector")
            gradients=[tuple(number(v) for v in row) for row in cost["gradients"]]
            gradient=tuple(number(v) for v in cost["cost_gradient"])
            state={};states[label]=state
            active=[]
            def reserve(item):
                row=work.reserve(dict(seed=seed,**item))
                if item["phase"]=="LP_pivot":
                    work.bump("LP_pivots_reserved",1)
                active.append(row)
            def emit(event):
                output.append(label+"/LP_PIVOTS.jsonl.gz",event)
                work.bump("LP_pivots_completed",1)
                work.complete(active.pop())
            work.bump("LP_calls_attempted",1)
            lp=solve(*gradients,gradient,F(1,16),checkpoint,reserve,emit,state)
            work.bump("LP_calls_returned",1)
            for reservation in list(active):
                work.complete(reservation)
            active.clear()
            values=tuple(number(v) for v in lp["primal"])
            positive=lp["certificate"]["classification"]=="positive_reference_direction"
            cert=dict(schema="hepta.hard-mac.direction-certificate.v1",seed=seed,
                cost_source=receipt["files"][name],cost_publication=receipt["publication"],
                original_bias_hex=cost["original_bias_hex"],gradients=cost["gradients"],
                cost_gradient=cost["cost_gradient"],LP=lp)
            output.json("CERTIFICATE_"+label+".json",cert)
            tables=[]
            for k in range(8):
                proposed=candidate(cost["original_bias_hex"],values,gradients+[gradient],k)
                proposed.update(schema="hepta.root-law-bias.hard-mac-candidate.v1",seed=seed,
                    qualified=proposed["algebraically_eligible"] and positive,
                    actual_directional_products=proposed["actual_products"],
                    new_gradient_calls=0,no_positive_reference_direction=not positive)
                raw=struct.pack("<64d",*[float.fromhex(v) for v in proposed["proposed_bias_hex"]])
                proposed["candidate_bias_sha256"]=hashlib.sha256(raw).hexdigest()
                output.json("CANDIDATE_"+label+"_"+str(k)+".json",proposed)
                tables.append(proposed)
                work.bump("candidate_slots_formed",1)
            output.json("SEED_"+label+".json",dict(seed=seed,LP_classification=lp["certificate"]["classification"],
                exact_LP_value=lp["certificate"]["optimal_value"],candidate_count=8,
                qualified_count=sum(row["qualified"] for row in tables),
                all_candidates_from_original=True,new_endpoint_calls=0,complete=True))
            certificates[label]=dict(cost_source=receipt["files"][name],LP=lp["certificate"],
                                    algebraically_qualified=sum(row["qualified"] for row in tables))
            finished.append(seed)
        need(finished==list(SEEDS) and work.actual["LP_calls_returned"]==3
             and work.actual["candidate_slots_formed"]==24, "all_three_LPs_and_24_slots")
        for name,pin in consumed.items():
            read_pinned(root/name,pin,work,checkpoint,1<<24)
    except BaseException as error:
        first=dict(type=type(error).__name__,message=str(error),traceback=traceback.format_exc())
    finally:
        try:
            output.close()
        except BaseException as error:
            if first is None:
                first=dict(type=type(error).__name__,message=str(error),traceback=traceback.format_exc())
    return dict(schema="hepta.hard-mac.direction-preparation-result.v1",
        passed=first is None and finished==list(SEEDS) and not output.errors,failure=first,
        completed_seeds=finished,certificates=certificates,solver_states=states,work=work.report(),
        io_before_result=output.report(),wall_before_result_ns=time.perf_counter_ns()-wall,
        cpu_before_result_ns=time.process_time_ns()-cpu,
        new_model_calls=0,new_reverse_API_calls=0,new_gradient_extractions=0,new_endpoint_calls=0,
        LP_profile="weak_quality_pixel_cost",strict_margin_LP_executed=False,
        no_finite_step_success_guarantee=True,holdout_read=False,production_adopted=False)
