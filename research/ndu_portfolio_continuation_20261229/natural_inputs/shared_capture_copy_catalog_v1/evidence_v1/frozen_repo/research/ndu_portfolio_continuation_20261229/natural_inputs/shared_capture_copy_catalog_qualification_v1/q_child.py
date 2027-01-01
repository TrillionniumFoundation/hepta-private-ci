"""Two real commit windows: slot1, then cleanup; only the first process has raw/native."""
from dataclasses import asdict
from pathlib import Path
import hashlib,os,time
import torch
from durable_real_forward_v1.durable_bridge import decode
from shared_capture_conditional_data_v1.capture_registry import ModelPool
from shared_capture_conditional_data_v1.policy_inputs import PolicyInputs
from .q_contract import REQUESTS,DATA_SOURCE_SHA
from .q_inputs import RestoreInputs,restored_arguments
from .q_session import Session,model_flags
from .q_meter import Meter
from .q_raw_guard import RawGuard
from .q_cases import save_prefix,final_result
from .q_outputs import slot_one_copy
from .q_io import read,decoded,write,identity,resources,preserve_failure,bound_time

def committed_exit(session,meter,bank,rng,directory,target,code,previous=None,guard=None):
    original=session.owner.complete_batch
    def intercept(batch_id,completions):
        frontiers=original(batch_id,completions)
        if batch_id!=target:return frontiers
        with session.owner._connect() as db:
            saved=dict(db.execute("SELECT * FROM snapshots WHERE run_id=? AND process_id=?",
                (session.run_id,"controller")).fetchone())
        if (hashlib.sha256(saved["payload"]).hexdigest()!=saved["payload_digest"]
                or saved["state_digest"]!=frontiers[0].state_digest):
            raise ValueError("actual committed controller state and serialization identities")
        state=decode(saved["payload"]);actual=session.owner.inspect_batch(session.run_id,batch_id)
        if actual["outcome"]!="committed":raise ValueError("real owner commit before local return")
        if code==77:
            valid=(state["conditional_slot"]==2 and session.joint.control["conditional_slot"]==1)
        else:
            valid=(state["phase"]=="CLEANED" and session.joint.control["phase"]=="READY"
                   and state["conditional_slot"]==session.joint.control["conditional_slot"]==8)
        if not valid:raise ValueError("the frozen actual DB/local crash boundary")
        physical={k:v+(0 if previous is None else previous["physical"][k]) for k,v in meter.totals().items()}
        count=len(meter.observations)+(0 if previous is None else previous["observation_count"])
        row=dict(schema="hepta.copy-catalog-committed-exit.v1",exit_code=code,pid=os.getpid(),
            target_batch=target,db_slot=state["conditional_slot"],local_slot=session.joint.control["conditional_slot"],
            db_phase=state["phase"],local_phase=session.joint.control["phase"],
            owner=session.owner.inspect(session.run_id),actual_batch=actual,
            committed_frontiers=[asdict(f) for f in frontiers],physical=physical,
            local_physical=meter.totals(),observation_count=count,observations=meter.observations,
            raw_attempts=session.registry.raw_attempts,raw_returns=session.registry.raw_returns,
            bank_raw_attempts=getattr(bank,"raw_attempts",None),bank_read_log=bank.read_log,
            raw_admission=[] if guard is None else guard.rows,value=session.value(),
            native_history=session.native_history(),model_flags=model_flags(session.registry.pool),
            model_parameters_unchanged=session.registry.parameter_digests()==session.before_parameters,
            model_flags_unchanged=model_flags(session.registry.pool)==session.before_flags,
            rng_unchanged=torch.equal(rng,torch.get_rng_state()),resources=resources(),
            previous_boundary=None if previous is None else identity(read(Path(directory)/"COMMITTED_EXIT_77.json")))
        write(Path(directory)/("COMMITTED_EXIT_"+str(code)+".json"),row)
        if not row["model_parameters_unchanged"] or not row["model_flags_unchanged"] or not row["rng_unchanged"]:
            raise ValueError("crash changed original parameters/flags/RNG")
        os._exit(code)
    session.owner.complete_batch=intercept

def run_crash(repo,inputs,directory,deadline):
    directory=Path(directory);session=meter=guard=None;primary=None
    try:
        bank=PolicyInputs(inputs.root/"policy",inputs.pin_for("policy/POLICY_MANIFEST.json")["sha256"],DATA_SOURCE_SHA)
        pool=ModelPool(repo,bank);guard=RawGuard(bank,directory/"crash_raw_admission")
        session=Session(pool,bank,REQUESTS[0],directory,inputs.session_arguments());guard.attach(session)
        meter=Meter(session,deadline,directory/"crash_admission_observations")
        rng=torch.get_rng_state().clone()
        session.setup();session.plan();write(directory/"PAID_VALUE.json",session.value())
        save_prefix(session,meter,directory,"CRASH_PLANNED")
        session.step();save_prefix(session,meter,directory,"CRASH_SLOT_0")
        committed_exit(session,meter,bank,rng,directory,"copy.slot.1",77,guard=guard)
        bound_time(deadline);session.step()
        raise AssertionError("actual slot1 commit did not exit77")
    except BaseException as error:
        primary=error;preserve_failure(directory/"CRASH_FAILED.json",error,{
            "session":lambda:None if session is None else session.view(),
            "meter":lambda:None if meter is None else meter.totals(),
            "raw":lambda:[] if guard is None else guard.rows});raise
    finally:
        secondary=None
        for item in (meter,guard):
            if item is not None:
                try:item.close()
                except BaseException as error:secondary=secondary or error
        if primary is None and secondary is not None:raise secondary

