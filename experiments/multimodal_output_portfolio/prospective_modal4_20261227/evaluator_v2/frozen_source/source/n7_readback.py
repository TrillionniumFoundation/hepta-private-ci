"""Independent whole saved S returns. No score/CE/native/model recomputation."""
from pathlib import Path
from actor72_io import read
from pp_io import parse
from pe_contract import EPISODES,ARM_NAMES,keys,validate_arms,digest
from mm4_readback import Session
from mm4_public import project
from modal_recording import cost
from n7_saved import auxiliary
from n7_contract import actual_matrix


def saved_value(root,entries,label):
    hits=[e for e in entries if e['label']==label]
    if len(hits)!=1:raise ValueError('Unique original complete return: '+label)
    session=Session(Path(root)/'records');view=None
    try:
        view=session.view(hits[0]);view.validate();value=view.materialize()
        return value,{'entry':hits[0],'journal':{k:session.index[k] for k in ('bytes','sha256')}}
    finally:
        if view is not None:view.close()
        session.close()


def scoring(result,freeze,*,root,source_sha):
    root=Path(root);arms=validate_arms(tuple(freeze['value']['arms']));matrix=actual_matrix(freeze)
    if (result['schema']!='ndu.modal4.n7.fixed-scoring-return.v2' or result['passed'] is not True
            or result['model_freeze_identity']!=freeze['identity']
            or result['source_manifest_sha256']!=source_sha
            or result['named_calls']!=matrix['S_named'] or len(result['phases'])!=30
            or result['new_native_LINEARIZE']!=matrix['native_LINEARIZE']
            or result['actual_native_callbacks']!=23*matrix['native_worker_sessions']
            or any(result[k]!=0 for k in ('new_public_generation_calls','test_DP_LP_updates_FD_VJP','test_reselection'))
            or result['automatic_adoption'] is not False):
        raise ValueError('Complete fixed original scoring matrix; no optimization gate')
    reports={};target_ref=result['phases']['targets'];target_root=root/'phases/pe7_targets'
    evidence=auxiliary(target_ref,source_sha=source_sha,expected_root=target_root,
        expected_named=77,expected_work=cost(decode=28))
    target,locator=saved_value(target_root,evidence['entries'],'pe7.target.complete_source_return_before_counts')
    if (target['target_law_identity']!=result['target_law_identity']
            or target['source_reads']!={'descriptors':7,'payloads':28,'decodes':28}
            or len(target['targets'])!=7 or any(len(x)!=4 for x in target['targets'])):
        raise ValueError('Exactly seven once-released complete target rows')
    reports['targets']={'typed':evidence['typed'],'locator':locator}
    del target
    for i,episode in enumerate(EPISODES):
        if set(result['objectives'][episode])!=set(ARM_NAMES):raise ValueError('All four original arms')
        for j,arm in enumerate(arms):
            dynamic=int(arm['mask'] is None);bundles=len(keys(arm));pid='pe7_score_%02d_%d'%(i,j)
            path=root/'phases'/pid
            evidence=auxiliary(result['phases'][pid],source_sha=source_sha,expected_root=path,
                expected_named=9*bundles+6*dynamic,
                expected_work=cost(decode=4*bundles,visible_check=4*bundles),native_expected=23*dynamic)
            value,locator=saved_value(path,evidence['entries'],'pe7.complete_row_score_before_checks')
            if (project(value['objective'])!=result['objectives'][episode][arm['name']]
                    or value['target_law_identity']!=result['target_law_identity']
                    or value['hard_scores']['row_identity']!=value['row_identity']
                    or tuple(value['hard_scores']['scores'])!=keys(arm)
                    or value['generation_replayed'] is not False or value['test_updates_or_selection']!=0):
                raise ValueError('Full actual hard reward and objective returns, not summary-only values')
            if dynamic:
                original,_=saved_value(path,evidence['entries'],'pe.complete_fixed_policy_objective')
                if project(original)!=project(value['objective']):raise ValueError('Original dynamic objective snapshot')
            reports[pid]={'typed':evidence['typed'],'native':evidence['native'],'locator':locator}
            del value
    path=root/'phases/pe7_aggregate'
    evidence=auxiliary(result['phases']['aggregate'],source_sha=source_sha,expected_root=path,
        expected_named=24,expected_work=cost())
    aggregate,locator=saved_value(path,evidence['entries'],'pe7.complete_fixed_aggregate')
    if project(aggregate)!=result['aggregate']:raise ValueError('Every actual context/participant return and F64 word')
    reports['aggregate']={'typed':evidence['typed'],'locator':locator}
    return {'schema':'ndu.modal4.n7.scoring-readback.v2','passed':True,'phases':reports,
        'all30_phase_typed_originals_checked':True,'named_calls':matrix['S_named'],
        'actual_native_callbacks':23*matrix['native_worker_sessions'],
        'new_score_CE_native_model_target_source_calls':0,
        'already_released_private_return_bytes_read_for_integrity':True,
        'normal_two_archives_source_after_separately_required':True}
