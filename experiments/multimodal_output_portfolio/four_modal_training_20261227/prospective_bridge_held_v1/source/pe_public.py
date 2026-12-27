"""Admit a future public-only seven-video producer and original F32 words.

No such seven-row producer is asserted to exist. Exact upstream normal,
archive, source and encoder admission is a separate required artifact.
"""
import hashlib
import json
from pathlib import Path
import numpy as np
from actor72_io import read
from natural400_common import owned
import natural400_media as media
from mm4_inputs import file_read, decode_embedding
from modal_recording import cost, codec_hooks
from pe_contract import PROFILE, EPISODES, PARTICIPANTS, EXPOSURE, digest, sha


def preparation_plan(freeze, *, inventory_pin, producer_source_pin, encoder_lock_pin, window_rule_pin):
    """Identity-only declaration, to be published before preparing test inputs.

The pinned window rule must fix one window per video without reward-based
filtering, use the unchanged observation-mask/codec, and retain failures.
This function neither invents frame counts nor reads annotation contents.
"""
    if digest(freeze['value']) != freeze['identity']:
        raise ValueError('Actual model/mode freeze')
    for pin in (inventory_pin, producer_source_pin, encoder_lock_pin, window_rule_pin):
        sha(pin['sha256'])
        if type(pin['bytes']) is not int or pin['bytes'] <= 0:
            raise ValueError('Pre-existing complete profile identity, not an unknown version')
    value = {'schema': 'ndu.modal4.prospective-public-preparation-plan.v1',
        'model_freeze_identity': freeze['identity'], 'episodes': EPISODES, 'participants': PARTICIPANTS,
        'inventory': inventory_pin, 'producer_source': producer_source_pin,
        'encoder_lock': encoder_lock_pin, 'window_rule': window_rule_pin,
        'one_window_per_video': True, 'reward_based_selection': False,
        'all_seven_or_preserved_incomplete_result': True, 'replacement_or_dropping_failed_videos': False,
        'previous_32_participant_cohorts_excluded': True, 'history_scope': EXPOSURE,
        'new_public_observed_files': 28, 'new_raw_unit_F32_pair_files': 28,
        'new_encoder_forwards_if_not_preexisting': 28,
        'operator_annotation_and_media_IO_must_be_disclosed': True,
        'generator_may_not_consume_private_descriptor_or_target': True,
        'no_execution_authority': True}
    return {'value': value, 'identity': digest(value)}


