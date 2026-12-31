"""Four paid failures on the fixed request. Original reservations never become free."""
from pathlib import Path
import torch
from .tq_session import Session,model_flags
from .tq_access import AccessGuard
from .tq_fault_planner import FaultPlanner
from shared_capture_copy_catalog_qualification_v1.q_meter import Meter
from .tq_io import write,identity,canonical,deep,preserve_failure

def snapshot(session,meter,access):
    return deep(dict(view=session.view(),native=session.native_history(),meter=meter.totals(),
        raw=access.rows,parameters=session.registry.parameter_digests(),
        flags=model_flags(session.registry.pool),rng=identity(bytes(torch.get_rng_state().tolist()))))

def no_retry(session,meter,access,directory,kind):
    before=snapshot(session,meter,access);rows=[]
    request=[("controller",session.joint.binding)]+[(k,m.binding) for k,m in session.joint.members.items()]
    for label,call in (("retry",session.step if kind=="post_video_stem" else session.setup),
                       ("restore",lambda:session.owner.restore_portfolio(session.run_id,request))):
        caught=None
        try:call()
        except (ValueError,RuntimeError) as error:caught=dict(type=type(error).__name__,message=str(error)[:1024])
        after=snapshot(session,meter,access)
        row=dict(label=label,error=caught,before=before,after=after,
            passed=caught is not None and canonical(before)==canonical(after))
        rows.append(row);write(Path(directory)/("NO_RETRY_"+label+".json"),row)
        if not row["passed"]:raise ValueError("failed path retried, refunded or fenced")
    return rows

def run_fault(pool,bank,request,directory,inputs,deadline,kind):
    if kind not in ("bank_identity","malformed_native","post_w_persistence","post_video_stem"):
        raise ValueError("four predeclared failures")
    directory=Path(directory);directory.mkdir(mode=0o700)
    session=meter=access=hook=None;primary=None;live={}
    rng=torch.get_rng_state().clone()
    try:
        arguments=inputs.session_arguments()
        if kind=="bank_identity":
            original=inputs.load("train_bank.json")
            altered=bytes((original[0]^1,))+original[1:]
            write(directory/"BAD_BANK.json",altered,raw=True)
            arguments=dict(arguments,bank_path=directory/"BAD_BANK.json")
        policy="fixed_direct_copy4" if kind=="post_video_stem" else "prefix_bounds_then_one_native"
        access=AccessGuard(bank,directory/"raw_admission")
        session=Session(pool,bank,request,directory,policy,arguments);access.attach(session)
        meter=Meter(session,deadline,directory/"admission_observations")
        if kind in ("malformed_native","post_w_persistence"):
            injected=FaultPlanner(session.planner,kind,directory)
            session.planner=injected;session.joint.setup_planner=injected
        if kind=="post_video_stem":
            session.setup()
            def fail(module,args,output):
                live.update(real_stem_returned=True,meter_at_fault=meter.totals())
                raise RuntimeError("fixed post-video-stem qualification failure")
            hook=session.registry.models["video"].stem.register_forward_hook(fail)
            action=session.step
        else:action=session.setup
        before=snapshot(session,meter,access);caught=None
        try:action()
        except (ValueError,RuntimeError,OSError) as error:
            caught=dict(type=type(error).__name__,message=str(error)[:2048])
        after=snapshot(session,meter,access)
        planner=session.planner;runner=getattr(planner,"runner",None)
        records=[] if runner is None else deep(runner.records)
        last=planner.records[-1] if planner.records else {}
        row=dict(schema="hepta.copy-three-paid-fault.v1",kind=kind,passed=False,before=before,after=after,
            caught=caught,actual_physical=meter.totals(),observations=meter.observations,
            native_records=records,actual_native_attempts=0 if runner is None else runner.attempts,
            actual_native_started=0 if runner is None else runner.started,
            actual_native_completed=0 if runner is None else runner.completed,
            native_completed_work=last.get("native_completed_work"),
            declared_failed_setup_fee_ticks=last.get("failed_total_fee_ticks"),
            complete_measured_failure_cost_ticks=None,full_setup_ndu_value=None,
            injected_persistence_fault=kind=="post_w_persistence",
            actual_nonzero_native_failure=kind=="malformed_native",automatic_retry=False,
            reservations_not_refunded=True,production_algorithm_branch_coverage=False,live=live)
        write(directory/"FAULT_OBSERVED.json",row)
        run=after["view"]["owner"]["run"]
        if caught is None or not session.joint.failed:raise ValueError("actual failed admitted batch")
        if kind=="post_video_stem":
            expected=dict(dense_macs=729088,neural_calls=1,events=256)
            if (run["used_operations"]!=3 or live.get("real_stem_returned") is not True
                    or meter.totals()!=expected or records or len(meter.observations)!=1
                    or caught["message"]!="fixed post-video-stem qualification failure"
                    or any(run["remaining"][a]!=run["initial"][a]-expected.get(a,0) for a in run["initial"])):
                raise ValueError("completed stem was charged before model transition failed")
            row["declared_failed_setup_fee_ticks"]=1100000
        else:
            if (run["used_operations"]!=1 or run["remaining"]!=run["initial"]
                    or any(meter.totals().values()) or not planner.poisoned
                    or last.get("flat_setup_fee_incurred_ticks")!=1100000):
                raise ValueError("failed computation retains actual one-ticket setup admission")
            if kind=="bank_identity":
                if records or last["bank_read_attempts"]!=1 or last["bank_read_returns"]!=0:
                    raise ValueError("bound bank refused after paid admission without native")
            elif kind=="malformed_native":
                if (len(records)!=1 or records[0].get("started") is not True
                        or type(records[0].get("returncode")) is not int or records[0]["returncode"]<=0
                        or caught["message"]!="qualified native returned nonzero"
                        or row["native_completed_work"] is not None or row["declared_failed_setup_fee_ticks"] is not None):
                    raise ValueError("actual malformed native failure leaves unknown W unknown")
            else:
                if (len(records)!=1 or records[0]["returncode"]!=0 or runner.completed!=1
                        or type(row["native_completed_work"]) is not int or row["native_completed_work"]<=0
                        or row["declared_failed_setup_fee_ticks"]!=1100000+row["native_completed_work"]
                        or last.get("native_validation_persisted") is not True
                        or caught["type"]!="OSError" or caught["message"]!="injected post-W pre-controller-persistence failure"):
                    raise ValueError("observed W and declared fee survive an explicit post-validation injection")
        row["no_retry"]=no_retry(session,meter,access,directory,kind)
        session.check_model_unchanged()
        if not torch.equal(rng,torch.get_rng_state()):raise ValueError("failure changed inference RNG")
        row.update(passed=True,rng_unchanged=True,parameters_and_flags_unchanged=True)
        write(directory/"FAULT_GATE.json",row);return row
    except BaseException as error:
        primary=error;preserve_failure(directory/"FAILED.json",error,{
            "session":lambda:None if session is None else session.view(),
            "native":lambda:[] if session is None else session.native_history(),
            "physical":lambda:None if meter is None else dict(totals=meter.totals(),observations=meter.observations),
            "raw":lambda:[] if access is None else access.rows,"fault":lambda:live});raise
    finally:
        secondary=None
        for fn in (() if hook is None else (hook.remove,))+tuple(x.close for x in (meter,access) if x is not None):
            try:fn()
            except BaseException as error:secondary=secondary or error
        if primary is None and secondary is not None:raise secondary
