"""Stage A: actual192 hard outputs and typed close, no targets or native."""
import modal_actuators as actuator
import visible_modal_critic as critic
import modal_study as full
import modal_finite_table as table
import modal_finite_objective as objective
import mm4_inputs as inputs
import mm4_restore as restore
import mm4_fees as fees_module
from mm4_phase_control import Coordinator,endpoint_ids
from modal_recording import cost
from mm4_contract import PROFILE


def target_binding(admitted,public,source_sha,reader_sha):
    return {'schema':'ndu.modal4.target-reader-binding.v1','source_manifest_sha256':source_sha,
        'cohort_identity':public['cohort_identity'],
        'observation_identities':tuple(p.identity for p in public['packets']),
        'target_manifest_sha256':table._digest(tuple(x['target_metadata'] for x in admitted['selected'])),
        'reader_source_sha256':reader_sha,'stage':'training'}


def generation_work(full_work):
    result=dict(full_work);result['decode']-=192;result['visible_check']-=192
    return result


def run(source,output,source_sha,source_files,public_binding,public_binding_sha,publication,work_seconds):
    coord=Coordinator(output,source_sha,publication,work_seconds);failure=None;stage='inputs'
    try:
        item,_=coord.make('inputs','training',cost(decode=8));rec=item['recorder']
        admitted=rec.call('mm4.input.binding_admission',cost(),inputs.admit_public_binding,public_binding,source)
        public=inputs.load_public(admitted,rec)
        base,kernel=restore.load(admitted,recorder=rec)
        original={'base_identity':base.identity,'kernel_identity':kernel.source_id,
            'parameter_bytes':{k:a.tobytes() for k,a in restore.arrays(base).items()},
            'kernel_weight_bytes':kernel.weight.tobytes(),'kernel_bias_bytes':kernel.bias.tobytes()}
        rec.snapshot('mm4.original23_and_kernel_actual_word_binding',original)
        owner=rec.call('mm4.new.zero_actuator_owner',cost(),actuator.zero_owner,base,
                       source_manifest_sha256=source_sha,beta=1.0)
        control=rec.call('mm4.new.zero_critic_owner',cost(),critic.zero_owner,base,owner)
        policy=rec.call('mm4.fee.frozen_policy',cost(),fees_module.policy,
                       source_files['bindings/ORIGINAL_T_FEE_CONTRACT.txt']['sha256'])
        fees=tuple(rec.call('mm4.fee.per_row',cost(),fees_module.per_row,p,policy) for p in public['packets'])
        fee_records=tuple(rec.call('mm4.fee.mapping_check',cost(),fees_module.record,p,f,policy)
                          for p,f in zip(public['packets'],fees))
        binding=rec.call('mm4.target.binding',cost(),target_binding,admitted,public,
                        source_sha,source_files['research/mm4_targets.py']['sha256'])
        coord.close(item)
        counts=tuple(len(actuator.selected_positions(p,0,0)) for p in public['packets'])
        if any(tuple(len(actuator.selected_positions(p,m,0)) for m in (1,2,3))!=(768,8000,6144)
               for p in public['packets']):
            raise ValueError('Original complete numeric missing regions')
        complete_work=full.expected_work(counts);work=generation_work(complete_work)
        stage='baseline_generation'
        item,_=coord.make(stage,'full',work,identities=endpoint_ids(base,owner,control,public,kernel),
                          split_role='generation_only');rec=item['recorder']
        rec.snapshot('modal.endpoint_predeclared_inputs',{'base_identity':base.identity,
            'actuator_identity':owner.identity,'critic_identity':control.identity,'kernel_identity':kernel.source_id,
            'cohort_identity':public['cohort_identity'],'fee_identities':tuple(objective.fee_identity(f) for f in fees),
            'expected_work':work,'future_full_expected_work':complete_work,'text_slot_counts':counts,
            'allowed_actions':(True,)*5,'inverse_temperature':4.0,
            'native_LINEARIZE_expected_in_this_stage':0,'native_LINEARIZE_later_score':8,'target_file_reads_in_this_stage':0})
        rows=tuple(table.generate_row(base,owner,control,e,p,kernel,inverse_temperature=4.0,recorder=rec)
                   for e,p in zip(public['embeddings'],public['packets']))
        closed=table.close_cohort(rows,cohort_identity=public['cohort_identity'],recorder=rec)
        handoff={'schema':'ndu.modal4.stage-a.live-handoff.v2','profile':PROFILE,
            'source_manifest_sha256':source_sha,'public_binding_sha256':public_binding_sha,
            'base':base,'initial_actuator':owner,'initial_critic':control,'kernel':kernel,
            'public':public,'admitted_public':admitted,'initial_owner_word_binding':original,
            'fees':fees,'fee_policy':policy,'fee_records':fee_records,'target_binding':binding,
            'rows':rows,'generation_close':closed,'generation_expected_work':work,'full_expected_work':complete_work,
            'new_target_descriptor_payload_reads':0,'new_native_calls':0,
            'scientific_stage':'initial_generation_before_operator_release'}
        receipt=rec.snapshot('mm4.stage_a.complete_generation_return',handoff)
        if (rec.returned_work!=work or rec.reserved!=work or rec.failed or len(rec.rows)!=1028
                or not all(r['return_retained'] for r in rec.rows)):
            raise ValueError('All1028 generation calls and complete outputs before any private file')
        rec.snapshot('mm4.stage_a.generation_semantic_success',{'passed':True,'target_reads':0,'native_calls':0,
            'actual_hard_bundles':48,'actual_hard_payloads':192,'new_encoder':0,'not_a_training_or_adoption_result':True})
        coord.close(item)
        return {'schema':'ndu.modal4.stage-a.result.v2','profile':PROFILE,'phase_references':dict(coord.references),
            'source_manifest_sha256':source_sha,'public_binding_sha256':public_binding_sha,
            'handoff_receipt':receipt,'handoff_label':'mm4.stage_a.complete_generation_return',
            'generation_identity':closed['identity'],'cohort_identity':public['cohort_identity'],
            'observation_identities':tuple(p.identity for p in public['packets']),
            'base_identity':base.identity,'actuator_identity':owner.identity,'critic_identity':control.identity,
            'kernel_identity':kernel.source_id,'actual_named_calls':1102,
            'actual_calls_by_phase':{'inputs':74,'baseline_generation':1028},'hard_bundles':48,'hard_payloads':192,
            'new_target_descriptor_payload_reads':0,'native_calls':0,'encoder_calls':0,'training_updates':0,
            'root_may_authorize_target_transfer_only_after_normal_and_archives_verified':True,
            'automatic_stage_B_launch':False,'automatic_adoption':False}
    except BaseException as error:
        failure=error;raise
    finally:coord.finish(error=failure,stage=stage)
