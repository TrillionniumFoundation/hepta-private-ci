"""Fixed inference and saved-byte readback, without a target-reader argument.

Legacy storage kind 'training' is used solely as its auxiliary typed format.
This semantic profile has zero training. N2 full/direct seal handlers are not
used as evidence for this new N7/selected-support generation.
"""
import gc
import hashlib
import json
from pathlib import Path
from actor72_io import save, read
from mm4_recording import PhaseRetention
from mm4_artifacts import verify_phase, checked
from mm4_readback import Session, read_all, receipt_matches
from modal_recording import Recorder, cost
import modal_actuators as actuator
import mm4_fees
from pe_contract import (PROFILE, EPISODES, PARTICIPANTS, ARM_NAMES, digest, keys,
                         validate_arms, declared_matrix)
from pe_checkpoint import load_words
from pe_public import load_row
import pe_forward


def small_projection(view, names):
    """Select small root fields after full graph validation; never copy tapes.

    The unchanged GraphView.materialize limit is32768 nodes. Complete paid
    rows can exceed it because they retain stencil tapes. Their whole typed
    graph is still validated; only metadata and hard-output records are
    materialized for this independent payload readback.
    """
    cell = view.manifest['root']
    if type(cell) is not dict or set(cell) != {'ref'}:
        raise ValueError('Complete row is a retained mapping')
    root = view.node(cell['ref'])
    if root['kind'] != 'dict':
        raise ValueError('Complete row mapping node')
    found = {}
    for key, value in root['items']:
        name = view.materialize(key, max_nodes=128)
        if name in names:
            if name in found: raise ValueError('Unique root projection field')
            found[name] = view.materialize(value)
    if set(found) != set(names):
        raise ValueError('Every required root projection field exists')
    return found


def phase(root, phase_id, work, expected_named, *, source_sha, seconds, raw_cap):
    retention = PhaseRetention(str(Path(root)/phase_id), phase_id=phase_id, kind='training',
        seconds=seconds, raw_cap=raw_cap, source_manifest_sha256=source_sha,
        admission={'source_manifest_sha256': source_sha, 'declared_work': work,
            'semantic_profile': PROFILE, 'semantic_training_calls': 0,
            'legacy_storage_kind_is_auxiliary_not_supervised_training': True})
    return retention, Recorder(work, retention.retain, max_calls=expected_named)


def generate(freeze, admitted_public, *, output, source_sha, seconds_per_phase=120.0):
    """External normal/source/environment gates must run before entry."""
    output = Path(output); output.mkdir(parents=False, exist_ok=False)
    phases_root = output/'phases'; phases_root.mkdir()
    if digest(freeze['value']) != freeze['identity'] or admitted_public['freeze_identity'] != freeze['identity']:
        raise ValueError('Same frozen checkpoint and public preparation')
    arms = validate_arms(tuple(freeze['value']['arms'])); models = load_words(freeze)
    base, kernel = models['base'], models['kernel']
    value = freeze['value']['fee_policy']; price = mm4_fees.policy(value['old_fee_source_sha256'])
    if digest(price['value']) != digest(value):
        raise ValueError('Unchanged complete fee policy')
    inputs = {}; predictions = {}; open_phase = open_recorder = None
    try:
        for i, episode in enumerate(EPISODES):
            open_phase, open_recorder = phase(phases_root, 'public_%02d' % i, cost(decode=4), 17,
                source_sha=source_sha, seconds=seconds_per_phase, raw_cap=128 << 20)
            public = load_row(admitted_public, i, recorder=open_recorder)
            input_ref = open_phase.close(open_recorder, expected_named=17)
            inputs[episode] = {'phase': input_ref, 'observation_identity': public['packet'].identity,
                              'window_identity': public['window_identity']}
            open_phase = open_recorder = None; predictions[episode] = {}
            for j, arm in enumerate(arms):
                owner = models['owners'][arm['phase']]
                control = models['critics'][arm['phase']] if arm['mask'] is None else None
                k = len(actuator.selected_positions(public['packet'], 0, 0))
                expected, count = pe_forward.work(arm, k), pe_forward.named(arm)
                open_phase, open_recorder = phase(phases_root, 'prediction_%02d_%d' % (i, j), expected, count,
                    source_sha=source_sha, seconds=seconds_per_phase, raw_cap=768 << 20)
                row, receipt = pe_forward.run_row(base, owner, control, kernel,
                    public['packet'], public['embedding'], arm, recorder=open_recorder)
                ref = open_phase.close(open_recorder, expected_named=count)
                predictions[episode][arm['name']] = {'phase': ref, 'row_identity': row['identity'],
                    'row_receipt': receipt, 'metadata': row['metadata'],
                    'fees': mm4_fees.record(public['packet'], mm4_fees.per_row(public['packet'], price), price)}
                open_phase = open_recorder = None; del row; gc.collect()
            del public
        if len({v['observation_identity'] for v in inputs.values()}) != 7:
            raise ValueError('Seven distinct observations, no substituted or repeated video')
        for o in models['owners'].values(): o.validate()
        for c in models['critics'].values(): c.validate()
        base.validate(); kernel.check()
        result = {'schema': 'ndu.modal4.prospective-generation-return.v1', 'profile': PROFILE,
            'storage_complete': True, 'source_manifest_sha256': source_sha,
            'model_freeze_identity': freeze['identity'], 'preparation_plan_identity': admitted_public['plan_identity'],
            'public_binding_identity': digest(admitted_public['binding']), 'episodes': EPISODES,
            'participants': PARTICIPANTS, 'inputs': inputs, 'predictions': predictions,
            'arms': arms, 'matrix': declared_matrix(arms), 'scientific_target_source_reads': 0,
            'training_DP_LP_updates_FD_VJP': 0, 'fresh_candidate_model_roots': 28,
            'new_encoder_forwards_in_this_consumer': 0,
            'full_normal_archives_source_after_and_independent_readback_still_required': True,
            'automatic_adoption': False}
        save(output/'GENERATION_RETURN.json', result)
        return result
    except BaseException as error:
        if open_phase is not None:
            open_phase.note_failure(error)
            try: open_phase.close(open_recorder, expected_named=open_recorder.max_calls)
            except BaseException: pass
        save(output/'FAILED_PREFIX.json', {'error': (type(error).__name__, str(error)),
            'complete_inputs': inputs, 'complete_predictions': predictions,
            'target_reads': 0, 'automatic_retry': False})
        raise


