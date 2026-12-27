"""Read every closed S phase and bind public scalars to actual typed returns."""
from pathlib import Path
from new7_s_common import *
from n7_saved import auxiliary
from mm4_readback import Session,receipt_matches


def one(root,entries,label):
    hits=[e for e in entries if e['label']==label]
    if len(hits)!=1:
        raise ValueError('One complete saved return: '+label)
    session=Session(Path(root)/'records');view=None
    try:
        view=session.view(hits[0]);view.validate()
        return view.materialize()
    finally:
        if view is not None:view.close()
        session.close()


def verify(study,*,root,sha,reg,guard):
    root=Path(root);phases=root/'phases'
    if (study['schema']!='ndu.new7.S.actual-scoring-return.v1'
            or study['passed'] is not True or study['source_manifest_sha256']!=sha
            or study['generation_source_manifest_sha256']!=GR_SHA
            or study['registration_identity']!=digest(reg)
            or study['named_calls']!=2673 or len(study['phases'])!=16):
        raise ValueError('Complete saved sixteen-phase scoring return')
    if digest(project(study))!=digest(parse(read(root/'SCORING_RETURN.json',16<<20))):
        raise ValueError('Every public-projected original scoring result field')
    refs=study['phases'];guard()
    target=auxiliary(refs['targets'],source_sha=sha,expected_root=phases/'new7s_targets',
        expected_named=77,expected_work=cost(decode=28))
    targets=one(phases/'new7s_targets',target['entries'],'new7S.complete_target_release')
    if (targets['target_law_identity']!=study['target_law_identity']
            or tuple(targets['observation_identities'])!=tuple(
                b['observation_identity'] for b in study['cohort_conversion']['derived_cohort_binding'])
            or targets['source_reads']!={'descriptors':7,'payloads':28,'decodes':28}):
        raise ValueError('Actual full retained target return and its observation law')
    proofs={'targets':keep_complete_proof(root/'READBACK_PROOF_targets.json',target['typed'])}
    score_count=0;callbacks=0
    for i,e in enumerate(EPISODES):
        for name in scoring.CANDIDATES:
            guard();pid='new7s_score_%02d_%s'%(i,name);count=scoring.ROW_CALLS[name]
            bundle_count=24 if name=='joint' else 16
            expected=cost(decode=4*bundle_count,visible_check=4*bundle_count)
            checked=auxiliary(refs[pid],source_sha=sha,expected_root=phases/pid,
                expected_named=count,expected_work=expected,native_expected=23 if name=='joint' else 0)
            admission=one(phases/pid,checked['entries'],'new7S.actual_saved_row_admission')
            restoration_ref=study['restore_reports'][e][name]
            restored_saved=parse(external(restoration_ref['full_proof'],16<<20))
            if (restoration_ref['passed'] is not True or admission['episode_id']!=e
                    or admission['candidate']!=name or admission['generation_replayed'] is not False
                    or admission['target_law_identity']!=study['target_law_identity']
                    or project(admission['cohort_binding'])!=project(study['cohort_conversion']['derived_cohort_binding'][i])
                    or restoration_ref['phase_id']!=restored_saved['phase']['phase_id']
                    or restoration_ref['row_identity']!=restored_saved['row_identity']
                    or digest(project(admission['restoration']))!=digest(restored_saved)):
                raise ValueError('Every separately saved full restore proof equals its typed admission')
            returned=one(phases/pid,checked['entries'],'new7S.complete_row_evaluation')
            score=returned['score']
            qualified_label='new7.'+name+'.score.qualified_complete_return'
            qualified_entries=[e for e in checked['entries'] if e['label']==qualified_label]
            if (len(qualified_entries)!=1 or not receipt_matches(score['score_receipt'],
                    qualified_entries[0],refs[pid]['phase_id'])):
                raise ValueError('Score receipt identifies the exact qualified original return')
            qualified=one(phases/pid,checked['entries'],qualified_label)
            without_receipt={k:v for k,v in score.items() if k!='score_receipt'}
            if digest(project(qualified))!=digest(project(without_receipt)):
                raise ValueError('Every qualified score word including its original identity')
            scoring._validate_score(score,name,targets['observation_identities'][i])
            if (returned['episode_id']!=e or returned['candidate']!=name
                    or returned['generation_row_identity']!=score['row_identity']
                    or restoration_ref['row_identity']!=score['row_identity']
                    or returned['target_law_identity']!=targets['target_law_identity']
                    or score['target_values_identity']!=digest(targets['targets'][i])
                    or digest(project(score))!=digest(project(study['objectives'][e][name]))
                    or digest(project(returned['native']))!=digest(project(study['native_returns'][e][name]))):
                raise ValueError('Typed target, score, native and public-return identities')
            proofs[pid]=keep_complete_proof(root/('READBACK_PROOF_'+pid+'.json'),
                {'typed':checked['typed'],'native':checked['native'],
                 'score_identity':score['score_identity'],'full_scalar_return_equal':True,
                 'full_restoration_proof_equal_to_typed_admission':True})
            callbacks+=checked['native']['saved_callbacks'];score_count+=1
    guard()
    agroot=phases/'new7s_aggregate'
    evidence=auxiliary(refs['aggregate'],source_sha=sha,expected_root=agroot,
        expected_named=34,expected_work=cost())
    saved=one(agroot,evidence['entries'],'new7S.complete_fixed_aggregate')
    if (saved['target_law_identity']!=study['target_law_identity']
            or saved['generation_closure_identity']!=study['generation_closure_identity']
            or digest(project(saved['aggregate']))!=digest(project(study['aggregate']))):
        raise ValueError('All actual weighted aggregate scalar and posterior words')
    for name in scoring.CANDIDATES:
        actual=tuple(study['objectives'][e][name]['score_identity'] for e in EPISODES)
        if tuple(saved['aggregate']['candidates'][name]['row_score_identities'])!=actual:
            raise ValueError('Aggregate is bound to every actual restored row score')
    proofs['aggregate']=keep_complete_proof(root/'READBACK_PROOF_aggregate.json',evidence['typed'])
    from new7_s_run import public_metrics
    if digest(project(public_metrics(study)))!=digest(parse(read(root/'PUBLIC_METRICS.json',16<<20))):
        raise ValueError('The separate small public metrics are an exact projection')
    if score_count!=14 or callbacks!=161 or len(proofs)!=16:
        raise ValueError('All fourteen score phases, target and aggregate')
    result={'schema':'ndu.new7.S.saved-scoring-readback.v1','passed':True,
        'source_manifest_sha256':sha,'phases':proofs,'qualified_row_scores':14,
        'named_calls':2673,'native_original_callbacks':161,'native_LINEARIZE':28,
        'full_typed_target_score_aggregate_link_checked':True,
        'new_score_CE_model_codec_native_target_source_calls':0,
        'already_released_private_bytes_read_for_integrity':True,
        'normal_source_environment_and_both_archives_separately_required':True}
    save(root/'SAVED_SCORING_READBACK.json',result)
    return result