def admit(binding, freeze, plan, *, upstream_audit_raw):
    """Checks a previously admitted producer's public projection, no payload IO.

The caller must independently verify the audit's normal, whole archives and
source. A JSON passed bit alone is not an executable upstream admission.
The caller's full audit identity is frozen before this consumer starts.
"""
    if digest(plan['value']) != plan['identity'] or plan['value']['model_freeze_identity'] != freeze['identity']:
        raise ValueError('The input plan was fixed for this complete frozen model')
    required = {'schema', 'profile', 'preparation_plan_identity', 'model_freeze_identity',
                'upstream_audit', 'rows', 'target_bodies_present_in_public_binding'}
    if (type(binding) is not dict or set(binding) != required
            or binding['schema'] != 'ndu.modal4.prospective-public-input.v1' or binding['profile'] != PROFILE
            or binding['preparation_plan_identity'] != plan['identity']
            or binding['model_freeze_identity'] != freeze['identity']
            or binding['target_bodies_present_in_public_binding'] is not False):
        raise ValueError('New seven-video public binding, not the old development16 descriptor')
    pin = binding['upstream_audit']
    if (type(upstream_audit_raw) is not bytes or len(upstream_audit_raw) != pin['bytes']
            or hashlib.sha256(upstream_audit_raw).hexdigest() != pin['sha256']):
        raise ValueError('The whole separately verified upstream audit original')
    audit = json.loads(upstream_audit_raw)
    if (audit['schema'] != 'ndu.modal4.prospective-public-producer-admission.v1'
            or audit['passed'] is not True or audit['preparation_plan_identity'] != plan['identity']
            or audit['model_freeze_identity'] != freeze['identity']
            or tuple(audit['episodes']) != EPISODES
            or not all(audit[k] is True for k in ('normal_exit0_complete', 'all_archives_sha_crc_eof',
                'sources_after_unchanged', 'model_and_plan_published_before_new_public_preparation',
                'encoder_lock_matches_plan', 'private_supervision_excluded_from_generator'))):
        raise ValueError('Required full upstream proof; it is currently a missing external gate')
    rows = binding['rows']
    if type(rows) is not list or len(rows) != 7:
        raise ValueError('All seven frozen episodes, in original order')
    for i, row in enumerate(rows):
        if (set(row) != {'episode_id', 'participant_id', 'source_asset_identity', 'window_identity',
                'public_producer_identity', 'observed', 'embeddings', 'private_descriptor_commitment'}
                or (row['episode_id'], row['participant_id']) != (EPISODES[i], PARTICIPANTS[i])
                or len(row['observed']) != 4 or len(row['embeddings']) != 4):
            raise ValueError('Exact episode/window identity, not an ordinal substitution')
        for k in ('source_asset_identity', 'window_identity', 'public_producer_identity'):
            sha(row[k])
        for m, (obs, emb) in enumerate(zip(row['observed'], row['embeddings'])):
            if set(obs) != {'path', 'bytes', 'sha256'} or not Path(obs['path']).is_absolute():
                raise ValueError('Actual public file descriptor')
            if set(emb) != {'file', 'raw_f32_sha256', 'unit_f32_sha256', 'input_sha256', 'mode'}:
                raise ValueError('Original raw/unit F32 pairs and their exact public input')
            if (emb['input_sha256'] != obs['sha256'] or emb['mode'] != m
                    or emb['file']['bytes'] != 6144 or not Path(emb['file']['path']).is_absolute()):
                raise ValueError('Original four encoder outputs; no guessed or reused other-video vector')
            for x in (obs['sha256'], emb['file']['sha256'], emb['raw_f32_sha256'], emb['unit_f32_sha256']):
                sha(x)
        target = row['private_descriptor_commitment']
        if set(target) != {'bytes', 'sha256'} or type(target['bytes']) is not int or not 0 < target['bytes'] <= 65536:
            raise ValueError('Private content commitment only, before prediction')
        sha(target['sha256'])
    if audit['public_rows'] != rows:
        raise ValueError('Every actual staged word/identity belongs to the independently verified producer')
    return {'binding': binding, 'plan_identity': plan['identity'], 'freeze_identity': freeze['identity'],
        'new_target_body_reads': 0, 'new_encoder_calls': 0,
        'external_upstream_admission_is_required_and_not_implemented_here': True}


def load_row(admitted, index, *, recorder):
    if type(index) is not int or index not in range(7) or recorder.rows:
        raise ValueError('One fresh public row phase')
    if recorder.limits != cost(decode=4):
        raise ValueError('Four original observed decodes; no encoder work here')
    row = admitted['binding']['rows'][index]
    raws = tuple(recorder.call('pe.public_file_read', cost(), file_read, p, 65536) for p in row['observed'])
    with codec_hooks(recorder):
        packet = recorder.call('pe.packet_admit', cost(), media.admit_packet, raws)
    parts = []
    for item in row['embeddings']:
        raw = recorder.call('pe.embedding_file_read', cost(), file_read, item['file'], 65536)
        returned = recorder.call('pe.F32_promotion', cost(), decode_embedding, raw, item)
        pair = returned['raw_f32_pair']; unit = returned['unit_promoted_f64']
        if (pair.shape != (2, 768) or pair.dtype.str != '<f4' or not np.isfinite(pair).all()
                or unit.shape != (768,) or unit.dtype.str != '<f8' or not np.isfinite(unit).all()
                or abs(float(np.sum(unit*unit))-1) > 1e-4):
            raise ValueError('Original finite F32 unit feature, promoted without renormalization')
        parts.append(unit)
    result = {'packet': packet, 'embedding': owned(np.stack(parts)[None, :, :]),
        'episode_id': row['episode_id'], 'participant_id': row['participant_id'],
        'window_identity': row['window_identity'], 'observation_identity': packet.identity,
        'model_freeze_identity': admitted['freeze_identity'], 'metadata': row,
        'new_encoder_calls': 0, 'target_reads': 0}
    recorder.snapshot('pe.complete_public_row', result)
    if (len(recorder.rows) != 17 or recorder.failed or recorder.reserved != cost(decode=4)
            or recorder.returned_work != cost(decode=4)):
        raise ValueError('Exactly17 public read/decode/promotion calls')
    return result
