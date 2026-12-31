"""Production three-member paths with observed retained bounds and actual paid hooks."""
from pathlib import Path
import time
import torch
from shared_capture_three_setup_compute_v1.three_contract import AXES,FIXED_SETUP_TICKS
from shared_capture_copy_catalog_qualification_v1.q_meter import Meter,stage_costs
from shared_capture_copy_catalog_qualification_v1.q_outputs import slot_one_copy,export_and_ack
from .tq_session import Session,model_flags
from .tq_setup_observer import SetupObserver
from .tq_access import AccessGuard
from .tq_io import write,identity,canonical,deep,preserve_failure,bound_time

def save_prefix(session,meter,directory,name,table=None,stage=None):
    storage=session.owner.storage_receipt(session.run_id)
    row=dict(view=session.view(),meter=meter.totals(),process_local_physical_by_kind=meter.rows,
        native_history=session.native_history(),joint_history=session.joint.history,actual_storage=storage)
    if table is not None:
        value=session.value();plan=next(p for p in table["plans"] if p["key"]==value["selected_key"])
        bound=next(r for r in plan["stages"] if r["stage"]==stage)
        row.update(proved_stage=bound,actual_within_proved_stage=storage["retained_bytes"]<=bound["retained_upper"])
    pin=write(Path(directory)/(name+".json"),row)
    if table is not None and not row["actual_within_proved_stage"]:
        raise ValueError("actual serialized snapshots/outbox exceed this same setup prefix bound")
    return pin

def final_result(session,meter,directory,started,previous=None,table=None):
    session.check_model_unchanged()
    fees,costs,used=stage_costs(session);value=session.value();plan=value["selected_plan"]
    totals={a:meter.totals()[a]+(0 if previous is None else previous["physical"][a]) for a in AXES[:3]}
    count=len(meter.observations)+(0 if previous is None else previous["observation_count"])
    expected_ops=1+plan["generation_owner_operations"]+plan["cleanup_owner_operations"]+1
    if (totals!={a:used[a] for a in AXES[:3]} or count!=used["neural_calls"]
            or fees!=[r["fee_rate_ticks"] for r in plan["steps"]]
            or tuple(used[a] for a in AXES)!=tuple(plan["physical_cost"])
            or session.joint.control["phase"]!="TERMINAL"
            or session.owner.inspect(session.run_id)["run"]["used_operations"]!=expected_ops):
        raise ValueError("actual models, all owner tickets, slot costs and planned four axes agree")
    if value["setup_fee_ticks"]!=FIXED_SETUP_TICKS+value["native_completed_work"]:
        raise ValueError("same declared one-ticket setup tariff plus observed native work")
    if table is not None:save_prefix(session,meter,directory,"BEFORE_ACK",table,"close")
    output=export_and_ack(session,meter,Path(directory)/"EMISSIONS.f32",directory)
    if output["bytes"]!=used["output_bytes"]:raise ValueError("actual logical output bytes")
    view=session.view();write(Path(directory)/"OWNER_FINAL.json",view["owner"])
    write(Path(directory)/"STAGE_COSTS.json",costs)
    result=dict(schema="hepta.copy-three-actual-trajectory.v1",complete=True,
        request=session.registry.request,policy=session.policy,common_problem=session.problem,
        bindings=session.bindings,model_family_generation=session.registry.generation,
        future_target_values_read=False,output=output,stage_fee_ticks=fees,
        setup_fee_ticks=value["setup_fee_ticks"],native_work=value["native_completed_work"],value=value,
        actual_physical=totals,process_local_physical_by_kind=meter.rows,logical_output_bytes=output["bytes"],
        owner_run=view["owner"]["run"],final_frontiers=view["frontiers"],final_members=view["members"],
        model_parameter_digests=session.registry.parameter_digests(),model_flags=model_flags(session.registry.pool),
        raw_attempts=session.registry.raw_attempts,raw_returns=session.registry.raw_returns,
        native_history=session.native_history(),records=session.records,
        host_current_process_case_seconds=time.perf_counter()-started,
        host_whole_recovered_case_seconds=None if previous is not None else time.perf_counter()-started,
        host_fragment_is_not_whole_recovery=previous is not None,
        complete_measured_host_cost_ticks=None,net_value_in_measured_cost_units=None,full_setup_ndu_value=None,
        partial_resume=previous is not None,fresh_native_calls=0 if previous is not None else None,
        local_consumer_acknowledged=True,external_delivery_acknowledged=False)
    write(Path(directory)/"RESULT.json",result);return result

