"""Admission, terminal, identity, input-injection and charged-failure probes."""
from dataclasses import asdict, replace

from experiments.multimodal_output_portfolio.forward_process_interface_20261229.budget_types import Cost
from owner_bridge import OwnerProcess
from qualification_helpers import MAIN_LIMITS, OBJECTIVE_DIGEST
from state_codec import clone_tree, tree_digest


def rejected(owner,run_id,adapter,payload,call):
    before=owner.inspect(run_id)
    digest=tree_digest(payload)
    calls=adapter.physical_calls
    message=None
    try:
        call()
    except ValueError as error:
        message=str(error)
    after=owner.inspect(run_id)
    facts=dict(rejected=message is not None,owner_unchanged=before==after,
               no_neural_call=adapter.physical_calls==calls,state_and_rng_unchanged=tree_digest(payload)==digest)
    return dict(passed=all(facts.values()),facts=facts,error=message)


def before_resume(owner,store,inputs,input_digests,interrupted,snapshots):
    result={}
    for kind in ("image","speech"):
        p=interrupted[kind]
        result[kind+"_cannot_advance"]=rejected(owner,"resumed",p.adapter,p.payload,lambda p=p:p.step("advance"))
        result[kind+"_cannot_reinitialize"]=rejected(owner,"resumed",p.adapter,p.payload,lambda p=p,kind=kind:p.step("initialize",inputs[kind]))
        result[kind+"_no_extra_readout_context"]=rejected(owner,"resumed",p.adapter,p.payload,
            lambda p=p,kind=kind:p.step("readout",inputs[kind]))
    p=interrupted["text"]
    result["external_feedback_rejected"]=rejected(owner,"resumed",p.adapter,p.payload,lambda:p.step("advance",inputs["text"]))
    wrong=replace(p.binding,model_generation="0"*64 if p.binding.model_generation!="0"*64 else "1"*64)
    result["restore_wrong_binding"]=rejected(owner,"resumed",p.adapter,p.payload,
        lambda:OwnerProcess.restore(owner,p.adapter,wrong,snapshots["text"]["path"],snapshots["text"]["sha256"]))
    result["constructor_wrong_binding"]=rejected(owner,"resumed",p.adapter,p.payload,
        lambda:OwnerProcess(owner,p.adapter,wrong,p.payload,p.frontier))
    result["duplicate_operation_id"]=rejected(owner,"resumed",p.adapter,p.payload,
        lambda:p.step("advance",operation_id="text:000"))
    owner.create_run("wrong_binding",MAIN_LIMITS,OBJECTIVE_DIGEST)
    result["registration_wrong_binding"]=rejected(owner,"wrong_binding",p.adapter,p.payload,
        lambda:OwnerProcess.register(owner,"wrong_binding","text",p.adapter,wrong))
    result["required_video_unavailable"]=rejected(owner,"wrong_binding",p.adapter,p.payload,
        lambda:store.adapter("video",input_digests["text"],OBJECTIVE_DIGEST))
    owner.create_run("no_budget",Cost(),OBJECTIVE_DIGEST)
    adapter,binding=store.adapter("text",input_digests["text"],OBJECTIVE_DIGEST)
    empty=OwnerProcess.register(owner,"no_budget","text",adapter,binding)
    result["no_budget_before_model"]=rejected(owner,"no_budget",adapter,empty.payload,
        lambda:empty.step("initialize",inputs["text"]))
    result["readout_before_initialize"]=rejected(owner,"no_budget",adapter,empty.payload,
        lambda:empty.step("readout"))
    # Current-frontier payload substitution is rejected before any owner write.
    original=p.payload
    p.payload=clone_tree(original)
    p.payload["states"][0][0][0,0]+=0.125
    result["uncommitted_tensor_substitution"]=rejected(owner,"resumed",p.adapter,p.payload,
        lambda:p.step("advance"))
    p.payload=original
    return result


def after_resume(owner,store,inputs,input_digests,baseline,interrupted,snapshots):
    result={}
    for kind,p in baseline.items():
        result[kind+"_terminal_readout_rejected"]=rejected(owner,"uninterrupted",p.adapter,p.payload,
            lambda p=p:p.step("readout"))
    p=interrupted["text"]
    result["old_epoch_cannot_execute"]=rejected(owner,"resumed",p.adapter,p.payload,lambda:p.step("advance"))
    for kind,p in interrupted.items():
        result[kind+"_stale_snapshot_cannot_restore"]=rejected(owner,"resumed",p.adapter,p.payload,
            lambda p=p,kind=kind:OwnerProcess.restore(owner,p.adapter,p.binding,snapshots[kind]["path"],snapshots[kind]["sha256"]))
    adapter,binding=store.adapter("image",input_digests["image"],OBJECTIVE_DIGEST)
    owner.create_run("intentional_post_forward_failure",Cost(254464,1,28,0),OBJECTIVE_DIGEST)
    failed=OwnerProcess.register(owner,"intentional_post_forward_failure","image",adapter,binding)
    original=adapter.model.stem.forward

    def fail_after_forward(*args,**kwargs):
        original(*args,**kwargs)
        raise RuntimeError("intentional qualification failure after actual stem forward")

    error=None
    adapter.model.stem.forward=fail_after_forward
    try:
        failed.step("initialize",inputs["image"])
    except RuntimeError as exception:
        error=str(exception)
    finally:
        adapter.model.stem.forward=original
    observation=owner.inspect("intentional_post_forward_failure")
    checks=dict(intended_error=error=="intentional qualification failure after actual stem forward",
        actual_root_forward_observed=adapter.physical_calls==1,
        reservation_not_refunded=observation["run"]["remaining"]==asdict(Cost()),
        process_poisoned=observation["processes"][0]["status"]=="failed",
        operation_failed=observation["operations"][0]["outcome"]=="failed")
    result["admitted_failure_is_charged_and_poisoned"]=dict(passed=all(checks.values()),facts=checks,
        induced_failure=True,history=failed.physical_history)
    result["failed_process_cannot_retry"]=rejected(owner,"intentional_post_forward_failure",adapter,failed.payload,
        lambda:failed.step("initialize",inputs["image"]))
    result["failed_process_cannot_restore"]=rejected(owner,"intentional_post_forward_failure",adapter,failed.payload,
        lambda:owner.restore(failed.frontier,binding))
    owner.create_run("explicit_abstention",Cost(),OBJECTIVE_DIGEST)
    adapter,binding=store.adapter("speech",input_digests["speech"],OBJECTIVE_DIGEST)
    stopped=OwnerProcess.register(owner,"explicit_abstention","speech",adapter,binding)
    committed=stopped.step("stop")
    checks=dict(terminal=stopped.payload["phase"]=="TERMINAL",no_output=not stopped.payload["history"],
                no_neural_call=adapter.physical_calls==0,emission_absent=committed.emission is None)
    result["explicit_stop_is_not_a_missing_modality_output"]=dict(passed=all(checks.values()),facts=checks,
        satisfies_required_speech_output=False)
    return result
