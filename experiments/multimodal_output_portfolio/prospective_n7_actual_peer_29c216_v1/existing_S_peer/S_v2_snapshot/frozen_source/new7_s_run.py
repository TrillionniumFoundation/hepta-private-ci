"""One post-release scoring body over restored G returns; never regenerates."""
from pathlib import Path
import gc
from new7_s_common import *
from new7_readback import verify_row
from n7_targets import ReleaseOnce
from n7_native import FreshFour
from n7_saved import auxiliary
import mm4_fees


def public_metrics(study):
    """Small numerical report; private target returns stay in typed ROG phases."""
    rows=[]
    for e in EPISODES:
        item={'episode_id':e,'candidates':{}}
        for name in scoring.CANDIDATES:
            v=study['objectives'][e][name];o=v['objective']
            item['observation_identity']=v['observation_identity']
            item['candidates'][name]={'row_identity':v['row_identity'],
                'actuator_identity':v['actuator_identity'],'score_identity':v['score_identity'],
                'recursive_NDU':o['recursive_ndu'],'external_CE':o['machine_raw_log_external_ce'],
                'static_values':o['static_values'],'hard_score_records':v['hard_score_records'],
                'named_calls':v['named_calls'],'resource_delta':v['resource_delta']}
        rows.append(item)
    return {'schema':'ndu.new7.S.public-metrics.v1','passed':True,
        'source_manifest_sha256':study['source_manifest_sha256'],
        'registration_identity':study['registration_identity'],
        'generation_closure_identity':study['generation_closure_identity'],
        'target_law_identity':study['target_law_identity'],'rows':rows,
        'aggregate':study['aggregate'],'matrix':study['matrix'],
        'private_raw_targets_or_payloads_included':False,'static_selection_performed':False,
        'model_replay_training_or_automatic_adoption':False,
        'two_participant_descriptive_not_population_or_IID_scope':True}


