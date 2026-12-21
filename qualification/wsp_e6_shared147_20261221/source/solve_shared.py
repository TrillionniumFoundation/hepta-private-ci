"""One reviewed shared Q147 convex call; at most one stored F32 candidate."""
import copy
import gzip
import hashlib
import json
import math
import struct
import sys
import time
import traceback
from fractions import Fraction as F
from pathlib import Path
import durable


def main(protocol_path, output):
    durable.checks_enabled()
    protocol = json.loads(protocol_path.read_bytes())
    assert protocol["review_complete"] and protocol["maximum_solver_calls"] == 1
    for item in protocol["dependency_pins"].values():durable.checked(item)
    sys.path.insert(0, protocol["vendor"])
    import numpy as np
    import scipy
    import scipy.sparse as sp
    import clarabel
    import threadpoolctl
    import load_shared_problem as common
    import coordinate_binding
    import exact_shared_final
    import exact_domain
    import target_rows
    import compile_conic
    assert (np.__version__, scipy.__version__, clarabel.__version__) == ("2.3.5","1.17.0","0.11.1")
    start_wall, start_cpu = time.monotonic(), time.process_time()
    counts, files, partial_storage = {}, [], []
    journal=output/"WORK_EVENTS.jsonl"
    def event(kind,**fields):durable.event(journal,kind,counts=counts.copy(),**fields)
    result = dict(scientific_key=protocol["scientific_key"], scientific_completed=False,
                  status="ADMISSION_STARTED", counts=counts, new_full_Actor_calls=0,
                  new_body_calls=0, new_value_DP_calls=0, training_steps=0,
                  Fresh6_read=False, blind_data_read=False, old_scientific_keys_replayed=False)
    def write(name, raw):
        path = output/name
        event("ARTIFACT_WRITE_INTENT",name=name,**durable.pin(raw))
        durable.write_bytes(path,raw)
        pin = dict(name=name, bytes=len(raw), sha256=hashlib.sha256(raw).hexdigest())
        files.append(pin)
        event("ARTIFACT_WRITE_COMPLETED",name=name,**durable.pin(raw))
        return pin
    def save(name, obj):
        raw = (json.dumps(obj,sort_keys=True,separators=(",",":"),allow_nan=False)+"\n").encode()
        return write(name, gzip.compress(raw,mtime=0) if name.endswith(".gz") else raw)
    def budget(stage,index):
        result["last_stage"],result["last_index"] = stage,index
        if time.process_time()-start_cpu > protocol["resource"]["cpu_seconds"]-5:
            raise TimeoutError("CPU scientific budget")
        if time.monotonic()-start_wall > protocol["resource"]["wall_seconds"]-5:
            raise TimeoutError("wall scientific budget")
    def checked(pin):
        raw = Path(pin["path"]).read_bytes()
        assert len(raw)==pin["bytes"] and hashlib.sha256(raw).hexdigest()==pin["sha256"]
        return raw
    exit_code = 1
    try:
        event("SCIENTIFIC_WORKER_ENTERED",maximum_solver_calls=1,maximum_candidates=1)
        threadpoolctl.threadpool_limits(limits=1)
        pools = threadpoolctl.threadpool_info()
        assert all(x["num_threads"] == 1 for x in pools)
        save("NUMERICAL_ENVIRONMENT.json",dict(python=sys.version,numpy=np.__version__,
             scipy=scipy.__version__,clarabel=clarabel.__version__,threadpools=pools))
        data = {name:checked(pin) for name,pin in protocol["shared_inputs"].items()}
        upstream = json.loads(checked(protocol["upstream_protocol"]))
        event("ORIGINAL_SHARED_DECODE_INTENT",old_predicates=46686)
        compiled = common.load_problem(np,data,upstream,counts,budget)
        event("ORIGINAL_SHARED_DECODE_COMPLETED")
        model = json.loads(gzip.decompress(checked(protocol["e6_model"])))
        e6_raw32 = checked(protocol["e6_q147"])
        e6_lift = checked(protocol["e6_lift"])
        e6 = np.frombuffer(e6_raw32,dtype="<f4").astype("<f8")
        assert e6.shape==(147,) and e6.tobytes()==e6_lift
        assert common.head(np,model).tobytes()==e6_lift+compiled["theta0"][147:].tobytes()
        assert coordinate_binding.non_q_fields(model)==coordinate_binding.non_q_fields(compiled["model"])
        records = target_rows.load_group_records(Path(protocol["group_records"]["path"]),protocol["group_records"])
        counts["full_group_records_admitted"] = 48139; counts["all_raw_targets_admitted"] = 76984
        domain = exact_domain.make_domain(compiled)
        save("EXACT_STORAGE_DOMAIN.json",dict(domain,rho=[str(x) for x in domain["rho"]]))
        event("CONIC_COMPILE_INTENT",maximum_raw_target_comparisons=212182,full_groups=48139)
        a,b,linear_dimension,compile_result = compile_conic.compile_problem(
            compiled,records,domain,F(protocol["target_active_positive_reserve"]),save,write,budget)
        event("CONIC_COMPILE_COMPLETED")
        settings = clarabel.DefaultSettings()
        for key,value in protocol["solver_settings"].items(): setattr(settings,key,value)
        assert str(settings)==protocol["solver_settings_repr"]
        save("SOLVER_INTENT.json",dict(solver_calls_before=0,maximum=1,settings_repr=str(settings),
             objective="0.5*||q-e6||^2",support_at_most=147,prior_family_support_at_most=1,
             original_domain_infeasibility_proof_claimed=False))
        counts["solver_constructions_started"] = 1
        event("SOLVER_CONSTRUCTION_INTENT",maximum_iterations=200)
        solver = clarabel.DefaultSolver(sp.eye(147,format="csc"),-e6,a,b,
                 [clarabel.NonnegativeConeT(linear_dimension),clarabel.SecondOrderConeT(148)],settings)
        counts["solver_constructions_completed"] = 1
        counts["solver_calls_started"] = 1
        event("SOLVER_CALL_INTENT",maximum_calls=1,time_limit_seconds=300)
        solution = solver.solve()
        counts["solver_calls_completed"] = counts["solver_calls"] = 1
        counts["optimizer_internal_iterations"] = int(solution.iterations)
        event("SOLVER_CALL_COMPLETED",status=str(solution.status))
        summary = {name:float(getattr(solution,name)) for name in
                   ("obj_val","obj_val_dual","solve_time","r_prim","r_dual")}
        summary = {k:v if math.isfinite(v) else repr(v) for k,v in summary.items()}
        summary.update(status=str(solution.status),iterations=int(solution.iterations),
                       original_stored_F32_infeasibility_proved=False,
                       raw_objective_expression="0.5*q.T*q - e6.T*q",
                       omitted_geometric_objective_constant_exact=str(sum((F.from_float(float(x))**2 for x in e6),F(0))/2))
        for role,values in (("x",solution.x),("z",solution.z),("s",solution.s)):
            write("SOLVER_TERMINAL_"+role+".f64le",np.asarray(values,dtype="<f8").tobytes())
        save("SOLVER_TERMINAL_STATUS.json",summary)
        result["solver"] = summary
        if str(solution.status)!="Solved":
            result.update(status="FROZEN_CONSERVATIVE_NUMERICAL_DOMAIN_"+str(solution.status),
                          scientific_completed=True, new_weight_candidates=0)
            exit_code=0
            return
        budget("single_terminal_F32_lowering",0)
        counts["candidate_lowerings_started"] = 1
        event("F32_LOWERING_INTENT",maximum_coordinates=147,maximum_candidates=1)
        def lower_progress(kind,index,row):
            counts["terminal_parameter_RN32_"+kind]=index+1
            if kind=="started" and index%49==0:
                event("RN32_BATCH_INTENT",first_coordinate=index,maximum_coordinates=49)
            if kind=="completed":
                partial_storage.append(row)
                if index==146:counts["candidate_parameter_vectors_completed"]=1
                if (index+1)%49==0:event("RN32_BATCH_COMPLETED",last_coordinate=index)
        raw32,details = exact_domain.lower_once(solution.x,domain,progress=lower_progress)
        counts["candidate_lowerings_completed"] = 1
        counts["terminal_parameter_RN32_conversions"] = 147
        counts["terminal_parameter_clips"] = sum(x["clipped"] for x in details)
        save("STORED_Q147_WORD_DETAILS.json",details)
        stored = np.frombuffer(raw32,dtype="<f4").astype("<f8")
        write("CANDIDATE_Q147.f32le",raw32); write("CANDIDATE_Q147_EXACT_LIFT.f64le",stored.tobytes())
        candidate = copy.deepcopy(model)
        for action in range(3):
            candidate["network"]["w2"][action] = stored[49*action:49*action+48].tolist()
            candidate["network"]["b2"][action] = float(stored[49*action+48])
        assert coordinate_binding.non_q_fields(candidate)==coordinate_binding.non_q_fields(model)
        raw_model = gzip.compress((json.dumps(candidate,sort_keys=True,separators=(",",":"),allow_nan=False)+"\n").encode(),mtime=0)
        counts["candidate_checkpoint_write_intents"] = 1
        event("CANDIDATE_CHECKPOINT_WRITE_INTENT",maximum=1,**durable.pin(raw_model))
        candidate_pin = write("QUARANTINED_CANDIDATE_MODEL.json.gz",raw_model)
        counts["candidate_checkpoints_created"] = 1
        event("CANDIDATE_CHECKPOINT_WRITE_COMPLETED")
        restored = json.loads(gzip.decompress((output/candidate_pin["name"]).read_bytes()))
        theta = common.head(np,restored)
        assert theta.tobytes()==stored.tobytes()+compiled["theta0"][147:].tobytes()
        assert coordinate_binding.non_q_fields(restored)==coordinate_binding.non_q_fields(model)
        outer_pass = all(abs(F.from_float(float(x))-p)<=compiled["halfside"]
                         for x,p in zip(stored,compiled["parent_exact"][:147]))
        counts["stored_original_outer_box_checks"] = 147
        event("ORIGINAL_EXACT_GATE_INTENT",maximum_checks=46686)
        original = exact_shared_final.check(compiled,theta,counts,budget)
        event("ORIGINAL_EXACT_GATE_COMPLETED",passed=original["passed"])
        save("ORIGINAL_46686_EXACT_CHECK.json",original)
        event("COMPLETE_TARGET_EXACT_GATE_INTENT",maximum_raw_comparisons=212182,maximum_exact_Q_forms=144417)
        target = target_rows.check_exact_targets(records,[F.from_float(float(x)) for x in stored],save,budget)
        event("COMPLETE_TARGET_EXACT_GATE_COMPLETED",passed=target["passed"])
        save("ALL_TARGETS_EXACT_CHECK.json",target)
        passed = outer_pass and original["passed"] and target["passed"]
        result.update(scientific_completed=True,status="READY_FOR_ORIGINAL_ENVIRONMENT_HEAD_CHECK" if passed else "STORED_CANDIDATE_REJECTED_BY_COMPLETE_EXACT_GATE",
                      new_weight_candidates=1,candidate=candidate_pin,original_outer_box_pass=outer_pass,
                      original46686_pass=original["passed"],full_target_exact_pass=target["passed"],
                      actual_head_qualified=False,new_quality_validation_claimed=False,
                      stored_squared_distance_e6_exact=str(sum(((F.from_float(float(x))-F.from_float(float(y)))**2 for x,y in zip(stored,e6)),F(0))),
                      actual_changed_Q_words=sum(x!=y for x,y in zip(struct.unpack("<147I",raw32),struct.unpack("<147I",e6_raw32))))
        exit_code=0
    except BaseException as exc:
        result.update(status="FAILED_CLOSED",error_type=type(exc).__name__,error=str(exc))
        write("EXCEPTION.txt",traceback.format_exc().encode())
    finally:
        if partial_storage and not counts.get("candidate_lowerings_completed"):
            save("PARTIAL_F32_COORDINATES.private.json.gz",partial_storage)
        result["new_weight_candidates"]=counts.get("candidate_parameter_vectors_completed",0)
        result.update(cpu_seconds=time.process_time()-start_cpu,wall_seconds=time.monotonic()-start_wall,
                      exit_code=exit_code,completed_artifacts=files.copy())
        save("RESULT_PUBLIC.json",result)
        print(json.dumps(result,sort_keys=True),flush=True)
        if exit_code: raise SystemExit(exit_code)


if __name__ == "__main__":
    durable.checks_enabled()
    main(Path(sys.argv[1]),Path(sys.argv[2]))
