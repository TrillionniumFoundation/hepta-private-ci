"""One real slot1 commit exit79; the sole fresh successor never receives raw or native."""
from dataclasses import asdict
from pathlib import Path
import hashlib,os,time
import torch
from shared_capture_three_setup_compute_v1.bounded_codec import decode
from shared_capture_conditional_data_v1.capture_registry import ModelPool
from shared_capture_conditional_data_v1.policy_inputs import PolicyInputs
from shared_capture_copy_catalog_qualification_v1.q_meter import Meter
from shared_capture_copy_catalog_qualification_v1.q_outputs import slot_one_copy
from .tq_contract import REQUEST,DATA_SOURCE_SHA,CRASH_CODE
from .tq_inputs import RestoreInputs,restored_arguments
from .tq_session import Session,model_flags
from .tq_access import AccessGuard
from .tq_setup_observer import SetupObserver
from .tq_cases import save_prefix,final_result
from .tq_io import read,decoded,write,identity,canonical,resources,preserve_failure,bound_time

def intercept_commit(session,meter,bank,rng,directory,guard,table):
    original=session.owner.complete_batch
    def intercept(batch_id,completions):
        frontiers=original(batch_id,completions)
        if batch_id!="three.slot.1":return frontiers
        with session.owner._connect() as db:
            saved=dict(db.execute("SELECT * FROM snapshots WHERE run_id=? AND process_id=?",
                (session.run_id,"controller")).fetchone())
        if hashlib.sha256(saved["payload"]).hexdigest()!=saved["payload_digest"] or saved["state_digest"]!=frontiers[0].state_digest:
            raise ValueError("actual committed controller snapshot identity")
        state=decode(saved["payload"]);batch=session.owner.inspect_batch(session.run_id,batch_id)
        if state["slot"]!=2 or session.joint.control["slot"]!=1 or batch["outcome"]!="committed":
            raise ValueError("DB slot2, local slot1, completed original owner transaction")
        from shared_capture_three_setup_compute_v1.value_state import read_value
        value=read_value(state["value_json"]);plan=value["selected_plan"]
        actual_storage=session.owner.storage_receipt(session.run_id)
        limit=next(p for p in table["plans"] if p["key"]==plan["key"])
        limit=next(s for s in limit["stages"] if s["stage"]=="slot-1")["retained_upper"]
        row=dict(schema="hepta.copy-three-committed-exit.v1",exit_code=CRASH_CODE,pid=os.getpid(),
            db_slot=state["slot"],local_slot=session.joint.control["slot"],controller=state,
            controller_raw_identity=identity(saved["payload"]),owner=session.owner.inspect(session.run_id),
            actual_batch=batch,committed_frontiers=[asdict(x) for x in frontiers],
            physical=meter.totals(),observation_count=len(meter.observations),observations=meter.observations,
            raw_attempts=session.registry.raw_attempts,raw_returns=session.registry.raw_returns,
            raw_admission=guard.rows,value=value,native_history=session.native_history(),
            actual_storage=actual_storage,proved_prefix_retained=limit,
            model_parameters_unchanged=session.registry.parameter_digests()==session.before_parameters,
            model_flags_unchanged=model_flags(session.registry.pool)==session.before_flags,
            rng_unchanged=torch.equal(rng,torch.get_rng_state()),resources=resources())
        write(Path(directory)/"COMMITTED_EXIT_79.json",row)
        if (not all(row[k] for k in ("model_parameters_unchanged","model_flags_unchanged","rng_unchanged"))
                or actual_storage["retained_bytes"]>limit
                or row["owner"]["run"]["used_operations"]!=4+2*int(plan["video"]>0)):
            raise ValueError("actual prefix work, owner operations and retained bound")
        os._exit(CRASH_CODE)
    session.owner.complete_batch=intercept

def run_crash(repo,inputs,directory,deadline):
    directory=Path(directory);session=meter=guard=observer=None;primary=None
    try:
        bank=PolicyInputs(inputs.root/"policy",inputs.pin_for("policy/POLICY_MANIFEST.json")["sha256"],DATA_SOURCE_SHA)
        pool=ModelPool(repo,bank);guard=AccessGuard(bank,directory/"crash_raw_admission")
        session=Session(pool,bank,REQUEST,directory,"prefix_bounds_then_one_native",inputs.session_arguments())
        guard.attach(session);meter=Meter(session,deadline,directory/"crash_admission_observations")
        observer=SetupObserver(session,directory/"crash_setup_observer");rng=torch.get_rng_state().clone()
        session.setup();write(directory/"PAID_VALUE.json",session.value())
        save_prefix(session,meter,directory,"CRASH_SETUP",observer.table,"committed-setup")
        session.step();save_prefix(session,meter,directory,"CRASH_SLOT_0",observer.table,"slot-0")
        intercept_commit(session,meter,bank,rng,directory,guard,observer.table)
        bound_time(deadline);session.step()
        raise AssertionError("actual post-commit process exit79 not observed")
    except BaseException as error:
        primary=error;preserve_failure(directory/"CRASH_FAILED.json",error,{
            "session":lambda:None if session is None else session.view(),
            "meter":lambda:None if meter is None else meter.totals(),
            "native":lambda:[] if session is None else session.native_history(),
            "raw":lambda:[] if guard is None else guard.rows});raise
    finally:
        secondary=None
        for item in (observer,meter,guard):
            if item is not None:
                try:item.close()
                except BaseException as error:secondary=secondary or error
        if primary is None and secondary is not None:raise secondary