def check_restore(session,meter,bank,previous,directory,mode):
    old={p["process_id"]:p for p in previous["owner"]["processes"]}
    new={p["process_id"]:p for p in session.owner.inspect(session.run_id)["processes"]}
    row=dict(before=old,after=new,initial_view=session.view(),initial_meter=meter.totals(),
        raw_files_absent=True,raw_read_attempts=bank.raw_attempts,
        factory_is_none=session.factory is None,native_calls=0,mode=mode)
    write(Path(directory)/("RESUME_INITIAL_"+mode+".json"),row)
    if set(old)!=set(new) or len(old)!=4:raise ValueError("all four owner members restored")
    for k in old:
        if new[k]["epoch"]!=old[k]["epoch"]+1 or any(new[k][field]!=old[k][field] for field in (
                "revision","state_digest","status","binding","pending_operation")):
            raise ValueError("epoch fence alone changes on all four members")
    if (session.owner.inspect(session.run_id)["run"]!=previous["owner"]["run"]
            or session.value()!=previous["value"] or any(meter.totals().values())
            or bank.raw_attempts!=0 or session.factory is not None
            or model_flags(session.registry.pool)!=previous["model_flags"]):
        raise ValueError("no restore replan/input/charge/parameter change")
    return row

def run_resume(repo,resume_root,directory,config,deadline,mode):
    directory=Path(directory);session=meter=bank=None;primary=None;started=time.perf_counter()
    try:
        bank=RestoreInputs(resume_root,config["policy_manifest_sha256"])
        pool=ModelPool(repo,bank)
        previous=decoded(read(directory/("COMMITTED_EXIT_77.json" if mode=="resume_cleanup" else "COMMITTED_EXIT_78.json")))
        session=Session(pool,bank,REQUESTS[0],directory,restored_arguments(config["metadata"]))
        meter=Meter(session,deadline,directory/(mode+"_admission_observations"))
        rng=torch.get_rng_state().clone();gate=check_restore(session,meter,bank,previous,directory,mode)
        if mode=="resume_cleanup":
            if session.joint.control["conditional_slot"]!=2:raise ValueError("resume after slot1")
            gate["copy_slot1"]=slot_one_copy(session,meter,directory)
            write(directory/"RESUME_COPY_READOUT.json",gate)
            for slot in range(2,8):
                bound_time(deadline);session.step();save_prefix(session,meter,directory,"RESUMED_SLOT_"+str(slot))
            if bank.raw_attempts or any(session.registry.raw_attempts.values()):
                raise ValueError("continued model prefix must not read raw")
            bank.verify_unchanged()
            committed_exit(session,meter,bank,rng,directory,"copy.cleanup",78,previous)
            session.finish()
            raise AssertionError("actual cleanup commit did not exit78")
        if mode!="resume_close" or session.joint.control["phase"]!="CLEANED":
            raise ValueError("second fresh process only closes already committed cleanup")
        before_ops=session.owner.inspect(session.run_id)["run"]["used_operations"]
        session.finish()
        result=final_result(session,meter,directory,started,previous["physical"],previous["observation_count"])
        if (any(meter.totals().values()) or bank.raw_attempts or any(session.registry.raw_attempts.values())
                or session.owner.inspect(session.run_id)["run"]["used_operations"]!=before_ops+1
                or not torch.equal(rng,torch.get_rng_state())):
            raise ValueError("fresh close exactly one owner operation and zero raw/native/neural")
        bank.verify_unchanged()
        gate.update(passed=True,suffix_physical=meter.totals(),close_owner_operations=1,
            raw_reads=bank.raw_attempts,native_calls=0,model_calls=0,
            result=identity(read(directory/"RESULT.json")))
        write(directory/"RESUME_CLOSE_GATE.json",gate);return result
    except BaseException as error:
        primary=error;preserve_failure(directory/("FAILED_"+mode+".json"),error,{
            "session":lambda:None if session is None else session.view(),
            "meter":lambda:None if meter is None else dict(totals=meter.totals(),observations=meter.observations),
            "raw_attempts":lambda:getattr(bank,"raw_attempts",None)});raise
    finally:
        if meter is not None:
            try:meter.close()
            except BaseException:
                if primary is None:raise