def verify_saved_row(item, *, source_sha, expected_root, arm, observation):
    """Read every typed return and actual hard bytes; no model/codec replay."""
    ref = item['phase']; count = pe_forward.named(arm); root = Path(expected_root)
    verify_phase(ref, source_sha=source_sha, expected_root=str(root), expected_named=count, expected_kind='training')
    index = json.loads(checked(root, ref['logical_index'], 16 << 20))
    previous = json.loads(checked(root, ref['readback'], 16 << 20))
    prefix = json.loads(read(root/'FINAL_PREFIX.json', 16 << 20)); entries = tuple(index['entries'])
    typed = read_all(root/'records', entries, phase_id=ref['phase_id'], kind='training',
        ledger=prefix['ledger'], expected_named=count, expected_work=ref['counts']['work'],
        payload_seal=None, complete_comparison=previous['complete_original_comparison'])
    hits = [x for x in entries if x['label'] == 'pe.complete_row_arm_return']
    if len(hits) != 1 or not receipt_matches(item['row_receipt'], hits[0], ref['phase_id']):
        raise ValueError('Unique original whole row/arm return and actual ACK')
    session = Session(root/'records'); view = None
    try:
        view = session.view(hits[0]); view.validate()
        row = small_projection(view, ('identity', 'metadata', 'emitted'))
        if (row['identity'] != item['row_identity'] or digest(row['metadata']) != row['identity']
                or digest(row['metadata']) != digest(item['metadata']) or row['metadata']['arm'] != arm
                or row['metadata']['packet_identity'] != observation or row['metadata']['target_reads'] != 0
                or tuple(row['emitted']) != keys(arm)):
            raise ValueError('Whole saved row, owner, observation and ordered fixed support')
        view.close(); view = None
        by_sequence = {e['sequence']: e for e in entries}; payloads = []
        for key in keys(arm):
            returned = row['emitted'][key]; receipt = returned['complete_return_receipt']
            entry = by_sequence[receipt['sequence']]
            if entry['label'] != 'modal.complete_hard_output_return' or not receipt_matches(receipt, entry, ref['phase_id']):
                raise ValueError('The actual output return, not a copied descriptor list')
            view = session.view(entry); view.validate(); actual = view.materialize()
            if (actual['frame_identity'] != returned['frame_identity']
                    or actual['output_identity'] != returned['output_identity']
                    or actual['emitted'] != returned['emitted']
                    or actual['emitted']['observation_identity'] != observation
                    or actual['emitted']['target_accesses'] != 0 or actual['emitted']['complete_heads_consumed'] != 4):
                raise ValueError('Full original codec/visible-return/payload binding')
            for m, raw in enumerate(actual['emitted']['payloads']):
                if type(raw) is not bytes: raise TypeError('Original hard bytes')
                payloads.append({'key': key, 'mode': m, 'bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest()})
            view.close(); view = None
        if tuple(payloads) != tuple(row['metadata']['payloads']):
            raise ValueError('Every original hard payload read and equal to its seal')
        return {'passed': True, 'row_identity': row['identity'], 'phase': ref,
            'complete_row_entry': hits[0], 'journal': typed['journal'],
            'typed_logical_returns': typed['logical_returns'], 'payloads': payloads,
            'new_codec_model_or_target_calls': 0, 'full_normal_and_archives_still_required': True}
    finally:
        if view is not None: view.close()
        session.close()


def verify_all_predictions(result, freeze, *, generation_root, source_sha):
    """Internal readback component, not a normal/target-release authority."""
    arms = validate_arms(tuple(freeze['value']['arms'])); root = Path(generation_root)
    if (result['schema'] != 'ndu.modal4.prospective-generation-return.v1'
            or result['source_manifest_sha256'] != source_sha or result['model_freeze_identity'] != freeze['identity']
            or result['storage_complete'] is not True
            or result['scientific_target_source_reads'] != 0 or result['training_DP_LP_updates_FD_VJP'] != 0
            or tuple(result['episodes']) != EPISODES or digest(result['matrix']) != digest(declared_matrix(arms))
            or digest(result['arms']) != digest(arms)
            or set(result['inputs']) != set(EPISODES) or set(result['predictions']) != set(EPISODES)
            or len({v['observation_identity'] for v in result['inputs'].values()}) != 7):
        raise ValueError('Whole fixed seven-video pre-target generation')
    checks = {}; total = 0
    for i, episode in enumerate(EPISODES):
        if set(result['predictions'][episode]) != set(ARM_NAMES): raise ValueError('All four frozen arms')
        checks[episode] = {}; observation = result['inputs'][episode]['observation_identity']
        ref = result['inputs'][episode]['phase']; input_root = root/'phases'/('public_%02d' % i)
        verify_phase(ref, source_sha=source_sha, expected_root=str(input_root),
            expected_named=17, expected_kind='training')
        index = json.loads(checked(input_root, ref['logical_index'], 16 << 20))
        prefix = json.loads(read(input_root/'FINAL_PREFIX.json', 16 << 20))
        prior_rb = json.loads(checked(input_root, ref['readback'], 16 << 20))
        read_all(input_root/'records', tuple(index['entries']), phase_id=ref['phase_id'], kind='training',
            ledger=prefix['ledger'], expected_named=17, expected_work=cost(decode=4),
            payload_seal=None, complete_comparison=prior_rb['complete_original_comparison'])
        matches = [e for e in index['entries'] if e['label'] == 'pe.complete_public_row']
        if len(matches) != 1: raise ValueError('One original public-row return')
        session = Session(input_root/'records'); view = None
        try:
            view = session.view(matches[0]); view.validate(); returned = view.materialize()
            if (returned['episode_id'] != episode or returned['participant_id'] != PARTICIPANTS[i]
                    or returned['observation_identity'] != observation
                    or returned['packet']['identity'] != observation
                    or returned['target_reads'] != 0 or returned['new_encoder_calls'] != 0):
                raise ValueError('Whole original public-return binding')
        finally:
            if view is not None: view.close()
            session.close()
        for j, arm in enumerate(arms):
            item = result['predictions'][episode][arm['name']]
            proof = verify_saved_row(item, source_sha=source_sha,
                expected_root=root/'phases'/('prediction_%02d_%d' % (i, j)), arm=arm, observation=observation)
            checks[episode][arm['name']] = proof; total += len(proof['payloads'])
    if total != declared_matrix(arms)['hard_payloads']:
        raise ValueError('No target release on a partial cohort/arm prefix')
    return {'schema': 'ndu.modal4.prospective-all-payload-readback.v1', 'passed': True,
        'model_freeze_identity': freeze['identity'], 'source_manifest_sha256': source_sha,
        'rows': checks, 'payloads_read_in_full': total, 'all7_all4arms_complete': True,
        'new_model_codec_target_calls': 0, 'separate_normal_two_archive_source_after_admission_required': True,
        'target_release_authorized': False}
