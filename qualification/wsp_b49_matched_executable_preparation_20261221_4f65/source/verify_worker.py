"""Fixed stored-endpoint comparison, after both independent arms have ended."""
from fractions import Fraction as F
import json
import math
from pathlib import Path
import struct
import time
import traceback
import common_problem
import exact_numeric as exact
import matched_io as io
import runtime_environment


def arm_endpoint(protocol,arm,protocol_sha):
    root=Path(protocol["output"])/arm
    parent=json.loads((root/"PARENT_STAGE.json").read_bytes())
    io.need(isinstance(parent,dict),"parent stage object")
    io.need(parent["key"]==protocol["scientific_key"] and parent["protocol_sha256"]==protocol_sha
            and parent["stage"]==arm and parent["no_retry"] is True, "fixed completed arm identity")
    if parent.get("complete") is not True:
        return None,{"available":False,"reason":"arm did not complete cleanly"}
    io.need({"child_reaped","exit_code","timed_out","failure","cleanup_errors","result_parse_error",
             "unmatched_started_completed","work_accounting"}.issubset(parent),"complete parent terminal schema")
    io.need(parent.get("child_reaped") is True and type(parent.get("exit_code")) is int
            and parent["exit_code"]==0 and parent.get("timed_out") is False
            and parent.get("failure") is None and parent.get("cleanup_errors")==[]
            and parent.get("result_parse_error") is None and parent.get("unmatched_started_completed")==[]
            and parent.get("work_accounting")=="complete_result_and_durable_intents",
            "complete parent must be reaped with unambiguous successful accounting")
    io.need(isinstance(parent.get("artifacts"),list),"parent artifact inventory")
    artifacts={x["name"]:x for x in parent["artifacts"]}
    io.need(len(artifacts)==len(parent["artifacts"]),"unique parent artifact names")
    claim=json.loads(io.checked({"path":str(root/"STAGE_CLAIM.json"),
        **{k:artifacts["STAGE_CLAIM.json"][k] for k in ("bytes","sha256")}}))
    io.need(claim=={"key":protocol["scientific_key"],"protocol_sha256":protocol_sha,"stage":arm},
            "pinned original stage claim")
    result_raw=io.checked({"path":str(root/"RESULT.json"),**{k:artifacts["RESULT.json"][k] for k in ("bytes","sha256")}})
    result=json.loads(result_raw)
    io.need(isinstance(result,dict),"arm result object")
    io.need(result["protocol_sha256"]==protocol_sha and result["scientific_key"]==protocol["scientific_key"]
            and result["arm"]==arm and result["scientific_completed"] is True
            and type(result["exit_code"]) is int and result["exit_code"]==0,
            "complete endpoint result binding")
    counts=result.get("counts")
    io.need(isinstance(counts,dict) and all(type(k) is str and bool(k) and type(v) is int and v>=0
            for k,v in counts.items()),"complete endpoint nonnegative integer counts")
    io.need(all(counts.get(k[:-8]+"_completed")==v for k,v in counts.items() if k.endswith("_started")),
            "complete endpoint operation counts paired")
    if arm=="direct":
        expected={"conic_construction":1,"conic_solve":1}
    else:
        io.need(arm=="bp","known endpoint arm")
        expected={"bp_step":1000,"surrogate_forward":1001,"neural_backward":1000,"adam_update":1000,"projection":1000}
        io.need(type(counts.get("projection_norm_completed")) is int
                and counts.get("projection_norm_started")==counts["projection_norm_completed"]
                and 2000<=counts["projection_norm_completed"]<=66000,"fixed BP projection norm budget")
    io.need(all(counts.get(k+suffix)==v for k,v in expected.items() for suffix in ("_started","_completed")),
            "unique direct solve or fixed BP final-iterate budget")
    io.need(type(result.get("new_real_weight_candidates")) is int,"integer endpoint candidate count")
    if result["new_real_weight_candidates"]==0:
        io.need(arm=="direct" and result["status"]=="NO_SOLVED_DIRECT_ENDPOINT"
                and result["solver_terminal"]["status"]!="Solved"
                and "candidate" not in result and "QUARANTINED_CANDIDATE.safetensors" not in artifacts
                and all(counts.get(k,0)==0 for k in ("complete_parameter_candidates","candidate_checkpoints_written",
                    "storage_coordinate_started","storage_coordinate_completed")),
                "only unsolved direct arm without storage work has clean zero candidate")
        return None,{"available":False,"reason":result["status"]}
    io.need(result["new_real_weight_candidates"]==1 and result["counts"]["complete_parameter_candidates"]==1
            and result["counts"]["candidate_checkpoints_written"]==1
            and counts.get("storage_coordinate_started")==counts.get("storage_coordinate_completed")==49,
            "exactly one complete stored candidate per arm")
    if arm=="direct":io.need(result["solver_terminal"]["status"]=="Solved","sole solved direct endpoint")
    item=result["candidate"]
    io.need(item["name"]=="QUARANTINED_CANDIDATE.safetensors"
            and item==artifacts[item["name"]], "endpoint owner artifact identity")
    candidate=io.checked({"path":str(root/item["name"]),**{k:item[k] for k in ("bytes","sha256")}})
    return candidate,{"available":True,"candidate":item,"geometry":result["geometry"],
                      "arm_counts":result["counts"],"arm_parent_cost":parent}


