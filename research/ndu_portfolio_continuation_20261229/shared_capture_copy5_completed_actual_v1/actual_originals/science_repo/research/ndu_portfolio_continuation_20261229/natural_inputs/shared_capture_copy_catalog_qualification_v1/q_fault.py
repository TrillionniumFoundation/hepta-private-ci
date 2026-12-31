"""One actual failed native and one real post-stem failure; no free retry or refund."""
from pathlib import Path
import torch
from .q_session import Session,model_flags
from .q_fixed_session import FixedSession
from .q_meter import Meter
from .q_raw_guard import RawGuard
from .q_io import canonical,write,preserve_failure,identity

class FaultFactory:
    def __init__(self,wrapped):
        self.wrapped=wrapped;self.history=[];self.attempted=False
    def __call__(self):
        if self.attempted:raise ValueError("injected factory is single-use")
        self.attempted=True;selector=self.wrapped()
        self.history.append(dict(injection="one real malformed stdin after admission",
            factory_history=self.wrapped.history,native_records=selector.runner.records))
        selector.runner.run(b"HEPTA_COPY_CATALOG_QUALIFICATION_INVALID\n")
        raise AssertionError("malformed native input unexpectedly succeeded")

def snapshot(session,meter,guard):
    return canonical(dict(view=session.view(),native=session.native_history(),meter=meter.totals(),
        raw=guard.rows,parameters=session.registry.parameter_digests(),
        flags=model_flags(session.registry.pool),rng=identity(bytes(torch.get_rng_state().tolist()))))

def refusal_after_failure(session,meter,guard,directory):
    before=snapshot(session,meter,guard);rows=[]
    requested=[("controller",session.joint.binding)]+[(k,m.binding) for k,m in session.joint.members.items()]
    for label,fn in (("retry",lambda:session.plan() if session.key=="ndu" else session.step()),
                     ("restore",lambda:session.owner.restore_portfolio(session.run_id,requested))):
        error=None
        try:fn()
        except (ValueError,RuntimeError) as caught:
            error=dict(type=type(caught).__name__,message=str(caught)[:1024])
        row=dict(label=label,error=error,actual_before_sha256=identity(before)["sha256"],
            actual_after_sha256=identity(snapshot(session,meter,guard))["sha256"])
        row["passed"]=error is not None and row["actual_before_sha256"]==row["actual_after_sha256"]
        rows.append(row);write(Path(directory)/("NO_RETRY_"+label+".json"),row)
        if not row["passed"]:raise ValueError("failed path changed on retry/restore")
    return rows

def run_fault(pool,bank,request_id,directory,inputs,deadline,kind):
    if kind not in ("native","post_video_stem"):raise ValueError("two fixed paid failures")
    directory=Path(directory);directory.mkdir(mode=0o700);session=meter=guard=hook=None;primary=None
    rng=torch.get_rng_state().clone();live={}
    try:
        guard=RawGuard(bank,directory/"raw_admission")
        session=(Session(pool,bank,request_id,directory,inputs.session_arguments()) if kind=="native" else
                 FixedSession(pool,bank,request_id,directory,"functional_absent_and_video"))
        guard.attach(session);meter=Meter(session,deadline,directory/"admission_observations")
        session.setup();before=session.view();caught=None
        if kind=="native":
            wrapped=FaultFactory(session.factory);session.factory=wrapped
            session.joint.members["decision"].adapter.selector_factory=wrapped
            call=session.plan
        else:
            def fail_after_real_stem(module,args,output):
                live["post_stem_entered"]=True
                live["meter_at_fault"]=meter.totals()
                raise RuntimeError("fixed post-video-stem qualification failure")
            hook=session.registry.models["video"].stem.register_forward_hook(fail_after_real_stem)
            call=session.step
        try:call()
        except (ValueError,RuntimeError) as error:
            caught=dict(type=type(error).__name__,message=str(error)[:1024])
        after=session.view()
        records=(session.factory.history[0]["native_records"] if kind=="native" and session.factory.history else [])
        row=dict(schema="hepta.copy-catalog-paid-fault.v1",kind=kind,passed=False,before=before,
            after=after,caught=caught,actual_physical=meter.totals(),observations=meter.observations,
            raw_admission=guard.rows,native_records=records,actual_native_attempts=len(records),
            failed_total_native_work=None,full_setup_ndu_value=None,automatic_retry=False,
            reservations_not_refunded=True,live=live)
        write(directory/"FAULT_OBSERVED.json",row)
        run=after["owner"]["run"]
        if caught is None or not session.joint.failed or run["used_operations"]!=3:
            raise ValueError("actual charged failed batch")
        if kind=="native":
            if (not session.joint.members["decision"].adapter.poisoned or len(records)!=1
                    or records[0].get("started") is not True
                    or type(records[0].get("returncode")) is not int or records[0]["returncode"]<=0
                    or caught["message"]!="qualified native returned nonzero"
                    or run["remaining"]!=before["owner"]["run"]["remaining"] or any(meter.totals().values())):
                raise ValueError("one malformed native process, unknown work/value, no model")
        else:
            expected=dict(dense_macs=729088,neural_calls=1,events=256)
            if (live.get("post_stem_entered") is not True or meter.totals()!=expected
                    or caught["message"]!="fixed post-video-stem qualification failure"
                    or records or len(meter.observations)!=1
                    or any(run["remaining"][a]!=run["initial"][a]-expected.get(a,0) for a in run["initial"])):
                raise ValueError("one completed stem charged despite failed model transition")
        row["no_retry"]=refusal_after_failure(session,meter,guard,directory)
        session.check_model_unchanged()
        if not torch.equal(rng,torch.get_rng_state()):raise ValueError("fault RNG")
        row.update(passed=True,rng_unchanged=True,parameters_and_flags_unchanged=True)
        write(directory/"FAULT_GATE.json",row);return row
    except BaseException as error:
        primary=error;preserve_failure(directory/"FAILED.json",error,{
            "session":lambda:None if session is None else session.view(),
            "native":lambda:[] if session is None else session.native_history(),
            "physical":lambda:None if meter is None else dict(totals=meter.totals(),observations=meter.observations),
            "raw":lambda:[] if guard is None else guard.rows,"fault":lambda:live});raise
    finally:
        secondary=None
        for fn in (() if hook is None else (hook.remove,))+tuple(x.close for x in (meter,guard) if x is not None):
            try:fn()
            except BaseException as error:secondary=secondary or error
        if primary is None and secondary is not None:raise secondary