def run(admitted,reg,release_binding,release_admission,*,output,sha,native_binding,guard):
    out=Path(output);out.mkdir(mode=0o700,exist_ok=False)
    phases=out/'phases';phases.mkdir(mode=0o700)
    opened=rec=native=target_io=None
    refs={};completed={};restorations={};native_returns={}
    price=gr.fee_policy(admitted['freeze']);gen=admitted['gen'];c=gen['closure']
    derived=admitted['derived_cohort_binding']
    try:
        guard()
        save(out/'COHORT_DERIVATION.json',admitted['proof']['cohort_conversion'])
        opened,rec=phase(phases,'new7s_targets',cost(decode=28),77,sha)
        rec.snapshot('new7S.complete_pre_target_G_R_T_bindings',{
            'new_G_R':admitted['proof'],'original_T_release_admission':release_admission,
            'original_release_binding_identity':digest(release_binding),
            'new_candidates_also_generated_and_independently_read_back_before_release':True})
        target_io=ReleaseOnce(release_binding,admitted['public'],release_admission,rec)
        targets=target_io()
        if tuple(targets['observation_identities'])!=tuple(x['observation_identity'] for x in derived):
            raise ValueError('One exact released target for every registered observation')
        rec.snapshot('new7S.complete_target_release',targets)
        refs['targets']=opened.close(rec,expected_named=77)
        auxiliary(refs['targets'],source_sha=sha,expected_root=phases/'new7s_targets',
            expected_named=77,expected_work=cost(decode=28))
        opened=rec=None
        for i,e in enumerate(EPISODES):
            completed[e]={};restorations[e]={};native_returns[e]={}
            observation=derived[i]['observation_identity']
            for name in scoring.CANDIDATES:
                guard();item=c['predictions'][e][name]
                generation_phase=Path(admitted['proof']['new_generation']['binding']['root'])/'science/generated/phases'/('new7_%02d_%s'%(i,name))
                row,restored=verify_row(item,name=name,observation=observation,
                    root=generation_phase,sha=GR_SHA,reg=reg)
                restoration_pin=keep_complete_proof(out/('RESTORE_%02d_%s.json'%(i,name)),restored)
                restorations[e][name]={'full_proof':restoration_pin,'row_identity':row['identity'],
                    'phase_id':restored['phase']['phase_id'],'passed':True}
                bundle_count=24 if name=='joint' else 16
                work=cost(decode=4*bundle_count,visible_check=4*bundle_count)
                count=scoring.ROW_CALLS[name];pid='new7s_score_%02d_%s'%(i,name)
                opened,rec=phase(phases,pid,work,count,sha)
                fees=mm4_fees.per_row(row['packet'],price)
                fee_record=project(mm4_fees.record(row['packet'],fees,price))
                if fee_record!=reg['per_row_fees'][i] or fee_record!=item['fees']:
                    raise ValueError('The exact registered and actually generated same-row fees')
                rec.snapshot('new7S.actual_saved_row_admission',{
                    'episode_id':e,'candidate':name,'restoration':restored,
                    'target_law_identity':targets['target_law_identity'],
                    'cohort_binding':derived[i],'generation_replayed':False})
                native=None
                if name=='joint':
                    def before_native():
                        guard();opened.before_compute()
                    native=FreshFour(native_binding,rec,before_native)
                scored=scoring.score_row(name,row,targets['targets'][i],fees,
                    None if native is None else native.adapter,rec)
                native_result=None if native is None else native.close()
                native=None
                returned={'episode_id':e,'candidate':name,'score':scored,
                    'target_law_identity':targets['target_law_identity'],
                    'native':native_result,'generation_row_identity':row['identity'],
                    'generation_replayed':False,'test_updates_or_selection':0}
                rec.snapshot('new7S.complete_row_evaluation',returned)
                ref=opened.close(rec,expected_named=count)
                auxiliary(ref,source_sha=sha,expected_root=phases/pid,
                    expected_named=count,expected_work=work,
                    native_expected=23 if name=='joint' else 0)
                refs[pid]=ref;completed[e][name]=scored;native_returns[e][name]=native_result
                opened=rec=None
                del row,restored,returned;gc.collect()
        guard()
        opened,rec=phase(phases,'new7s_aggregate',cost(),scoring.AGGREGATE_CALLS,sha)
        combined=scoring.aggregate(completed,cohort_binding=derived,recorder=rec)
        rec.snapshot('new7S.complete_fixed_aggregate',{
            'aggregate':combined,'target_law_identity':targets['target_law_identity'],
            'generation_closure_identity':gen['closure_identity']})
        refs['aggregate']=opened.close(rec,expected_named=scoring.AGGREGATE_CALLS)
        auxiliary(refs['aggregate'],source_sha=sha,expected_root=phases/'new7s_aggregate',
            expected_named=scoring.AGGREGATE_CALLS,expected_work=cost())
        opened=rec=None
        actual=sum(x['counts']['named_calls'] for x in refs.values())
        target_record=target_io.record()
        if (len(refs)!=16 or actual!=2673 or target_record['failed']
                or (target_record['descriptor_returns'],target_record['payload_returns'],
                    target_record['decode_returns'])!=(7,28,28)
                or sum(v['new_LINEARIZE'] for pair in native_returns.values()
                       for v in pair.values() if v is not None)!=28
                or sum(v['native_original_callbacks'] for pair in native_returns.values()
                       for v in pair.values() if v is not None)!=161):
            raise ValueError('Exactly16 phases,2673 named returns and28 fresh C0')
        result={'schema':'ndu.new7.S.actual-scoring-return.v1','passed':True,
            'source_manifest_sha256':sha,'generation_source_manifest_sha256':GR_SHA,
            'registration_identity':digest(reg),'generation_closure_identity':gen['closure_identity'],
            'original_model_freeze_identity':admitted['freeze']['identity'],
            'cohort_conversion':admitted['proof']['cohort_conversion'],
            'target_law_identity':targets['target_law_identity'],
            'source_target_record':target_record,'objectives':completed,'aggregate':combined,
            'restore_reports':restorations,'native_returns':native_returns,'phases':refs,
            'matrix':matrix(),'named_calls':actual,'new_native_LINEARIZE':28,
            'new_native_VJP':0,'native_original_callbacks':161,
            'new_generation_encoder_optimizer_DP_FD_calls':0,
            'static_selection_or_automatic_adoption':False,
            'prior_operator_source_and_archive_integrity_IO_not_counted_as_zero':True,
            'full_source_environment_archives_and_normal_success_still_required':True}
        save(out/'SCORING_RETURN.json',result)
        save(out/'PUBLIC_METRICS.json',public_metrics(result))
        return result
    except BaseException as exc:
        if native is not None:
            try:native.abort()
            except BaseException as err:exc.add_note('Native abort failed: '+repr(err))
        if opened is not None:
            opened.note_failure(exc)
            try:opened.close(rec,expected_named=rec.max_calls)
            except BaseException as err:exc.add_note('Failed phase close: '+repr(err))
        save(out/'FAILED_PREFIX.json',{'error':(type(exc).__name__,str(exc)),
            'completed_objectives':completed,'closed_phases':refs,
            'target_prefix':None if target_io is None else target_io.record(),
            'automatic_retry_or_model_replay':False})
        raise
