"""One independent numerical arm, one final storage pass, no quality access."""
import json
import math
from pathlib import Path
import time
import traceback
import common_problem
import matched_core as core
import matched_io as io
import runtime_environment


def run(protocol, arm, out, protocol_sha):
    counts, state, files = {}, {}, []
    start_cpu,start_wall=time.process_time(),time.monotonic()
    result={"scientific_key":protocol["scientific_key"],"protocol_sha256":protocol_sha,"arm":arm,
            "scientific_completed":False,"counts":counts,"new_real_weight_candidates":0,
            "quality_head_calls":0,"body_calls":0,"value_DP_calls":0,"blind_reads":0,"Fresh6_reads":0}
    journal=out/"WORK_EVENTS.jsonl"
    limits=protocol["resources"][arm]
    def event(kind,**fields):
        io.event(journal,kind,counts=counts.copy(),**fields)
    def budget():
        io.need(time.process_time()-start_cpu < limits["cpu_soft_seconds"]-5, "arm CPU working budget")
        io.need(time.monotonic()-start_wall < limits["wait_timeout_seconds"]-5, "arm working wall budget")
    def ledger(kind,fields):
        counts[kind]=counts.get(kind,0)+1
        if kind=="bp_step_started":
            budget()
            if (fields["step"]-1)%25==0:
                event("BP_BATCH_INTENT",first_step=fields["step"],maximum_steps=25)
        elif kind=="bp_step_completed" and fields["step"]%25==0:
            event("BP_BATCH_COMPLETED",last_step=fields["step"])
        elif kind.startswith("conic_"):
            if kind.endswith("_started"):budget()
            event(kind,**fields)
        io.need(counts.get("surrogate_forward_started",0)<=1001 and counts.get("neural_backward_started",0)<=1000
                and counts.get("adam_update_started",0)<=1000 and counts.get("projection_norm_started",0)<=66000,
                "fixed BP operation budget")
        io.need(counts.get("conic_solve_started",0)<=1 and counts.get("conic_construction_started",0)<=1,
                "single direct call")
    def write(name,raw):
        event("ARTIFACT_WRITE_INTENT",name=name,**io.pin(raw))
        item=io.write(out/name,raw);files.append(item)
        event("ARTIFACT_WRITE_COMPLETED",name=name,**io.pin(raw))
        return item
    def save(name,value):return write(name,io.encoded(value))
    def storage_progress(kind,index):
        counts[kind]=index+1
        if kind=="storage_coordinate_completed" and index==48:
            counts["complete_parameter_candidates"]=1
            result["new_real_weight_candidates"]=1
            event("COMPLETE_PARAMETER_VECTOR_OBSERVED",maximum_candidates=1)
    exit_code=1
    try:
        event("ARM_INTENT",maximum_final_candidates=1,maximum_scientific_solver_calls=int(arm=="direct"),
              maximum_neural_backwards=1000 if arm=="bp" else 0)
        modules,profile=runtime_environment.configure(protocol,arm)
        save("NUMERIC_ENVIRONMENT.json",profile)
        np=modules["numpy"]
        problem,metadata=common_problem.load(protocol,np)
        io.need(problem.H.shape==(2271,49), "actual scientific shape")
        event("COMMON_INPUTS_ADMITTED",common_metadata_sha256=protocol["common_metadata"]["sha256"],
              training_rows=2271,parameters=49,unconstrained17_quality_rows_read=False)
        parent=io.checked(protocol["raw_input_pins"]["BP4"])
        reference=io.checked(protocol["raw_input_pins"]["R"])
        numerical_start_cpu,numerical_start_wall=time.process_time(),time.monotonic()
        if arm=="direct":
            state["expected_settings_repr"]=protocol["direct_settings_repr"]
            parameters,solution=core.direct_once(problem,np,modules["sparse"],modules["clarabel"],ledger,
                                                protocol["direct_settings"],state)
            io.need(state["settings_repr"]==protocol["direct_settings_repr"], "all direct settings frozen")
            summary={"status":str(solution.status),"iterations":int(solution.iterations),
                     "raw_objective_is_2271_times_shared_loss":True}
            for field in ("obj_val","obj_val_dual","solve_time","r_prim","r_dual"):
                value=float(getattr(solution,field));summary[field]=value if math.isfinite(value) else repr(value)
            for field in ("x","z","s"):
                write("SOLVER_TERMINAL_"+field+".f64le",np.asarray(getattr(solution,field),dtype="<f8").tobytes())
            save("SOLVER_TERMINAL.json",summary);result["solver_terminal"]=summary
        else:
            io.need(arm=="bp" and protocol["bp_steps"]==1000, "one fixed autograd trajectory")
            parameters,trace=core.bp_once(problem,np,modules["torch"],ledger,state,steps=1000)
            io.need(counts["neural_backward_completed"]==counts["adam_update_completed"]==1000
                    and counts["surrogate_forward_completed"]==1001
                    and counts["projection_completed"]==1000, "completed fixed BP budget")
            save("BP_TRACE.private.json",trace)
        result["numerical_arm_CPU_seconds"]=time.process_time()-numerical_start_cpu
        result["numerical_arm_wall_seconds"]=time.monotonic()-numerical_start_wall
        if parameters is None:
            result.update(status="NO_SOLVED_DIRECT_ENDPOINT",scientific_completed=True)
            exit_code=0;return
        budget()
        terminal=write("FINAL_PARAMETERS.f64le",parameters.astype("<f8",copy=False).tobytes())
        result["final_parameters"]=terminal
        event("SINGLE_STORAGE_PASS_INTENT",maximum_coordinates=49,maximum_candidates=1,
              integrated_RN32_and_inward_clip=True)
        candidate,geometry,records=common_problem.store_once(parent,reference,parameters,storage_progress)
        counts["complete_parameter_candidates"]=1;result["new_real_weight_candidates"]=1
        event("SINGLE_STORAGE_PASS_COMPLETED",geometry_pass=geometry["geometry_pass"])
        save("STORAGE_COORDINATES.private.json",records)
        candidate_pin=write("QUARANTINED_CANDIDATE.safetensors",candidate)
        counts["candidate_checkpoints_written"]=1
        save("FULL196_R4_AND_BOX.json",geometry)
        io.need((out/candidate_pin["name"]).read_bytes()==candidate, "stored endpoint readback")
        runtime_environment.final_check()
        result.update(status="STORED_ENDPOINT_GEOMETRY_PASSED" if geometry["geometry_pass"] else "STORED_ENDPOINT_GEOMETRY_REJECTED",
                      scientific_completed=True,candidate=candidate_pin,geometry=geometry,
                      no_best_iterate_selection=True,no_quality_data_used=True)
        exit_code=0
    except BaseException as error:
        result.update(status="FAILED_CLOSED",error_type=type(error).__name__,error=str(error))
        try:write("EXCEPTION.txt",traceback.format_exc().encode())
        except BaseException as persistence_error:result["exception_persistence_error"]=repr(persistence_error)
    finally:
        if arm=="bp" and "parameters" in state and not result.get("scientific_completed"):
            try:
                tensor=state["parameters"]
                write("PARTIAL_BP_PARAMETERS.f64le",tensor.detach().numpy().astype("<f8",copy=False).tobytes())
                save("PARTIAL_BP_TRACE.private.json",state["trace"])
                optimizer_state=state["optimizer"].state.get(tensor,{})
                for name in ("exp_avg","exp_avg_sq"):
                    if name in optimizer_state:
                        write("PARTIAL_BP_"+name+".f64le",optimizer_state[name].detach().numpy().astype("<f8",copy=False).tobytes())
            except BaseException as error:result["partial_state_retention_error"]=repr(error)
        result.update(exit_code=exit_code,CPU_seconds=time.process_time()-start_cpu,
                      wall_seconds=time.monotonic()-start_wall,completed_artifacts=files.copy(),
                      unfinished_batches_may_have_unknown_work=True,automatic_retry=False,
                      partial_parameters_are_not_alternate_candidates=True)
        save("RESULT.json",result)
        print(json.dumps(result,sort_keys=True),flush=True)
        if exit_code:raise SystemExit(exit_code)