def run(protocol,out,protocol_sha):
    counts,files={},[];start_cpu,start_wall=time.process_time(),time.monotonic()
    journal=out/"WORK_EVENTS.jsonl";limits=protocol["resources"]["verify"]
    result={"scientific_key":protocol["scientific_key"],"protocol_sha256":protocol_sha,"stage":"verify",
            "scientific_completed":False,"counts":counts,"new_real_weight_candidates":0,
            "new_solver_calls":0,"new_backward_calls":0,"body_calls":0,"value_DP_calls":0,
            "Fresh6_reads":0,"blind_reads":0,"historical2288_all_exposed":True,"deployment_eligible":False}
    def event(kind,**fields):io.event(journal,kind,counts=counts.copy(),**fields)
    def budget():
        io.need(time.process_time()-start_cpu<limits["cpu_soft_seconds"]-5,"verification CPU working budget")
        io.need(time.monotonic()-start_wall<limits["wait_timeout_seconds"]-5,"verification wall working budget")
    def write(name,raw):
        event("ARTIFACT_WRITE_INTENT",name=name,**io.pin(raw));item=io.write(out/name,raw);files.append(item)
        event("ARTIFACT_WRITE_COMPLETED",name=name,**io.pin(raw));return item
    def save(name,value):return write(name,io.encoded(value))
    def increment(name):counts[name]=counts.get(name,0)+1
    exit_code=1
    try:
        modules,profile=runtime_environment.configure(protocol,"verify");np=modules["numpy"]
        save("NUMERIC_ENVIRONMENT.json",profile)
        problem,common=common_problem.load(protocol,np)
        d={role:io.checked(protocol["raw_input_pins"][role]) for role in
           ("BP4","R","H2288","MASKS","LABELS","BASELINE_Q6","BASELINE_ACTIONS","SELECTION")}
        parent,_=exact.tensors(d["BP4"]);reference,_=exact.tensors(d["R"])
        endpoints={"baseline":d["BP4"]};admissions={}
        for arm in ("direct","bp"):
            candidate,admission=arm_endpoint(protocol,arm,protocol_sha);admissions[arm]=admission
            if candidate is not None:endpoints[arm]=candidate
        result["arm_admission"]=admissions
        selected=set(common["training_support_positions"])
        selection=json.loads(d["SELECTION"])
        io.need(selected==set(selection["selected_positions"]) and len(selected)==2271,"frozen support")
        H_fraction=exact.f64_values(io.checked(common["arrays"]["H.f64le"]))
        lower=exact.f64_values(io.checked(common["arrays"]["LOWER.f64le"]))
        upper=exact.f64_values(io.checked(common["arrays"]["UPPER.f64le"]))
        exact_scores={};geometry={}
        for arm,raw in endpoints.items():
            head,_=exact.tensors(raw)
            allowed=set(range(17384,17576))|set(range(17588,17592))
            io.need(all(a==b for index,(a,b) in enumerate(zip(raw,d["BP4"],strict=True)) if index not in allowed),"all non-B bytes fixed")
            r4=sum(((a-b)**2 for first,second in zip(head,reference,strict=True) for a,b in zip(first,second,strict=True)),F(0))
            eta=max(abs(a-b) for a,b in zip(head[3],parent[3],strict=True))
            geometry[arm]={"full196_to_R_squared":str(r4),"parent_B49_Linf":str(eta),"pass":r4<=16 and eta<=F(1,2)}
            if arm!="baseline":io.need(geometry[arm]["pass"]==admissions[arm]["geometry"]["geometry_pass"],"independent radius/box gate agrees")
            total=F(0);violations=0
            for row in range(2271):
                if row%128==0:
                    budget();event("EXACT_OBJECTIVE_BATCH_INTENT",arm=arm,first_row=row,maximum_rows=min(128,2271-row))
                increment(arm+"_exact_objective_rows_started")
                z=sum((H_fraction[49*row+j]*head[3][j] for j in range(49)),F(0))
                low=max(F(0),lower[row]-z);high=max(F(0),z-upper[row])
                total+=low**2+high**2;violations+=int(low>0 or high>0)
                increment(arm+"_exact_objective_rows_completed")
                if (row+1)%128==0 or row==2270:event("EXACT_OBJECTIVE_BATCH_COMPLETED",arm=arm,last_row=row)
            value=total/(2*2271)
            exact_scores[arm]={"interval_squared_loss_exact":str(value),"interval_squared_loss_float":float(value),
                               "violated_frozen_inner_intervals":violations,"rows":2271}
        save("EXACT_STORED_OBJECTIVE.json",exact_scores);save("INDEPENDENT_STORED_GEOMETRY.json",geometry)
        baseline_q=None;baseline_actions=None;qualities={}
        def head_pass(arm,raw):
            nonlocal baseline_q,baseline_actions
            _,words=exact.tensors(raw)
            w2=np.frombuffer(words["network.w2"],dtype="<f4").astype("<f8").reshape(4,48).copy()
            b2=np.frombuffer(words["network.b2"],dtype="<f4").astype("<f8").copy()
            io.need(w2.flags.c_contiguous and b2.flags.c_contiguous,"original row GEMV shape/layout")
            for name,array in (("network.w2",w2),("network.b2",b2)):
                for original,value in zip(struct.unpack("<"+"I"*(len(words[name])//4),words[name]),array.ravel(),strict=True):
                    io.need(F.from_float(float(value))==exact.ieee_word_fraction(original,8,23,127),"exact F32-to-F64 lift")
                    increment("F32_lift_words_checked")
            buffers={name:bytearray() for name in ("HEAD4.f64le","Q6.f64le","P.f64le","ACTIONS.u8","MATCHES.u8")}
            failures=[];protected=[];old_q_diff=[];old_action_diff=[];q03_diff=[];repairs=[];regressions=[]
            completed=0
            event("HEAD_PASS_INTENT",arm=arm,maximum_rows=2288,maximum_scalar_sigmoids=2288)
            try:
                for row in range(2288):
                    if row%128==0:
                        budget();event("HEAD_BATCH_INTENT",arm=arm,first_row=row,maximum_rows=min(128,2288-row))
                    h=np.frombuffer(d["H2288"][384*row:384*(row+1)],dtype="<f8").copy()
                    legal=[x for x in range(6) if d["MASKS"][6*row+x]];target=d["LABELS"][row]
                    io.need(target in legal and len(legal) in (3,4,5),"frozen label and legal actions")
                    increment(arm+"_head_matvecs_started");four=w2@h+b2;increment(arm+"_head_matvecs_completed")
                    increment(arm+"_scalar_sigmoids_started")
                    probability=float(1/(1+np.exp(-np.clip(four[3],-700,700))))
                    increment(arm+"_scalar_sigmoids_completed")
                    q=[0.,*four[:3].tolist(),1-2*probability,2*probability-1]
                    io.need(all(math.isfinite(x) for x in q),"finite original head")
                    increment(arm+"_argmax_calls_started");winner=legal[0]
                    for action in legal[1:]:
                        increment(arm+"_argmax_comparisons_started")
                        if q[action]>q[winner]:winner=action
                        increment(arm+"_argmax_comparisons_completed")
                    increment(arm+"_argmax_calls_completed")
                    all_comparisons=True
                    for action in legal:
                        if action==target:continue
                        increment(arm+"_target_comparisons_started")
                        passed=q[target]>q[action] if action<target else q[target]>=q[action]
                        all_comparisons=all_comparisons and passed
                        increment(arm+"_target_comparisons_completed")
                        if row in selected:
                            increment(arm+"_protected_comparisons_completed")
                            protected.append({"state_position":row,"target":target,"competitor":action,"strict":action<target,
                                              "target_f64le":struct.pack("<d",q[target]).hex(),
                                              "competitor_f64le":struct.pack("<d",q[action]).hex(),"passed":bool(passed)})
                    io.need((winner==target)==all_comparisons,"first-legal argmax and all pairwise predicates agree")
                    qraw=struct.pack("<6d",*q)
                    buffers["HEAD4.f64le"].extend(four.astype("<f8",copy=False).tobytes())
                    buffers["Q6.f64le"].extend(qraw);buffers["P.f64le"].extend(struct.pack("<d",probability))
                    buffers["ACTIONS.u8"].append(winner);buffers["MATCHES.u8"].append(int(winner==target))
                    if row in selected and winner!=target:failures.append(row)
                    if arm=="baseline":
                        if qraw!=d["BASELINE_Q6"][48*row:48*(row+1)]:old_q_diff.append(row)
                        if winner!=d["BASELINE_ACTIONS"][row]:old_action_diff.append(row)
                    else:
                        if qraw[:32]!=baseline_q[48*row:48*row+32]:q03_diff.append(row)
                        if baseline_actions[row]!=target and winner==target:repairs.append(row)
                        if baseline_actions[row]==target and winner!=target:regressions.append(row)
                    completed=row+1
                    if completed%128==0 or completed==2288:event("HEAD_BATCH_COMPLETED",arm=arm,last_row=row)
            finally:
                suffix="" if completed==2288 else "_PARTIAL"
                for name,value in buffers.items():write(arm.upper()+suffix+"_"+name,bytes(value))
                save(arm.upper()+"_PROGRESS.json",{"complete_rows":completed,"counts":counts.copy(),
                     "uncompleted_batch_work_unknown_if_interrupted":True})
                save(arm.upper()+suffix+"_PROTECTED_COMPARISONS.private.json",protected)
            io.need(completed==2288 and counts[arm+"_head_matvecs_completed"]==2288
                    and counts[arm+"_protected_comparisons_completed"]==7515
                    and counts[arm+"_target_comparisons_completed"]==7582,"complete actual readout budget")
            if arm=="baseline":
                baseline_q=bytes(buffers["Q6.f64le"]);baseline_actions=bytes(buffers["ACTIONS.u8"])
            matches=buffers["MATCHES.u8"]
            return {"correct2288":sum(matches),"correct_protected2271":sum(matches[i] for i in selected),
                    "correct_same50":sum(matches[i] for i in selection["same50_positions"]),
                    "correct_unconstrained_exposed17":sum(matches[i] for i in selection["unconstrained_positions"]),
                    "protected_failure_positions":failures,"all7515_protected_comparisons_pass":not failures,
                    "Q03_difference_positions_from_current_baseline":q03_diff,
                    "old_baseline_Q_byte_difference_positions":old_q_diff,"old_baseline_action_difference_positions":old_action_diff,
                    "repairs_relative_to_current_baseline":repairs,"regressions_relative_to_current_baseline":regressions}
        for arm in ("baseline","direct","bp"):
            if arm in endpoints and geometry[arm]["pass"]:
                qualities[arm]=head_pass(arm,endpoints[arm])
        runtime_environment.final_check()
        for arm in ("direct","bp"):
            if arm in qualities:
                io.need(not qualities[arm]["Q03_difference_positions_from_current_baseline"],"all fixed Q03 actual words unchanged")
        save("ACTUAL_QUALITY.private.json",qualities)
        result.update(scientific_completed=True,status="FROZEN_MATCHED_COMPARISON_COMPLETE",
                      full_three_arm_comparison_complete=set(qualities)=={"baseline","direct","bp"},
                      exact_stored_objectives=exact_scores,geometry=geometry,actual_quality=qualities,
                      quality_does_not_select_or_modify_endpoints=True,NDU_or_OOS_qualification=False)
        exit_code=0
    except BaseException as error:
        result.update(status="FAILED_CLOSED",error_type=type(error).__name__,error=str(error))
        try:write("EXCEPTION.txt",traceback.format_exc().encode())
        except BaseException as secondary:result["exception_persistence_error"]=repr(secondary)
    finally:
        result.update(exit_code=exit_code,CPU_seconds=time.process_time()-start_cpu,
                      wall_seconds=time.monotonic()-start_wall,completed_artifacts=files.copy(),automatic_retry=False)
        save("RESULT.json",result);print(json.dumps(result,sort_keys=True),flush=True)
        if exit_code:raise SystemExit(exit_code)
