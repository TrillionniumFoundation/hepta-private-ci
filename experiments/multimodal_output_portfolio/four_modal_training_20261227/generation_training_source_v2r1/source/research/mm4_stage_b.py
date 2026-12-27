"""Stage B: restore closed A outputs, release once, train and compare.

No generation from A is replayed. Target release is allowed only after the
independently admitted normal/archives and the separately recorded operator
transfer. Later shared192/Direct128 are supervised development outputs.
"""
from pathlib import Path
import qvi_batch as q
import ndu_weighted_driver as driver
from native_c0_client import NativeClient
import modal_native_adapter as native
import modal_actuators as actuator
import modal_study as full
import modal_finite_table as table
import modal_finite_objective as objective
from modal_recording import cost
import mm4_restore as restore
import mm4_training as training
import mm4_direct as direct
import mm4_result as results
from mm4_phase_control import Coordinator, endpoint_ids
from mm4_targets import TargetIO
from mm4_target_cache import ReleasedTargets
from mm4_contract import PROFILE, SCIENCE_MATRIX
from mm4_public import save


def original_unchanged(base, kernel, before):
    actual = restore.arrays(base)
    if (base.identity != before['base_identity'] or kernel.source_id != before['kernel_identity']
            or set(actual) != set(before['parameter_bytes'])
            or any(actual[k].tobytes() != words for k, words in before['parameter_bytes'].items())
            or kernel.weight.tobytes() != before['kernel_weight_bytes']
            or kernel.bias.tobytes() != before['kernel_bias_bytes']):
        raise ValueError('Every original23 block and kernel word remains frozen')


def score_work(live):
    work = {k: live['full_expected_work'][k] - live['generation_expected_work'][k]
            for k in live['full_expected_work']}
    if work != cost(decode=192, visible_check=192):
        raise ValueError('The saved generation is reused, not charged or replayed again')
    return work


def checked_native_close(client):
    client.close()
    if client.failed or not client.closed or client.sequence != 10 or len(client.contexts) != 8:
        raise ValueError('Fresh HELLO+8LINEARIZE+QUIT, zero VJP and no reused factor')


