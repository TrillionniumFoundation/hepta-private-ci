"""Original 4x48 F64 readout only, with all saved H/terminal words; no body."""
import gzip
import hashlib
import json
import struct
import sys
import time
import traceback
import zipfile
from pathlib import Path
import durable
import build_head_protocol


def main(protocol_path, output):
    durable.checks_enabled()
    protocol=json.loads(protocol_path.read_bytes())
    chain={role:durable.checked(protocol[role]) for role in build_head_protocol.SLOTS}
    if protocol!=build_head_protocol.derive(chain):raise ValueError("conditional head protocol differs from the unique admitted derivation")
    import numpy as np
    import threadpoolctl
    import target_rows
    import coordinate_binding
    import load_shared_problem as common
    assert protocol["review_complete"] and protocol["maximum_solver_calls"]==0
    assert sys.version.startswith("3.14.4 ") and np.__version__=="2.4.6"
    counts,files={},[]; wall,cpu=time.monotonic(),time.process_time()
    journal=output/"WORK_EVENTS.jsonl"
    def event(kind,**fields):durable.event(journal,kind,counts=counts.copy(),**fields)
    result=dict(scientific_key=protocol["scientific_key"],scientific_completed=False,
                status="READOUT_ADMISSION_STARTED",counts=counts,new_full_Actor_calls=0,new_body_calls=0,
                new_tanh_sigmoid_calls=0,new_value_DP_calls=0,new_training_steps=0,new_solver_calls=0,
                new_weight_candidates=0,Fresh6_read=False,blind_data_read=False)
    def checked(pin):
        raw=Path(pin["path"]).read_bytes()
        assert len(raw)==pin["bytes"] and hashlib.sha256(raw).hexdigest()==pin["sha256"]
        return raw
    def write(name,raw):
        event("ARTIFACT_WRITE_INTENT",name=name,**durable.pin(raw))
        durable.write_bytes(output/name,raw)
        item=dict(name=name,bytes=len(raw),sha256=hashlib.sha256(raw).hexdigest());files.append(item)
        event("ARTIFACT_WRITE_COMPLETED",name=name,**durable.pin(raw))
        return item
    def save(name,value):
        raw=(json.dumps(value,sort_keys=True,separators=(",",":"),allow_nan=False)+"\n").encode()
        return write(name,gzip.compress(raw,mtime=0) if name.endswith(".gz") else raw)
    def budget(stage,index):
        result["last_stage"],result["last_index"]=stage,index
        if time.process_time()-cpu>protocol["resource"]["cpu_seconds"]-5:raise TimeoutError("readout CPU")
        if time.monotonic()-wall>protocol["resource"]["wall_seconds"]-5:raise TimeoutError("readout wall")
    exit_code=1
    try:
        event("FROZEN_READOUT_CHAIN_ADMITTED",solver_protocol_sha256=protocol["solver_protocol_sha256"])
        threadpoolctl.threadpool_limits(limits=1)
        pools=threadpoolctl.threadpool_info()
        assert all(x["num_threads"]==1 for x in pools)
        assert any(x["internal_api"]=="openblas" and x["version"]=="0.3.31" for x in pools)
        save("NUMERICAL_ENVIRONMENT.json",dict(python=sys.version,numpy=np.__version__,threadpools=pools))
        accepted=json.loads(checked(protocol["accepted_solver_result"]))
        assert accepted["scientific_key"]==protocol["solver_key"]
        assert accepted["scientific_completed"] and accepted["exit_code"]==0
        assert accepted["status"]=="READY_FOR_ORIGINAL_ENVIRONMENT_HEAD_CHECK"
        assert accepted["counts"]["solver_calls"]==accepted["counts"]["candidate_checkpoints_created"]==1
        assert accepted["original46686_pass"] and accepted["original_outer_box_pass"] and accepted["full_target_exact_pass"]
        assert {k:protocol["candidate"][k] for k in ("bytes","sha256")}=={k:accepted["candidate"][k] for k in ("bytes","sha256")}
        baseline=json.loads(gzip.decompress(checked(protocol["e6_model"])))
        candidate=json.loads(gzip.decompress(checked(protocol["candidate"])))
        assert coordinate_binding.non_q_fields(baseline)==coordinate_binding.non_q_fields(candidate)
        assert common.head(np,baseline)[147:].tobytes()==common.head(np,candidate)[147:].tobytes()
        records=target_rows.load_group_records(Path(protocol["group_records"]["path"]),protocol["group_records"])
        checked(protocol["original_archive"])
        archive=zipfile.ZipFile(protocol["original_archive"]["path"])
        actual=archive.read("scientific/RESULT.json")
        assert actual==records["data"]["ORIGINAL_E6_RESULT.json"]
        actual_result=json.loads(actual)
        assert actual_result["candidate"]["sha256"]==protocol["e6_model"]["sha256"]
        pins={p["path"]:p for p in actual_result["fully_completed_artifacts"]}
        def member(pin):
            assert pin==pins[pin["path"]]
            raw=archive.read("scientific/"+pin["path"])
            assert len(raw)==pin["bytes"] and hashlib.sha256(raw).hexdigest()==pin["sha256"]
            return raw
        def heads(model,arm):
            event("READOUT_PASS_INTENT",arm=arm,maximum_head_matvecs=48139,maximum_argmax_calls=48139)
            w2=np.asarray(model["network"]["w2"]);b2=np.asarray(model["network"]["b2"])
            assert w2.shape==(4,48) and b2.shape==(4,) and w2.dtype.str==b2.dtype.str=="<f8"
            assert w2.flags.c_contiguous and b2.flags.c_contiguous
            out4=np.empty((48139,4),dtype="<f8"); actions=np.empty(48139,dtype="u1")
            valid_out=valid_actions=0
            try:
                for gid,group in enumerate(records["groups"]):
                    if gid%256==0:
                        budget(arm+"_4x48_readout",gid)
                        event("READOUT_BATCH_INTENT",arm=arm,first_group=gid,maximum_groups=min(256,48139-gid))
                    key=group["key"];h=np.frombuffer(key[:384],dtype="<f8").copy()
                    assert h.shape==(48,) and h.flags.c_contiguous and h.tobytes()==key[:384]
                    counts[arm+"_head_matvecs_started"]=gid+1
                    out=w2 @ h+b2
                    counts[arm+"_head_matvecs_completed"]=gid+1
                    assert out.shape==(4,) and np.isfinite(out).all()
                    out4[gid]=out;valid_out=gid+1
                    q=np.asarray([0.,*out[:3].tolist(),*struct.unpack("<2d",key[390:])],dtype="<f8")
                    mask=np.frombuffer(key[384:390],dtype="u1").astype(bool)
                    assert mask.any()
                    counts[arm+"_argmax_calls_started"]=gid+1
                    action=np.argmax(np.where(mask,q,-np.inf))
                    counts[arm+"_argmax_calls_completed"]=gid+1
                    actions[gid]=action;valid_actions=gid+1
                    if (gid+1)%256==0 or gid==48138:event("READOUT_BATCH_COMPLETED",arm=arm,last_group=gid)
            finally:
                suffix="" if valid_out==48139 else "_PARTIAL"
                write(arm.upper()+suffix+"_OUT4.f64le",out4[:valid_out].tobytes())
                suffix="" if valid_actions==48139 else "_PARTIAL"
                write(arm.upper()+suffix+"_ACTIONS.u8",actions[:valid_actions].tobytes())
                save(arm.upper()+"_READOUT_PROGRESS.json",dict(valid_output_rows=valid_out,valid_action_rows=valid_actions,
                     counts=counts.copy(),complete=valid_out==valid_actions==48139,uncompleted_batch_work_unknown_if_killed=True))
            counts[arm+"_head_matvecs"]=counts[arm+"_head_matvecs_completed"]
            counts[arm+"_argmax_calls"]=counts[arm+"_argmax_calls_completed"]
            event("READOUT_PASS_COMPLETED",arm=arm)
            return out4,actions
        reference,ref_actions=heads(baseline,"reference_e6")
        failures=[]; axes=json.loads(records["data"]["CASE_AXIS.private.json"])
        assert len(axes)==177
        expected_offset=0
        for axis in axes:
            assert axis["first_global_row"]==expected_offset
            hraw=member(axis["H48"]);actions=member(axis["actions"])
            fpath=axis["H48"]["path"].replace("candidate_H48.f64le","candidate_FORWARD.f64le")
            forward=member(pins[fpath])
            assert len(forward)==400*axis["states"]
            for state in range(axis["states"]):
                row=axis["first_global_row"]+state;gid=records["ids"][row]
                if row%256==0:event("REFERENCE_RAW_ROW_BATCH_INTENT",first_row=row,maximum_rows=min(256,76984-row))
                counts["reference_raw_state_checks_started"]=row+1
                key=records["keys"][gid]
                assert key[:384]==hraw[384*state:384*(state+1)]
                assert key[390:]==forward[400*state+32:400*state+48]
                expected=forward[400*state+8:400*state+32]+forward[400*state+56:400*state+64]
                observed=reference[gid].tobytes()
                if observed!=expected or ref_actions[gid]!=actions[state]:
                    failures.append(dict(global_row=row,group=gid,observed_hex=observed.hex(),expected_hex=expected.hex(),
                                         observed_action=int(ref_actions[gid]),expected_action=actions[state]))
                counts["reference_raw_state_word_and_action_checks"]=row+1
                counts["reference_raw_state_checks_completed"]=row+1
                if (row+1)%256==0 or row==76983:event("REFERENCE_RAW_ROW_BATCH_COMPLETED",last_row=row)
            expected_offset+=axis["states"]
        assert expected_offset==76984
        assert counts["reference_raw_state_word_and_action_checks"]==76984
        save("REFERENCE_NUMERICAL_MISMATCHES.private.json.gz",failures)
        if failures:
            result.update(scientific_completed=True,status="ORIGINAL_NUMERICAL_SEMANTICS_NOT_REPRODUCED",reference_failed_states=len(failures),candidate_head_calls=0)
            exit_code=0;return
        observed,actions=heads(candidate,"candidate")
        assert observed[:,3].tobytes()==reference[:,3].tobytes()
        failed_groups=[];failed_states=[]
        event("CANDIDATE_GROUP_TARGET_COMPARISONS_INTENT",maximum_groups=48139)
        for gid,group in enumerate(records["groups"]):
            counts["candidate_group_target_checks_started"]=gid+1
            if int(actions[gid])!=group["target"]:
                failed_groups.append(dict(group=gid,target=group["target"],actual=int(actions[gid])))
            counts["candidate_group_target_checks_completed"]=gid+1
        event("CANDIDATE_GROUP_TARGET_COMPARISONS_COMPLETED")
        # This is an actual second loop over all raw rows, not a derived count label.
        for row,(item,gid) in enumerate(zip(records["rows"],records["ids"])):
            if row%256==0:event("CANDIDATE_RAW_ROW_BATCH_INTENT",first_row=row,maximum_rows=min(256,76984-row))
            counts["candidate_raw_state_target_checks_started"]=row+1
            assert bytes(item["legal_mask"])==records["keys"][gid][384:390]
            if int(actions[gid])!=item["target"]:failed_states.append(row)
            counts["candidate_raw_state_target_checks_completed"]=row+1
            if (row+1)%256==0 or row==76983:event("CANDIDATE_RAW_ROW_BATCH_COMPLETED",last_row=row)
        assert counts["candidate_group_target_checks_completed"]==48139
        assert counts["candidate_raw_state_target_checks_completed"]==76984
        counts["candidate_complete_group_target_checks"]=counts["candidate_group_target_checks_completed"]
        counts["candidate_complete_raw_state_target_checks"]=counts["candidate_raw_state_target_checks_completed"]
        save("ACTUAL_TARGET_FAILURES.private.json.gz",dict(groups=failed_groups,raw_rows=failed_states))
        checked(protocol["original_archive"])
        result.update(scientific_completed=True,status="COMPLETE_ORIGINAL_ENVIRONMENT_STORED_HEAD_TARGETS_PASSED" if not failed_groups else "STORED_HEAD_TARGETS_FAILED",
                      all_targets_passed=not failed_groups,failed_groups=len(failed_groups),failed_states=len(failed_states),
                      reference_raw_words_reproduced=True,fixed_B49_raw_words_unchanged=True,
                      complete_current177_conditional_R3_value_non_decrease_inferred=not failed_groups,
                      e6_non_decrease_or_new_quality_validation_claimed=False)
        exit_code=0
    except BaseException as exc:
        result.update(status="FAILED_CLOSED",error_type=type(exc).__name__,error=str(exc))
        write("EXCEPTION.txt",traceback.format_exc().encode())
    finally:
        result.update(cpu_seconds=time.process_time()-cpu,wall_seconds=time.monotonic()-wall,exit_code=exit_code,completed_artifacts=files.copy())
        save("RESULT_PUBLIC.json",result);print(json.dumps(result,sort_keys=True),flush=True)
        if exit_code:raise SystemExit(exit_code)


if __name__=="__main__":
    durable.checks_enabled()
    main(Path(sys.argv[1]),Path(sys.argv[2]))
