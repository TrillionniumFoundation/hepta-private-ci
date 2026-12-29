"""Fixed exposed ordinal2/3: only public words are loaded by this module."""
import hashlib
import json
from pathlib import Path
import numpy as np
from actor72_io import read, identity
from natural400_common import owned
import natural400_media as media
import modal_finite_table as table
from modal_recording import cost, codec_hooks
from mm4_contract import (PROFILE, ORDINALS, EPISODES, GROUPS, BASE_OWNER, OWNER_NPZ,
    OWNER_ORIGIN_JOB, OWNER_ORIGIN_RESULT_SHA, KERNEL_NPZ, ENCODER_JOB, ENCODER_COMMIT,
    OBSERVED_SHA, EMBEDDING_SHA, SELECTED_SHA, TARGET_METADATA_SHA)


def sha(s):
    if type(s) is not str or len(s) != 64 or any(c not in '0123456789abcdef' for c in s):
        raise ValueError('Complete exact byte identity')
    return s


def file_read(pin, cap):
    if (type(pin) is not dict or set(pin) != {'path', 'bytes', 'sha256'}
            or type(pin['path']) is not str or not Path(pin['path']).is_absolute()
            or type(pin['bytes']) is not int or not 0 <= pin['bytes'] <= cap):
        raise ValueError('Bounded actual regular-file pin; no live Path in a capture')
    sha(pin['sha256'])
    return read(Path(pin['path']), cap, {k: pin[k] for k in ('bytes', 'sha256')})


