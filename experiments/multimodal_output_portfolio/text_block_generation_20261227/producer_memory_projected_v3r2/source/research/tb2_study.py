"""One preregistered development execution; no retries, FD or policy search."""
import qvi_batch as q
import ndu_weighted_driver as driver
from native_c0_client import NativeClient
from native_weighted_adapter import NativeWeightedAdapter
from tb2_contract import PROFILE,SEMANTIC_COUNTS,FEE_CONTRACT
from tb2_inputs import admit_binding,load_public
from tb2_owner import load,arrays
from tb2_recording import CodecHooks
from tb2_targets import TargetGate
import tb2_generation as gen
import tb2_training as training
import tb2_objective as objective

def study(source,source_manifest,binding,native_binding,meter):
    # Path/loader/meter/client objects never enter generic argument graphs.
    # Exact public bindings are recorded explicitly before any use.
    admitted=meter.call('cohort_binding_admission',admit_binding,binding,str(source))
    if binding['source_manifest_sha256']!=source_manifest:raise ValueError('Current complete source binding')
    meter.snapshot('actual_experiment_bindings',{'cohort':binding,'native':native_binding,
        'profile':PROFILE,'source_manifest':source_manifest})
    gate=None;client=None;native_rows=[]
    try:
        with CodecHooks(meter):
            public=load_public(admitted,meter)
            owner,kernel,zero=load(admitted,meter,source_manifest)
            original_words={k:v.tobytes() for k,v in arrays(owner).items()}
            baseline=gen.initial(owner,zero,public,kernel,meter,source_manifest)
            gate=TargetGate(admitted,public)
            # A live gate is private. The seal and immutable original bindings
            # are explicit recorded operands; no target is an inference input.
            text_targets=meter.call('training_text_release',lambda cert:gate.training_text(cert,meter),baseline['seal'])
            proposals={kind:training.train(kind,baseline['rows'],public,text_targets,owner,zero,meter,source_manifest)
                       for kind in ('shared_T','strong_direct_T')}
            endpoint=gen.candidates(owner,baseline,public,proposals,meter)
            targets=meter.call('complete_scoring_release',lambda cert:gate.scoring(cert,meter),endpoint['seal'])
            scores=objective.score_all(baseline,endpoint,public,targets,meter)
            def retain_native(row):
                native_rows.append(row)
                meter.snapshot('native_original',row)
            client=NativeClient(native_binding,retain=retain_native,before_compute=meter.store.gate)
            adapter=NativeWeightedAdapter(q,driver,client)
            objectives={mode:objective.evaluate(mode,baseline,endpoint,public,scores,owner,adapter,meter)
                        for mode in objective.MODES}
            client.close()
            menu=meter.call('finite_full_objective_menu',objective.select,objectives,endpoint['realization'])
            for k,a in arrays(owner).items():
                if a.tobytes()!=original_words[k]:raise ValueError('Frozen original parameter block changed')
            kernel.check();zero.validate()
            for p in proposals.values():p['owner'].validate()
            result={'schema':'ndu.text-block.actual-study.v2','profile':PROFILE,
                'source_manifest_sha256':source_manifest,'base_owner_identity':owner.identity,
                'base_original_words_unchanged':True,'original_parameter_words':829287,
                'new_parameter_words_per_T':6392,'zero_T_owner':zero,
                'input_provenance':public['rows'],'development_exposure':binding['development_exposure'],
                'initial_generation':baseline,'new_T_proposals':proposals,'candidate_generation':endpoint,
                'hard_scores':scores,'actual_objectives':objectives,'finite_menu':menu,
                'target_gate':gate.record(),'native_originals':tuple(native_rows),
                'planned_semantic_counts':dict(SEMANTIC_COUNTS),'fee_contract':dict(FEE_CONTRACT),
                'native_scalar_forward_count':sum(v['new_native_scalar_forwards'] for v in objectives.values()),
                'new_target_body_reads':gate.target_payload_reads,
                'same_root_Direct_module_and_parameters':True,'all_actual_reachable_payloads_scored':True,
                'LP_margin_is_not_global_quality_certificate':True,
                'all_path_text_equality_was_not_imposed':True,'NDU_gradient_or_HJB_optimum_claimed':False,
                'new_encoder_VJP_FD_oldtest_compile':0,'automatic_adoption':False,
                'candidate_generation_reuses_this_run_actual_fixed_physics_and_head':True,
                'enumeration_actual_work_is_not_single_path_deployment_work':True}
            name=meter.snapshot('complete_T_study_return',result)
            return result,name
    except BaseException as e:
        if client is not None and not client.closed:
            try:client.abort()
            except BaseException as secondary:
                meter.snapshot('native_abort_failure',{'type':type(secondary).__name__,'message':str(secondary)})
        meter.snapshot('T_study_failed_prefix',{'error':(type(e).__name__,str(e)),
            'target_gate':None if gate is None else gate.record(),
            'native_originals':tuple(native_rows),'automatic_retry':False})
        raise
