"""Post-readback fixed-arm scoring; no inference replay or test selection."""
import gc
from pathlib import Path
from mm4_public import save,project
from modal_recording import cost
import mm4_fees
from pe_contract import EPISODES,ARM_NAMES,digest,keys,validate_arms,declared_matrix
from pe_checkpoint import load_words
from pe_prediction import phase
from pe_objective import hard_scores,evaluate,aggregate
from n7_targets import ReleaseOnce
from n7_saved import restore_prediction,auxiliary
from n7_native import FreshFour


def run(freeze,public_binding,generation,generation_admission,release_binding,release_admission,
        *,output,source_sha,native_binding,guard):
    root=Path(output);root.mkdir(parents=False,exist_ok=False);phases=root/'phases';phases.mkdir()
    arms=validate_arms(tuple(freeze['value']['arms']));matrix=declared_matrix(arms)
    models=load_words(freeze);price=mm4_fees.policy(freeze['value']['fee_policy']['old_fee_source_sha256'])
    if digest(price['value'])!=digest(freeze['value']['fee_policy']):raise ValueError('Same frozen normative fee policy')
    if (generation_admission['model_freeze_identity']!=freeze['identity']
            or generation_admission['generation_result_identity']!=digest(generation)):
        raise ValueError('Actual complete independently admitted generation, not a replacement')
    open_phase=open_rec=native=target_io=None;completed={};refs={};restore_reports={};result=None
    try:
        guard()
        open_phase,open_rec=phase(phases,'pe7_targets',cost(decode=28),77,
            source_sha=source_sha,seconds=120,raw_cap=128<<20)
        target_io=ReleaseOnce(release_binding,public_binding,release_admission,open_rec)
        targets=target_io()
        refs['targets']=open_phase.close(open_rec,expected_named=77)
        auxiliary(refs['targets'],source_sha=source_sha,expected_root=phases/'pe7_targets',
            expected_named=77,expected_work=cost(decode=28))
        open_phase=open_rec=None
        for i,episode in enumerate(EPISODES):
            completed[episode]={};restore_reports[episode]={}
            observation=generation['inputs'][episode]['observation_identity']
            if observation!=targets['observation_identities'][i]:raise ValueError('Same released target/observation row')
            for j,arm in enumerate(arms):
                guard();item=generation['predictions'][episode][arm['name']]
                row,restored=restore_prediction(item,source_sha=generation_admission['source_manifest_sha256'],
                    generation_root=generation_admission['generation_root'],index=i,arm_index=j,arm=arm,
                    observation=observation,models=models)
                restore_reports[episode][arm['name']]=restored
                bundle_count=len(keys(arm));dynamic=int(arm['mask'] is None)
                work=cost(decode=4*bundle_count,visible_check=4*bundle_count)
                count=9*bundle_count+6*dynamic;pid='pe7_score_%02d_%d'%(i,j)
                open_phase,open_rec=phase(phases,pid,work,count,source_sha=source_sha,
                    seconds=120,raw_cap=256<<20)
                fees=mm4_fees.per_row(row['packet'],price)
                if digest(project(mm4_fees.record(row['packet'],fees,price)))!=digest(item['fees']):
                    raise ValueError('Actual same-row saved fee words and exact fractions')
                score=hard_scores(row,targets['targets'][i],recorder=open_rec)
                native=None
                if dynamic:
                    def before():guard();open_phase.before_compute()
                    native=FreshFour(native_binding,open_rec,before)
                objective=evaluate(row,score,fees=fees,adapter=None if native is None else native.adapter,
                    recorder=open_rec)
                native_result=None if native is None else native.close();native=None
                returned={'row_identity':row['identity'],'hard_scores':score,'objective':objective,
                    'target_law_identity':targets['target_law_identity'],'fees':fees,'native':native_result,
                    'generation_replayed':False,'test_updates_or_selection':0}
                open_rec.snapshot('pe7.complete_row_score_before_checks',returned)
                ref=open_phase.close(open_rec,expected_named=count)
                auxiliary(ref,source_sha=source_sha,expected_root=phases/pid,expected_named=count,
                    expected_work=work,native_expected=23*dynamic)
                refs[pid]=ref;completed[episode][arm['name']]=objective
                open_phase=open_rec=None;del row,score,returned;gc.collect()
        guard()
        open_phase,open_rec=phase(phases,'pe7_aggregate',cost(),24,source_sha=source_sha,
            seconds=120,raw_cap=128<<20)
        combined=aggregate(completed,recorder=open_rec)
        open_rec.snapshot('pe7.complete_fixed_aggregate',combined)
        refs['aggregate']=open_phase.close(open_rec,expected_named=24)
        auxiliary(refs['aggregate'],source_sha=source_sha,expected_root=phases/'pe7_aggregate',
            expected_named=24,expected_work=cost())
        open_phase=open_rec=None
        actual_named=sum(r['counts']['named_calls'] for r in refs.values())
        if (len(refs)!=30 or actual_named!=77+matrix['score_named_excluding_release']
                or target_io.record()['failed']):
            raise ValueError('Exactly30 post-seal phases and the predeclared complete scoring matrix')
        result={'schema':'ndu.modal4.n7.fixed-scoring-return.v2','passed':True,
            'model_freeze_identity':freeze['identity'],'source_manifest_sha256':source_sha,
            'generation_admission':generation_admission,'target_release_admission':release_admission,
            'source_target_record':target_io.record(),'target_law_identity':targets['target_law_identity'],
            'objectives':completed,'aggregate':combined,'restore_reports':restore_reports,'phases':refs,
            'matrix':matrix,'named_calls':actual_named,'new_native_LINEARIZE':matrix['native_LINEARIZE'],
            'actual_native_callbacks':23*matrix['native_worker_sessions'],
            'new_public_generation_calls':0,'test_DP_LP_updates_FD_VJP':0,'test_reselection':0,
            'automatic_adoption':False,'two_participant_descriptive_scope':True,
            'full_source_environment_archive_normal_success_still_required':True}
        save(root/'SCORING_RETURN.json',result)
        return result
    except BaseException as exc:
        if native is not None:
            try:native.abort()
            except BaseException as err:exc.add_note('Native abort failed: '+repr(err))
        if open_phase is not None:
            open_phase.note_failure(exc)
            try:open_phase.close(open_rec,expected_named=open_rec.max_calls)
            except BaseException as err:exc.add_note('Original phase close failed: '+repr(err))
        save(root/'FAILED_PREFIX.json',{'error':(type(exc).__name__,str(exc)),
            'completed_objectives':completed,'closed_phases':refs,
            'target_prefix':None if target_io is None else target_io.record(),
            'automatic_retry_or_model_replay':False})
        raise