def admit_public_binding(binding, source):
    required = {'schema', 'profile', 'source_manifest_sha256', 'development_exposure',
        'encoder_authority', 'owner_authority', 'observed_files', 'embedding_files',
        'owner_npz', 'kernel_npz', 'kernel_members', 'public_preparation'}
    if (type(binding) is not dict or set(binding) != required
            or binding['schema'] != 'ndu.modal4.public-input-binding.v2' or binding['profile'] != PROFILE):
        raise ValueError('Complete separately published input binding')
    exposure = {'all_16_previously_exposed': True, 'selected_original_ordinals': [2, 3],
        'episodes': list(EPISODES), 'selection_rule': 'next_two_original_ordinals_after_prior_0_1',
        'reward_based_filtering': False, 'not_new_holdout': True,
        'P17_P37_reserved_no_access': True, 'prior_P25_P30_negative_results_retained': True,
        'whole_annotation_CSV_historical_access_not_erased': True}
    if binding['development_exposure'] != exposure:
        raise ValueError('Metadata-only preregistered development selection')
    sha(binding['source_manifest_sha256'])
    a, b = binding['encoder_authority'], binding['owner_authority']
    if (a.get('normal_job') != ENCODER_JOB or a.get('source_commit') != ENCODER_COMMIT
            or a.get('successful_full_archive_previously_verified_by_root') is not True
            or b.get('normal_job') != OWNER_ORIGIN_JOB or b.get('result_sha256') != OWNER_ORIGIN_RESULT_SHA
            or b.get('owner_identity') != BASE_OWNER
            or b.get('successful_full_archive_previously_verified_by_root') is not True):
        raise ValueError('Existing encoder and original23 owner authority')
    if ({k: binding['owner_npz'][k] for k in ('bytes', 'sha256')} != OWNER_NPZ
            or {k: binding['kernel_npz'][k] for k in ('bytes', 'sha256')} != KERNEL_NPZ
            or binding['kernel_members'] != ['kernel_weight', 'kernel_bias']):
        raise ValueError('Exact original owner and two kernel members; no old G/M decoded')
    prep = binding['public_preparation']
    if (type(prep) is not dict or set(prep) != {'record', 'files', 'bytes',
            'new_target_descriptor_payload_reads', 'new_encoder_calls'}
            or prep['files'] != 16 or prep['bytes'] != 144846
            or prep['new_target_descriptor_payload_reads'] != 0 or prep['new_encoder_calls'] != 0):
        raise ValueError('Public-only actual staging; no prior private transfer assumption')
    prep_raw = file_read(prep['record'], 131072)
    receipt = json.loads(prep_raw)
    if (identity(prep_raw) != {'bytes':18238,'sha256':'c12206ba14ec460a0a4a0a4aa1728640e99d1ac77a35aa461d75b191b27c4e02'}
            or receipt['schema'] != 'ndu.mm4.public-input-actual-root-review.v1' or receipt['passed'] is not True
            or receipt['total_bytes'] != 144846 or receipt['fixed_original_ordinals'] != [2,3]
            or any(receipt[k] != 0 for k in ('private_descriptor_reads','private_target_payload_reads','encoder_calls','model_calls','science_START'))):
        raise ValueError('Actual root-verified public-only transfer receipt')
    for i,ordinal in enumerate(ORDINALS):
        for mode in range(4):
            for role,key in (('observed','observed_files'),('embedding','embedding_files')):
                matches=[v for v in receipt['files'] if v['local_row']==i and v['mode']==mode and v['role']==role]
                if len(matches)!=1 or matches[0]['destination_file']!=binding[key][i][mode] or matches[0]['actual_bytes_equal'] is not True:
                    raise ValueError('Every staged destination tied to its full root readback')
    original = {}
    for name, expected, cap in (
            ('OBSERVED_MANIFEST.original.json', OBSERVED_SHA, 16384),
            ('EMBEDDING_MANIFEST.original.json', EMBEDDING_SHA, 131072),
            ('PRIVATE_DESCRIPTOR_ADMISSION.original.json', TARGET_METADATA_SHA, 65536)):
        raw = read(Path(source) / 'bindings' / name, cap)
        if identity(raw)['sha256'] != expected:
            raise ValueError('Exact published metadata bytes')
        original[name] = json.loads(raw)
    observed = original['OBSERVED_MANIFEST.original.json']
    embedded = original['EMBEDDING_MANIFEST.original.json']
    private = original['PRIVATE_DESCRIPTOR_ADMISSION.original.json']
    if (observed['schema'] != 'natural400.fresh-observed-media.v2'
            or embedded['schema'] != 'natural400.prefix-recovered-embeddings.v1'
            or private['schema'] != 'natural400.ranged-target-descriptor-identities.v1'
            or observed['selected_manifest_sha256'] != SELECTED_SHA
            or embedded['selected_manifest_sha256'] != SELECTED_SHA
            or embedded['observed_manifest_sha256'] != OBSERVED_SHA
            or any(len(x['rows']) != 16 for x in (observed, embedded, private))
            or embedded['target_reads'] != 0 or private['private_body_reads'] != 0
            or embedded['source']['normal_job'] != ENCODER_JOB):
        raise ValueError('Original complete16 provenance; exposure remains development')
    if any(type(binding[k]) is not list or len(binding[k]) != 2
           for k in ('observed_files', 'embedding_files')):
        raise ValueError('Exactly two selected original indices in order')
    selected = []
    for i, ordinal in enumerate(ORDINALS):
        o, e, t = (x['rows'][ordinal] for x in (observed, embedded, private))
        if (any(x['ordinal'] != ordinal or x['episode_id'] != EPISODES[i] for x in (o, e, t))
                or o['group_id'] != GROUPS[i] or e['group_id'] != GROUPS[i]
                or t['metadata']['group_id'] != GROUPS[i]
                or len(binding['observed_files'][i]) != 4 or len(binding['embedding_files'][i]) != 4):
            raise ValueError('No target-dependent replacement or ordinal/row-index confusion')
        for m in range(4):
            op, ep = binding['observed_files'][i][m], binding['embedding_files'][i][m]
            if ({k: op[k] for k in ('bytes', 'sha256')} != {k: o['inputs'][m][k] for k in ('bytes', 'sha256')}
                    or {k: ep[k] for k in ('bytes', 'sha256')} != {k: e['modalities'][m]['file'][k] for k in ('bytes', 'sha256')}
                    or e['modalities'][m]['input_sha256'] != op['sha256']):
                raise ValueError('Every public/embedding word remains original')
        if (o['private_target_commitment'] != t['descriptor']['sha256']
                or type(t['descriptor']['bytes']) is not int):
            raise ValueError('Public private-content commitment, without opening any private file')
        selected.append({'observed': o, 'embedded': e, 'target_metadata': t})
    return {'binding': binding, 'selected': tuple(selected), 'public_preparation_raw': prep_raw,
        'original_metadata_SHA': {'observed': OBSERVED_SHA, 'embedding': EMBEDDING_SHA,
                                  'target_metadata': TARGET_METADATA_SHA},
        'new_target_or_descriptor_body_reads': 0, 'new_encoder_calls': 0}


