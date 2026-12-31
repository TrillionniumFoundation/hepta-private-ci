"""Real plan paths with persistent prefixes, exact hook costs, and local outbox delivery."""
from pathlib import Path
import time
import torch
from shared_capture_copy_catalog_v1.copy_catalog import AXES,PRICE_SPEC
from .q_io import write,identity,canonical,preserve_failure,bound_time
from .q_session import Session,model_flags
from .q_fixed_session import FixedSession
from .q_meter import Meter,stage_costs
from .q_outputs import slot_one_copy,export_and_ack
from .q_raw_guard import RawGuard

def save_prefix(session,meter,directory,name):
    return write(Path(directory)/(name+".json"),dict(view=session.view(),meter=meter.totals(),process_local_physical_by_kind=meter.rows,
        native_history=session.native_history(),joint_history=session.joint.history))

def final_result(session,meter,directory,started,previous_meter=None,previous_observations=0):
    session.check_model_unchanged()
    fees,costs,used=stage_costs(session)
    totals={a:meter.totals()[a]+(0 if previous_meter is None else previous_meter[a]) for a in AXES[:3]}
    if totals!={a:used[a] for a in AXES[:3]}:raise ValueError("actual model hooks equal full owner charges")
    if len(meter.observations)+previous_observations!=used["neural_calls"]:
        raise ValueError("every original neural root has a real pending admission observation")
    if session.joint.control["phase"]!="TERMINAL":raise ValueError("actual cleanup and close")
    output=export_and_ack(session,meter,Path(directory)/"EMISSIONS.f32",directory)
    if output["bytes"]!=used["output_bytes"]:raise ValueError("actual logical output payload bytes")
    value=session.value()
    if value is None:
        setup=PRICE_SPEC["selector_fixed_ticks"]+PRICE_SPEC["owner_operation_ticks"];work=0
        selected=dict(image_mode=session.mode,video=4,key=session.plan["key"])
    else:
        setup,work=value["setup_fee_ticks"],value["native_completed_work"]
        selected=value["selected_plan"]
        if fees!=[r["fee_rate_ticks"] for r in selected["steps"]]:
            raise ValueError("same-owner actual slot fees equal saved native plan")
    view=session.view()
    write(Path(directory)/"OWNER_FINAL.json",view["owner"])
    write(Path(directory)/"STAGE_COSTS.json",costs)
    result=dict(schema="hepta.copy-catalog-actual-trajectory.v1",complete=True,
        request=session.registry.request,policy=session.key,selected_profile=selected,
        forced_functional_only=session.key.startswith("functional_"),common_problem=session.problem,
        bindings=session.bindings,model_family_generation=session.registry.generation,
        future_target_values_read=False,output=output,stage_fee_ticks=fees,
        setup_fee_ticks=setup,native_work=work,value=value,actual_physical=totals,
        process_local_physical_by_kind=meter.rows,
        logical_output_bytes=output["bytes"],owner_run=view["owner"]["run"],
        final_frontiers=view["frontiers"],final_members=view["members"],
        model_parameter_digests=session.registry.parameter_digests(),model_flags=model_flags(session.registry.pool),
        raw_attempts=session.registry.raw_attempts,raw_returns=session.registry.raw_returns,
        native_history=session.native_history(),host_whole_case_seconds=time.perf_counter()-started,
        timing_includes_owner_io_native_wait_and_models=True,full_setup_ndu_value=None,
        partial_resume=previous_meter is not None,fresh_native_calls=0 if previous_meter is not None else None,
        local_consumer_acknowledged=True,external_delivery_acknowledged=False)
    write(Path(directory)/"RESULT.json",result);return result