def run_resume(repo,root,directory,config,deadline):
    directory=Path(directory);session=meter=None;primary=None;started=time.perf_counter()
    try:
        previous=decoded(read(directory/"COMMITTED_EXIT_79.json",config["expected_commit"]))
        bank=RestoreInputs(root,config["policy_manifest_sha256"])
        pool=ModelPool(repo,bank)
        session=Session(pool,bank,REQUEST,directory,"prefix_bounds_then_one_native",restored_arguments(config["metadata"]))
        meter=Meter(session,deadline,directory/"fresh_admission_observations");rng=torch.get_rng_state().clone()
        old={p["process_id"]:p for p in previous["owner"]["processes"]}
        new={p["process_id"]:p for p in session.owner.inspect(session.run_id)["processes"]}
        initial=dict(before=old,after=new,controller=session.joint.control,raw_attempts=bank.raw_attempts,
            planner_is_none=session.planner is None,meter=meter.totals(),resources=resources())
        write(directory/"FRESH_INITIAL.json",initial)
        if set(old)!=set(new) or set(new)!={"controller","image","video"}:
            raise ValueError("all three and only three members restored together")
        for k in old:
            if new[k]["epoch"]!=old[k]["epoch"]+1 or any(new[k][x]!=old[k][x] for x in ("revision","state_digest","binding","status")):
                raise ValueError("all three actual epochs fenced, other frontier fields preserved")
        if (session.joint.control!=previous["controller"] or session.value()!=previous["value"]
                or session.planner is not None or bank.raw_attempts or any(meter.totals().values())):
            raise ValueError("the complete stored value/proof and state alone resume")
        table=decoded(read(directory/"crash_setup_observer"/"SETUP_SCOPE.json"))["table"]
        copy=slot_one_copy(session,meter,directory)
        for slot in range(2,8):
            bound_time(deadline);session.step()
            save_prefix(session,meter,directory,"FRESH_SLOT_"+str(slot),table,"slot-"+str(slot))
        from shared_capture_three_setup_compute_v1 import controller_dispatch as dispatch
        session._run("cleanup",dispatch.cleanup,"three.cleanup")
        save_prefix(session,meter,directory,"FRESH_CLEANUP",table,"cleanup")
        session._run("close",dispatch.close,"three.close")
        result=final_result(session,meter,directory,started,previous,table)
        gate=dict(passed=False,pid=os.getpid(),first_pid=previous["pid"],raw_attempts=bank.raw_attempts,
            planner_is_none=session.planner is None,native_calls=0,suffix_physical=meter.totals(),
            prefix_physical=previous["physical"],copy_slot1=copy,
            suffix_owner_operations=result["owner_run"]["used_operations"]-previous["owner"]["run"]["used_operations"],
            stored_value_exact=result["value"]==previous["value"],rng_unchanged=torch.equal(rng,torch.get_rng_state()),
            fresh_source_files=bank.verify_unchanged(),result=identity(read(directory/"RESULT.json")))
        gate["passed"]=(gate["pid"]!=gate["first_pid"] and gate["raw_attempts"]==0
            and gate["planner_is_none"] and gate["stored_value_exact"] and gate["rng_unchanged"]
            and gate["suffix_owner_operations"]==(9 if result["value"]["selected_plan"]["video"]==0
                 else 14 if result["value"]["selected_plan"]["video"]==4
                 else 7+2*result["value"]["selected_plan"]["video"]))
        write(directory/"FRESH_GATE.json",gate)
        if not gate["passed"]:raise ValueError("fresh raw-free native-free exact suffix")
        return result
    except BaseException as error:
        primary=error;preserve_failure(directory/"FRESH_FAILED.json",error,{
            "session":lambda:None if session is None else session.view(),
            "meter":lambda:None if meter is None else meter.totals()});raise
    finally:
        if meter is not None:
            try:meter.close()
            except BaseException:
                if primary is None:raise