def run_case(pool,bank,request,directory,inputs,policy,deadline,live,guards=None):
    directory=Path(directory);directory.mkdir(parents=True,mode=0o700)
    started=time.perf_counter();session=meter=access=observer=None;primary=None
    rng=torch.get_rng_state().clone();live.update(stage="register",directory=str(directory),policy=policy)
    try:
        bound_time(deadline);access=AccessGuard(bank,directory/"raw_admission")
        session=Session(pool,bank,request,directory,policy,inputs.session_arguments());access.attach(session)
        live["session"]=session;meter=Meter(session,deadline,directory/"admission_observations");live["meter"]=meter
        save_prefix(session,meter,directory,"REGISTERED")
        observer=SetupObserver(session,directory/"setup_observer")
        live["stage"]="paid_setup";session.setup()
        save_prefix(session,meter,directory,"SETUP",observer.table,"committed-setup")
        if guards is not None:guards(session,meter,directory)
        copy=None
        for slot in range(8):
            bound_time(deadline);live["stage"]="slot"+str(slot);session.step()
            save_prefix(session,meter,directory,"SLOT_"+str(slot),observer.table,"slot-"+str(slot))
            if slot==1:copy=slot_one_copy(session,meter,directory)
        from shared_capture_three_setup_compute_v1 import controller_dispatch as dispatch
        live["stage"]="cleanup"
        session._run("cleanup",dispatch.cleanup,"three.cleanup")
        save_prefix(session,meter,directory,"CLEANUP",observer.table,"cleanup")
        session._run("close",dispatch.close,"three.close")
        save_prefix(session,meter,directory,"CLOSED",observer.table,"close")
        result=final_result(session,meter,directory,started,table=observer.table)
        if not torch.equal(rng,torch.get_rng_state()):raise ValueError("inference RNG changed")
        native=result["value"]["native_successful_calls"];planner=session.planner
        successful_native=int(planner.runner is not None and planner.runner.completed==1)
        if native!=successful_native or any(not r["admission_checked"] or not r["returned"] for r in access.rows):
            raise ValueError("real invocation and every raw access matched an actual pending ticket")
        write(directory/"RAW_ADMISSION.json",dict(records=access.rows,all_reads_pending=True))
        write(directory/"CASE_GATE.json",dict(passed=True,rng_unchanged=True,model_flags_unchanged=True,
            copy_slot1=copy,source_producers_actual_observed=observer.scope.record()["producers"],
            actual_route=result["value"]["route"],native_invocations_observed=0 if planner.runner is None else planner.runner.started,
            analytical_branch_coverage=result["value"]["route"]=="analytic_direct",
            native_branch_coverage=result["value"]["route"]=="one_native",
            observer_extra_host_work_measured=True,
            result=identity((directory/"RESULT.json").read_bytes())))
        return result
    except BaseException as error:
        primary=error;preserve_failure(directory/"FAILED.json",error,{
            "live":lambda:{k:v for k,v in live.items() if k not in ("session","meter")},
            "session":lambda:None if session is None else session.view(),
            "native":lambda:[] if session is None else session.native_history(),
            "meter":lambda:None if meter is None else dict(rows=meter.rows,observations=meter.observations),
            "raw":lambda:[] if access is None else access.rows,
            "joint_history":lambda:None if session is None else session.joint.history})
        raise
    finally:
        secondary=None
        for item in (observer,meter,access):
            if item is not None:
                try:item.close()
                except BaseException as error:secondary=secondary or error
        if primary is None and secondary is not None:raise secondary