def run_case(pool,bank,request_id,directory,inputs,key,deadline,live):
    directory=Path(directory);directory.mkdir(parents=True,mode=0o700)
    started=time.perf_counter();session=meter=guard=None;primary=None;repeat=None
    rng=torch.get_rng_state().clone();live.update(stage="register",directory=str(directory),
        request_id=request_id,policy=key)
    try:
        bound_time(deadline);guard=RawGuard(bank,directory/"raw_admission")
        session=(Session(pool,bank,request_id,directory,inputs.session_arguments()) if key=="ndu" else
                 FixedSession(pool,bank,request_id,directory,key))
        guard.attach(session);live["session"]=session
        meter=Meter(session,deadline,directory/"admission_observations");live["meter"]=meter
        save_prefix(session,meter,directory,"REGISTERED")
        live["stage"]="setup";session.setup();save_prefix(session,meter,directory,"SETUP")
        if key=="ndu":
            live["stage"]="paid_select"
            try:session.plan()
            except ValueError as error:
                if str(error)!="unsupported condition: no train capture after self-exclusion":raise
                view=session.view();receipts=list((directory/"native").rglob("RECEIPT.json"))
                result=dict(schema="hepta.copy-catalog-unsupported.v1",complete=False,
                    supported=False,coverage_missing=True,request=session.registry.request,policy=key,
                    reason=str(error),actual_meter=meter.totals(),owner=view["owner"],
                    native_history=session.native_history(),native_work=0 if not receipts else None,
                    setup_fee_ticks=PRICE_SPEC["selector_fixed_ticks"]+
                        view["owner"]["run"]["used_operations"]*PRICE_SPEC["owner_operation_ticks"],
                    generation_value=None,full_setup_ndu_value=None,no_replacement=True)
                write(directory/"UNSUPPORTED.json",result)
                if (any(meter.totals().values()) or view["owner"]["run"]["used_operations"]!=3
                        or not session.joint.failed or receipts):raise ValueError("unsupported precharged failure")
                session.check_model_unchanged()
                if not torch.equal(rng,torch.get_rng_state()):raise ValueError("unsupported RNG")
                write(directory/"CASE_GATE.json",dict(passed=True,unsupported=True,rng_unchanged=True,
                    result=identity((directory/"UNSUPPORTED.json").read_bytes())))
                return result
            save_prefix(session,meter,directory,"PLANNED")
            from .q_owner_checks import repeat_plan_check
            repeat=repeat_plan_check(session,meter,directory)
        copy_readout=None
        for slot in range(8):
            bound_time(deadline);live["stage"]="slot"+str(slot);session.step()
            save_prefix(session,meter,directory,"SLOT_"+str(slot))
            if slot==1:copy_readout=slot_one_copy(session,meter,directory)
        live["stage"]="cleanup_close";session.finish()
        result=final_result(session,meter,directory,started)
        if not torch.equal(rng,torch.get_rng_state()):raise ValueError("frozen inference RNG")
        write(directory/"RAW_ADMISSION.json",dict(records=guard.rows,all_reads_pending=all(
            r["owner_checked"] and r["original_reader_entered"] and r["returned"] for r in guard.rows)))
        write(directory/"CASE_GATE.json",dict(passed=True,rng_unchanged=True,model_flags_unchanged=True,
            repeated_plan_rejected=None if repeat is None else repeat["passed"],
            copy_slot1=copy_readout,result=identity((directory/"RESULT.json").read_bytes())))
        return result
    except BaseException as error:
        primary=error;preserve_failure(directory/"FAILED.json",error,{
            "live":lambda:{k:v for k,v in live.items() if k not in ("session","meter")},
            "session":lambda:None if session is None else session.view(),
            "native":lambda:[] if session is None else session.native_history(),
            "meter":lambda:None if meter is None else dict(rows=meter.rows,observations=meter.observations),
            "raw":lambda:[] if guard is None else guard.rows,
            "joint_history":lambda:None if session is None else session.joint.history})
        raise
    finally:
        secondary=None
        for item in (meter,guard):
            if item is not None:
                try:item.close()
                except BaseException as error:secondary=secondary or error
        if primary is None and secondary is not None:raise secondary