def run(live, admitted_targets, prior, *, output, source_sha, native_binding,
        publication, work_seconds, recovery_report, operator_release):
    coord = Coordinator(output, source_sha, publication, work_seconds)
    failure = None; stage = 'targets'; target_io = cache = None; completed = {}
    base = live['base']; kernel = live['kernel']; public = live['public']
    owner = live['initial_actuator']; control = live['initial_critic']
    fees = live['fees']; binding = live['target_binding']

    def score_saved():
        nonlocal stage
        stage = 'baseline_score'
        item, guard = coord.make(stage, 'full', score_work(live),
            identities=endpoint_ids(base, owner, control, public, kernel),
            split_role='score_saved', saved_generation=prior)
        rec = item['recorder']; client = None
        rec.snapshot('modal.endpoint_predeclared_inputs', {
            'base_identity': base.identity, 'actuator_identity': owner.identity,
            'critic_identity': control.identity, 'kernel_identity': kernel.source_id,
            'cohort_identity': public['cohort_identity'],
            'fee_identities': tuple(objective.fee_identity(f) for f in fees),
            'expected_work': score_work(live), 'full_expected_work': live['full_expected_work'],
            'saved_generation': prior, 'native_LINEARIZE_expected': 8,
            'new_generation_calls': 0, 'VJP_FD_compile_encoder_expected': 0})
        try:
            client = NativeClient(native_binding, retain=item['phase'].native_retain, before_compute=guard)
            adapter = native.ModalNativeAdapter(q, driver, client)
            rows = live['rows']; closed = live['generation_close']
            released = table.TargetRelease(binding, cache.initial).release(rows, closed, recorder=rec)
            scores = table.score_released(rows, closed, released, recorder=rec)
            local = tuple(objective.evaluate_row(r, s, adapter, fees=f, recorder=rec)
                          for r, s, f in zip(rows, scores, fees))
            global_return = objective.aggregate(local, recorder=rec)
            returned = {'profile': full.PROFILE, 'rows': rows, 'generation_close': closed,
                'release': released, 'scores': scores, 'objectives': local, 'global': global_return,
                'new_native_LINEARIZE': 8, 'new_native_VJP': 0, 'FD': 0, 'compile': 0, 'encoder': 0,
                'new_hard_bundles': 0, 'new_hard_payloads': 0,
                'saved_original_hard_bundles': 48, 'saved_original_hard_payloads': 192,
                'resource_ledger': rec.record(), 'prior_generation_authority': prior,
                'hard_generator_gradient_claimed': False, 'automatic_adoption': False}
            rec.snapshot('modal.complete_endpoint_return_before_checks', returned)
            if (rec.failed or rec.returned_work != score_work(live) or rec.reserved != score_work(live)
                    or len(rec.rows) != 463 or not all(r['return_retained'] for r in rec.rows)):
                raise ValueError('Exact463 scoring/recursive calls after complete admitted generation')
            rec.snapshot('modal.endpoint_semantic_success', {'passed': True,
                'generation_replayed': False, 'targets_returned': True, 'scores_returned': True,
                'objectives_returned': True, 'current_stage_named_calls': 463})
            checked_native_close(client)
            small = results.compact_full(returned, 'baseline')
            rec.snapshot('mm4.wrapper.compact_baseline', small)
            coord.close(item); completed['baseline'] = small
            return returned
        except BaseException:
            if client is not None and not client.closed: client.abort()
            raise

    def shared_endpoint(shared_owner, shared_control):
        nonlocal stage
        stage = 'shared'
        item, guard = coord.make(stage, 'full', live['full_expected_work'],
            identities=endpoint_ids(base, shared_owner, shared_control, public, kernel))
        client = None
        try:
            client = NativeClient(native_binding, retain=item['phase'].native_retain, before_compute=guard)
            adapter = native.ModalNativeAdapter(q, driver, client)
            value = full.run(base, shared_owner, shared_control, public, kernel, adapter, fees,
                             binding, cache.reuse_full, recorder=item['recorder'])
            checked_native_close(client)
            small = results.compact_full(value, 'shared')
            item['recorder'].snapshot('mm4.wrapper.compact_shared', small)
            coord.close(item); completed['shared'] = small
        except BaseException:
            if client is not None and not client.closed: client.abort()
            raise

    try:
        original_unchanged(base, kernel, live['initial_owner_word_binding'])
        targets, _ = coord.make('targets', 'training', cost(decode=8))
        target_io = TargetIO(admitted_targets, public, targets['recorder'], binding,
                             operator_release=operator_release)
        cache = ReleasedTargets(binding, target_io)
        baseline = score_saved()
        committed = cache.commit_baseline(baseline)
        targets['recorder'].snapshot('mm4.target.baseline_cache_commit', {
            'commit': committed, 'target_IO': target_io.record(), 'operator_release': operator_release})
        coord.close(targets)
        original_unchanged(base, kernel, live['initial_owner_word_binding'])
        stage = 'training'
        train, _ = coord.make(stage, 'training', cost())
        shared_proposal = training.build(base, owner, control, baseline, kind='shared',
            proposal_source_sha256=source_sha, recorder=train['recorder'])
        direct_proposal = training.build(base, owner, control, baseline, kind='direct',
            proposal_source_sha256=source_sha, recorder=train['recorder'])
        train['recorder'].snapshot('mm4.training.complete_fixed_two_candidates', {
            'shared': shared_proposal, 'direct': direct_proposal, 'source_target_reads_new': 0,
            'independent_Direct_training': True, 'one_simultaneous_step_each': True,
            'post_supervision_development': True})
        coord.close(train)
        del baseline
        shared_owner = shared_proposal['candidate']['actuator']
        shared_control = shared_proposal['candidate']['critic']
        shared_endpoint(shared_owner, shared_control)
        stage = 'direct'; direct_owner = direct_proposal['candidate']['actuator']
        ks = tuple(len(actuator.selected_positions(p, 0, 0)) for p in public['packets'])
        item, _ = coord.make(stage, 'direct', direct.expected_work(ks),
            identities=endpoint_ids(base, direct_owner, None, public))
        returned = direct.run(base, direct_owner, public, fees, cache, recorder=item['recorder'])
        small = results.compact_direct(returned)
        item['recorder'].snapshot('mm4.wrapper.compact_direct', small)
        coord.close(item); completed['direct'] = small
        del returned
        original_unchanged(base, kernel, live['initial_owner_word_binding'])
        stage = 'summary'; summary, _ = coord.make(stage, 'training', cost())
        chosen = summary['recorder'].call('mm4.select_complete_finite_menu', cost(), results.select,
            completed['baseline'], completed['shared'], completed['direct'])
        summary['recorder'].snapshot('mm4.wrapper.complete_result_before_final_checks', {
            'selection': chosen, 'completed_B_phase_references': coord.references,
            'prior_A': prior, 'target_source_record': target_io.record(), 'target_cache_record': cache.record(),
            'fee_policy': live['fee_policy'], 'fee_records': live['fee_records'],
            'baseline': completed['baseline'], 'shared': completed['shared'], 'direct': completed['direct'],
            'fixed_step': training.STEP, 'planned_matrix': SCIENCE_MATRIX,
            'post_training_outputs_not_called_blind': True})
        coord.close(summary)
        calls = {x['phase_id']: len(x['recorder'].rows) for x in coord.phases}
        expected = {'targets': 22, 'baseline_score': 463, 'training': 59, 'shared': 1491, 'direct': 749, 'summary': 1}
        if (calls != expected or sum(calls.values()) != 2785
                or target_io.record()['failed'] or cache.record()['attempted_reuse'] != ('shared', 'direct')
                or (target_io.descriptor_reads, target_io.payload_reads, target_io.decodes) != (2, 8, 8)):
            raise ValueError('Complete fixed B matrix, no retry or omitted candidate')
        return {'schema': 'ndu.modal4.stage-b.result.v2', 'profile': PROFILE,
            'phase_references': dict(coord.references), 'prior_stage_A': prior,
            'live_recovery': recovery_report, 'operator_target_release': operator_release,
            'selection': chosen, 'target_source_record': target_io.record(), 'target_cache_record': cache.record(),
            'fee_policy': live['fee_policy'], 'fee_records': live['fee_records'],
            'baseline': completed['baseline'], 'shared': completed['shared'], 'direct': completed['direct'],
            'actual_named_calls_by_phase': calls, 'actual_stage_B_named_calls': 2785,
            'actual_stage_A_named_calls': 1102, 'actual_named_calls_total': 3887,
            'actuator_owner_identities': {'initial': owner.identity, 'shared': shared_owner.identity, 'direct': direct_owner.identity},
            'critic_owner_identities': {'initial': control.identity, 'shared': shared_control.identity},
            'original23_and_kernel_frozen': True, 'native_LINEARIZE': 16, 'native_VJP': 0,
            'local_critic_partial_pullbacks': 2, 'new_global_physical_VJP_FD_LP_encoder_compile': 0,
            'hard_bundles_A_plus_B': 128, 'hard_payloads_A_plus_B': 512,
            'new_stage_B_hard_bundles': 80, 'new_stage_B_hard_payloads': 320,
            'pre_first_scientific_release_payloads': 192, 'post_supervision_development_payloads': 320,
            'automatic_adoption': False, 'two_predeclared_normal_jobs_not_an_automatic_retry': True}
    except BaseException as error:
        failure = error
        save(Path(output)/'STUDY_FAILED_PREFIX.json', {'profile': PROFILE, 'stage': stage,
            'error': {'type': type(error).__name__, 'message': str(error)},
            'completed_phase_references': coord.references, 'completed_compact_results': completed,
            'target_source_record': None if target_io is None else target_io.record(),
            'target_cache_record': None if cache is None else cache.record(), 'automatic_retry': False})
        raise
    finally:
        coord.finish(error=failure, stage=stage)