def decode_embedding(raw, item):
    if (type(raw) is not bytes or len(raw) != 6144
            or hashlib.sha256(raw[:3072]).hexdigest() != item['raw_f32_sha256']
            or hashlib.sha256(raw[3072:]).hexdigest() != item['unit_f32_sha256']):
        raise ValueError('Exact original raw/unit F32 pair')
    pair = np.frombuffer(raw, dtype='<f4').reshape(2, 768)
    return {'raw_f32_pair': pair.copy(), 'unit_promoted_f64': owned(pair[1].astype('<f8')),
            'promotion_only': True, 'renormalized': False, 'new_encoder_call': False}


def load_public(admitted, recorder):
    packets = []; embeddings = []; pins = []
    for i, ordinal in enumerate(ORDINALS):
        raws = tuple(recorder.call('mm4.input.public_file_read', cost(), file_read, pin, 65536)
                     for pin in admitted['binding']['observed_files'][i])
        with codec_hooks(recorder):
            packet = recorder.call('mm4.input.packet_admit', cost(), media.admit_packet, raws)
        parts = []
        for m, pin in enumerate(admitted['binding']['embedding_files'][i]):
            raw = recorder.call('mm4.input.public_file_read', cost(), file_read, pin, 65536)
            value = recorder.call('mm4.input.F32_promotion', cost(), decode_embedding, raw,
                                 admitted['selected'][i]['embedded']['modalities'][m])
            pair, unit = value['raw_f32_pair'], value['unit_promoted_f64']
            if (pair.shape != (2, 768) or pair.dtype.str != '<f4' or not np.isfinite(pair).all()
                    or unit.shape != (768,) or unit.dtype.str != '<f8' or not np.isfinite(unit).all()
                    or abs(float(np.sum(unit*unit))-1) > 1e-4):
                raise ValueError('Original finite promoted unit features')
            parts.append(unit)
        packets.append(packet); embeddings.append(owned(np.stack(parts)[None, :, :]))
        pins.append({'ordinal': ordinal, 'episode_id': EPISODES[i], 'group_id': GROUPS[i],
            'observation_identity': packet.identity, 'input_SHA': tuple(hashlib.sha256(x).hexdigest() for x in raws),
            'embedding_files': tuple({k: p[k] for k in ('bytes', 'sha256')}
                                     for p in admitted['binding']['embedding_files'][i])})
    if len({p.identity for p in packets}) != 2:
        raise ValueError('Two distinct visible observations')
    cohort = table._digest({'schema': 'ndu.modal4.actual-public-cohort.v1', 'rows': pins,
        'original_selection': SELECTED_SHA, 'stage': 'previously_exposed_development'})
    public = {'packets': tuple(packets), 'embeddings': tuple(embeddings), 'cohort_identity': cohort}
    recorder.snapshot('mm4.input.complete_public_return', {'public': public, 'rows': tuple(pins),
        'new_target_or_media_selection': False, 'new_encoder': 0,
        'P17_P37_read': False, 'all16_previously_exposed': True})
    return public
