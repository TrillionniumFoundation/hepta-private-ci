"""Real owner rejection fixtures, with charged pending failures kept separate."""
from dataclasses import asdict, replace
from pathlib import Path

import torch
from durable_state_v1.budget_types import Binding, Cost, action_set_digest
from shared_capture_conditional_selector_v1.known_image_copy import KnownImageCopyAdapter
from shared_capture_conditional_selector_v1.joint_dispatch import plan_once
from .qualification_owner import Session, model_flags
from .qualification_meter import Meter
from .qualification_io import canonical, decoded, write, preserve_failure, identity

def observe(session, meter):
    return decoded(canonical(dict(view=session.view(), meter=meter.totals(), native=session.native_history(),
                past_read_log=list(session.registry.bank.read_log),
                model_parameters=session.registry.parameter_digests(),
                model_flags=model_flags(session.registry.pool),
                rng_sha256=identity(bytes(torch.get_rng_state().tolist()))["sha256"])))

def reject(label, call, session, meter, directory, records):
    before=observe(session,meter);error=None
    try:call()
    except (ValueError,TypeError,RuntimeError) as caught:
        error=dict(type=type(caught).__name__,message=str(caught)[:1024])
    after=observe(session,meter)
    row=dict(label=label,error=error,before=before,after=after,
        passed=error is not None and canonical(before)==canonical(after))
    records.append(row);write(Path(directory)/(label+".json"),row)
    if not row["passed"]:raise ValueError("actual owner refusal mismatch: "+label)

def repeat_plan_check(session,meter,directory):
    rows=[]
    reject("repeat_paid_plan",lambda:plan_once(session.joint,"rejected.repeat"),
           session,meter,directory,rows)
    return rows[0]

def run_owner_checks(pool,bank,request_id,directory,inputs,deadline):
    directory=Path(directory);directory.mkdir(mode=0o700)
    records=[];session=meter=raw_session=raw_meter=None;primary=None
    try:
        where=directory/"quote";where.mkdir(mode=0o700)
        session=Session(pool,bank,request_id,where,inputs)
        meter=Meter(session,deadline,where/"admission_observations");session.setup()
        j=session.joint;owner=session.owner
        f=j.frontier
        def admit(frontier, action="wait", cost=Cost()):
            return owner.admit_batch("rejected.guard",[(frontier,"rejected.guard:controller",action,cost)])
        for label,bad in (
            ("stale_epoch",replace(f,epoch=f.epoch+1)),
            ("stale_revision",replace(f,revision=f.revision+1)),
            ("stale_state",replace(f,state_digest="0"*64))):
            reject(label,lambda bad=bad:admit(bad),session,meter,directory,records)
        reject("illegal_control_action",lambda:admit(f,"invented"),session,meter,directory,records)
        reject("nonzero_coordinator_quote",lambda:admit(f,"wait",Cost(dense_macs=1)),
               session,meter,directory,records)
        requested=[("controller",j.binding)]+[(k,m.binding) for k,m in j.members.items()]
        for field in ("model_generation","objective_digest","support_digest","resource_profile_digest","legal_actions_digest"):
            altered=list(requested);altered[0]=("controller",replace(j.binding,**{field:"0"*64}))
            reject("restore_"+field,lambda altered=altered:owner.restore_portfolio("conditional",altered),
                   session,meter,directory,records)
        reject("restore_missing_member",lambda:owner.restore_portfolio("conditional",requested[:-1]),
               session,meter,directory,records)
        reject("planner_before_admission",j.members["decision"].adapter._paid_query,
               session,meter,directory,records)
        left=owner.inspect("conditional")["run"]["remaining"]["dense_macs"]
        reject("insufficient_resource",lambda:owner.admit_batch("rejected.budget",[
            (f,"rejected.budget:controller","dispatch",Cost()),
            (j.members["decision"].frontier,"rejected.budget:decision","plan",Cost(dense_macs=left+1))]),
            session,meter,directory,records)
        b=replace(j.members["image"].binding,legal_actions_digest=action_set_digest(KnownImageCopyAdapter.allowed_actions))
        adapter=KnownImageCopyAdapter(b,session.registry.request["input_tensor_digests"]["image"])
        for label,value in (
            ("copy_dtype",torch.zeros((1,28,28),dtype=torch.float64)),
            ("copy_shape",torch.zeros((1,28,27),dtype=torch.float32)),
            ("copy_range",torch.full((1,28,28),2.0,dtype=torch.float32)),
            ("copy_digest",torch.zeros((1,28,28),dtype=torch.float32))):
            if label=="copy_digest":
                # Deliberately wrong expected digest, independent of whether the actual image is all zero.
                adapter.raw_input_digest="0"*64
            reject(label,lambda value=value:adapter.validate_raw_input(value),
                   session,meter,directory,records)
        tickets=owner.admit_batch("charged.quote",[
            (f,"charged.quote:controller","dispatch",Cost()),
            (j.members["decision"].frontier,"charged.quote:decision","plan",Cost(dense_macs=1))])
        j.pending=("charged.quote",tickets)
        reject("nonzero_decision_ticket",j.members["decision"].adapter._paid_query,
               session,meter,directory,records)
        reject("restore_pending_quote",lambda:owner.restore_portfolio("conditional",requested),
               session,meter,directory,records)
        owner.fail_batch("charged.quote",tickets);j.failed=True
        write(where/"CHARGED_FINAL.json",session.view())
        where=directory/"wrong_past";where.mkdir(mode=0o700)
        raw_session=Session(pool,bank,request_id,where,inputs)
        raw_meter=Meter(raw_session,deadline,where/"admission_observations");raw_session.setup()
        j2=raw_session.joint;adapter2=j2.members["decision"].adapter
        tickets=raw_session.owner.admit_batch("charged.past",[
            (j2.frontier,"charged.past:controller","dispatch",Cost()),
            (j2.members["decision"].frontier,"charged.past:decision","plan",Cost())])
        j2.pending=("charged.past",tickets);adapter2.past_provider=lambda:b""
        reject("wrong_bound_past",adapter2._paid_query,raw_session,raw_meter,directory,records)
        raw_session.owner.fail_batch("charged.past",tickets);j2.failed=True
        write(where/"CHARGED_FINAL.json",raw_session.view())
        session.check_model_unchanged();raw_session.check_model_unchanged()
        report=dict(schema="hepta.conditional-selector-owner-guards.v1",passed=len(records)==20,
            expected_count=20,records=records,actual_model_calls=0,actual_native_calls=0,
            separate_failed_fixture_owner_operations=6,separate_reserved_dense_macs=1,
            reservation_is_not_actual_neural_work=True)
        write(directory/"OWNER_GUARDS.json",report)
        if not report["passed"] or any(meter.totals().values()) or any(raw_meter.totals().values()):
            raise ValueError("fixed actual owner guard count")
        return report
    except BaseException as error:
        primary=error
        preserve_failure(directory/"FAILED.json",error,{"records":lambda:records,
            "session":lambda:None if session is None else session.view(),
            "raw_session":lambda:None if raw_session is None else raw_session.view()})
        raise
    finally:
        for item in (meter,raw_meter):
            if item is not None:
                try:item.close()
                except BaseException:
                    if primary is None:raise
