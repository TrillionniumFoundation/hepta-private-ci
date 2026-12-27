"""Callable finite experiment core, NOT a normal-process launch/admission.

An outer source/owner/cohort/fee/environment admission and durable typed store
must be supplied by a separately frozen profile. This file has no filesystem,
network, model loading, encoder, optimizer, target path or automatic retry.
"""
import modal_actuators as actuator
import visible_modal_critic as critic
import modal_finite_table as table
import modal_finite_objective as objective
from modal_recording import cost

PROFILE='ndu.modal4.finite-actual-generation-core.source.v1'


def expected_work(text_slot_counts):
    """Source-level successful-path matrix; not an executed result.

    Counters exclude new-target decoder work performed inside the separately
    admitted target reader and native worker primitives tracked by its ledger.
    scalar_* counts ONLY the explicit new residual/drive/critic arithmetic.
    """
    if (type(text_slot_counts) is not tuple or len(text_slot_counts)!=2
            or any(type(k) is not int or not 0<=k<=4 for k in text_slot_counts)):
        raise ValueError('Two input-derived text slot counts')
    k=sum(text_slot_counts)
    return cost(input=2,initial=2,readout=18,head4=18,actor=16,kernel=16,
        q_step=256,actuator=24,scalar_multiply=1700278+4794*k,
        scalar_add=1789830+4794*k,tanh=89552,sigmoid=10,critic=2,
        routing_policy=2,serialize=192,decode=384,visible_check=384,compose=48)


def run(base,owner,control,public,kernel,adapter,fees,binding,target_reader,*,recorder):
    """One fixed owner: all192 hard payloads -> seal -> targets -> objective.

    Two N1 rows,16 root subsets plus8 actual signed paid endpoints each;
    eight fresh C0 linearisations, zero reverse/FD/compile or old-tree replay.
    This endpoint alone is neither a training loop nor a deployment adoption.
    """
    status={'profile':PROFILE,'generation_returned':False,'targets_returned':False,
        'scores_returned':False,'objectives_returned':False,'passed':False}
    try:
        base.validate();owner.validate();control.validate();kernel.check()
        if (type(public) is not dict or set(public)!={'packets','embeddings','cohort_identity'}
                or type(public['packets']) is not tuple or len(public['packets'])!=2
                or type(public['embeddings']) is not tuple or len(public['embeddings'])!=2
                or type(fees) is not tuple or len(fees)!=2
                or binding['cohort_identity']!=public['cohort_identity']):
            raise ValueError('Already-admitted exact public N2 cohort and per-row fees')
        if control.actuator_identity!=owner.identity or control.base_identity!=base.identity:
            raise ValueError('One shared generator/controller')
        if any(recorder.reserved.values()) or recorder.rows:
            raise ValueError('This endpoint owns a fresh bounded computation ledger')
        counts=tuple(len(actuator.selected_positions(p,0,0)) for p in public['packets'])
        if any(tuple(len(actuator.selected_positions(p,m,0)) for m in (1,2,3))!=(768,8000,6144)
               for p in public['packets']):
            raise ValueError('Original complete numeric missing regions required')
        budget=expected_work(counts)
        if any(recorder.limits[k]<budget[k] for k in budget):
            raise ValueError('Reserve the full offline table, not one ideal path')
        for f in fees:objective.fee_identity(f)
        recorder.snapshot('modal.endpoint_predeclared_inputs',{'base_identity':base.identity,
            'actuator_identity':owner.identity,'critic_identity':control.identity,
            'kernel_identity':kernel.source_id,'cohort_identity':public['cohort_identity'],
            'fee_identities':tuple(objective.fee_identity(f) for f in fees),
            'expected_work':budget,'text_slot_counts':counts,
            'allowed_actions':(True,)*5,'inverse_temperature':4.0,
            'native_LINEARIZE_expected':8,'VJP_FD_compile_encoder_expected':0})
        rows=tuple(table.generate_row(base,owner,control,e,p,kernel,
            inverse_temperature=4.0,recorder=recorder)
            for e,p in zip(public['embeddings'],public['packets']))
        closed=table.close_cohort(rows,cohort_identity=public['cohort_identity'],recorder=recorder)
        status['generation_returned']=True
        released=table.TargetRelease(binding,target_reader).release(rows,closed,recorder=recorder)
        status['targets_returned']=True
        scores=table.score_released(rows,closed,released,recorder=recorder)
        status['scores_returned']=True
        local=tuple(objective.evaluate_row(r,s,adapter,fees=f,recorder=recorder)
                    for r,s,f in zip(rows,scores,fees))
        global_return=objective.aggregate(local,recorder=recorder)
        status['objectives_returned']=True
        returned={'profile':PROFILE,'rows':rows,'generation_close':closed,'release':released,
            'scores':scores,'objectives':local,'global':global_return,
            'new_native_LINEARIZE':8,'new_native_VJP':0,'FD':0,'compile':0,'encoder':0,
            'new_hard_bundles':48,'new_hard_payloads':192,'resource_ledger':recorder.record(),
            'hard_generator_gradient_claimed':False,'automatic_adoption':False}
        recorder.snapshot('modal.complete_endpoint_return_before_checks',returned)
        if recorder.failed or recorder.returned_work!=budget or recorder.reserved!=budget:
            raise ValueError('Successful mathematical work must match the fixed matrix exactly')
        # This count covers this module's Recorder.call path. The target reader
        # must use its own retained IO ledger, not inject hidden model calls.
        if len(recorder.rows)!=1491 or not all(r['return_retained'] for r in recorder.rows):
            raise ValueError('Complete1491 named returns required')
        status['passed']=True
        recorder.snapshot('modal.endpoint_semantic_success',status)
        return returned
    except BaseException as error:
        status['error']={'type':type(error).__name__,'message':str(error)}
        try:recorder.snapshot('modal.endpoint_failed_prefix',{'status':status,'ledger':recorder.record()})
        except BaseException as retention_error:
            status['retention_error']={'type':type(retention_error).__name__,'message':str(retention_error)}
        raise
