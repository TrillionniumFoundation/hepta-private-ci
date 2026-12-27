"""Bound existing public words only; targets are opened by a later separate gate."""
import hashlib,io,json,struct,zipfile
from pathlib import Path
import numpy as np
from actor72_io import read,identity
from natural400_common import owned
import natural400_media as media
from tb2_contract import (PROFILE,ORDINALS,EPISODES,GROUPS,EXCLUDED_OBSERVATIONS,
 OBSERVED_SHA,EMBEDDING_SHA,SELECTED_SHA,ENCODER_JOB,ENCODER_COMMIT,OWNER_NPZ,
 OWNER_ORIGIN_JOB,OWNER_ORIGIN_RESULT_SHA,KERNEL_NPZ)

def _sha(s):
    if type(s) is not str or len(s)!=64 or any(c not in '0123456789abcdef' for c in s):
        raise ValueError('Complete exact byte identity')
    return s

def _file(pin,cap):
    if type(pin) is not dict or set(pin)!={'path','bytes','sha256'}:
        raise TypeError('Complete regular-file binding, never a live Path argument')
    if type(pin['path']) is not str or not Path(pin['path']).is_absolute():
        raise ValueError('Explicit staged absolute path')
    _sha(pin['sha256'])
    return read(Path(pin['path']),cap,{k:pin[k] for k in ('bytes','sha256')})

def admit_binding(binding,source):
    required={'schema','profile','source_manifest_sha256','development_exposure',
      'encoder_authority','owner_authority','observed_files','embedding_files',
      'owner_npz','kernel_npz','kernel_members','target_rows','operator_preparation'}
    if type(binding) is not dict or set(binding)!=required:
        raise ValueError('Complete new input binding; no generated defaults')
    if (binding['schema']!='ndu.text-block.input-binding.v2' or binding['profile']!=PROFILE
        or binding['development_exposure']!={'all_16_previously_exposed':True,
            'selected_original_ordinals':[0,1],'not_new_holdout':True,'reward_based_filtering':False}):
        raise ValueError('Fixed original-order development cohort')
    _sha(binding['source_manifest_sha256'])
    prep=binding['operator_preparation']
    if (type(prep) is not dict or set(prep)!={'scope','record','target_descriptor_reads','target_payload_reads','target_values_used_for_selection'}
        or prep['scope']!='outside_scientific_target_gate'
        or prep['target_values_used_for_selection'] is not False
        or type(prep['target_descriptor_reads']) is not int or prep['target_descriptor_reads']<2
        or type(prep['target_payload_reads']) is not int or prep['target_payload_reads']<8
        or type(prep['record']) is not dict or set(prep['record'])!={'path','bytes','sha256'}):
        raise ValueError('Pre-staging target I/O is disclosed separately, never called project-wide zero reads')
    _sha(prep['record']['sha256'])
    a=binding['encoder_authority'];b=binding['owner_authority']
    if (a.get('normal_job')!=ENCODER_JOB or a.get('source_commit')!=ENCODER_COMMIT
        or a.get('successful_full_archive_previously_verified_by_root') is not True
        or b.get('normal_job')!=OWNER_ORIGIN_JOB or b.get('result_sha256')!=OWNER_ORIGIN_RESULT_SHA
        or b.get('successful_full_archive_previously_verified_by_root') is not True):
        raise ValueError('Explicit inherited root authority, not a newly replayed encoder/owner')
    if {k:binding['owner_npz'][k] for k in ('bytes','sha256')}!=OWNER_NPZ:
        raise ValueError('One fixed actual shared-head owner, never the old17-word-block export')
    if ({k:binding['kernel_npz'][k] for k in ('bytes','sha256')}!=KERNEL_NPZ
        or binding['kernel_members']!=['kernel_weight','kernel_bias']):
        raise ValueError('Only the two original kernel members; no old G/M or cohort words decoded')
    observed_raw=read(Path(source)/'bindings/OBSERVED_MANIFEST.original.json',16384)
    embedded_raw=read(Path(source)/'bindings/EMBEDDING_MANIFEST.original.json',131072)
    if identity(observed_raw)['sha256']!=OBSERVED_SHA or identity(embedded_raw)['sha256']!=EMBEDDING_SHA:
        raise ValueError('Exact original public manifests')
    observed,embedded=json.loads(observed_raw),json.loads(embedded_raw)
    target_metadata_raw=read(Path(source)/'bindings/PRIVATE_DESCRIPTOR_ADMISSION.original.json',65536)
    if identity(target_metadata_raw)!={'bytes':38663,
            'sha256':'62fcc374a40d8be76146c2f297901d982f7f66e6b09ca3ab9607a4b71014f00c'}:
        raise ValueError('Original successful GenV3 public target identity metadata')
    target_metadata=json.loads(target_metadata_raw)
    if (target_metadata.get('schema')!='natural400.ranged-target-descriptor-identities.v1'
        or target_metadata.get('private_body_reads')!=0 or len(target_metadata['rows'])!=16):
        raise ValueError('Public commitments only, not private target bodies')
    if (observed['schema']!='natural400.fresh-observed-media.v2'
        or embedded['schema']!='natural400.prefix-recovered-embeddings.v1'
        or observed['selected_manifest_sha256']!=SELECTED_SHA
        or embedded['selected_manifest_sha256']!=SELECTED_SHA
        or embedded['observed_manifest_sha256']!=OBSERVED_SHA or len(observed['rows'])!=16
        or len(embedded['rows'])!=16 or embedded['target_reads']!=0
        or embedded['source']['normal_job']!=ENCODER_JOB):
        raise ValueError('Published complete16 original input provenance')
    if (len(binding['observed_files'])!=2 or len(binding['embedding_files'])!=2
        or len(binding['target_rows'])!=2):
        raise ValueError('Exactly the fixed two original ordinals')
    for i in ORDINALS:
        o,e=observed['rows'][i],embedded['rows'][i]
        if (o['ordinal']!=i or e['ordinal']!=i or o['episode_id']!=EPISODES[i]
            or e['episode_id']!=EPISODES[i] or o['group_id']!=GROUPS[i] or e['group_id']!=GROUPS[i]
            or len(binding['observed_files'][i])!=4 or len(binding['embedding_files'][i])!=4):
            raise ValueError('No reordered or quality-selected cohort')
        for m in range(4):
            op,ep=binding['observed_files'][i][m],binding['embedding_files'][i][m]
            if ({k:op[k] for k in ('bytes','sha256')}!={k:o['inputs'][m][k] for k in ('bytes','sha256')}
                or {k:ep[k] for k in ('bytes','sha256')}!={k:e['modalities'][m]['file'][k] for k in ('bytes','sha256')}
                or e['modalities'][m]['input_sha256']!=op['sha256']):
                raise ValueError('Every input and F32 pair is original byte-for-byte')
        tr=binding['target_rows'][i]
        expected=target_metadata['rows'][i]
        if (type(tr) is not dict or set(tr)!={'descriptor','files_root'}
            or tr['descriptor']['sha256']!=o['private_target_commitment']
            or {k:tr['descriptor'][k] for k in ('bytes','sha256')}!=
               {k:expected['descriptor'][k] for k in ('bytes','sha256')}
            or expected['ordinal']!=i or expected['episode_id']!=EPISODES[i]
            or expected['metadata']['group_id']!=GROUPS[i]
            or type(tr['files_root']) is not str or not Path(tr['files_root']).is_absolute()):
            raise ValueError('Original committed target descriptor; no target body opened here')
    return {'observed':observed,'embedded':embedded,'binding':binding,
        'target_metadata':target_metadata['rows'][:2],
        'target_bodies_opened':0,'new_encoder_calls':0,'target_descriptor_bodies_opened':0,
        'authority_scope':'Original complete producers were verified by root; selected bytes are rechecked here'}

def _decode_embedding(raw,item):
    if (type(raw) is not bytes or len(raw)!=6144
        or hashlib.sha256(raw[:3072]).hexdigest()!=item['raw_f32_sha256']
        or hashlib.sha256(raw[3072:]).hexdigest()!=item['unit_f32_sha256']):
        raise ValueError('Exact original raw/unit F32 pair')
    pair=np.frombuffer(raw,dtype='<f4').reshape(2,768)
    result=owned(pair[1].astype('<f8'))
    return {'raw_f32_pair':pair.copy(),'unit_promoted_f64':result,
        'promotion_only':True,'renormalized':False,'encoder_reexecuted':False}

def load_public(admitted,meter):
    packets=[];vectors=[];pins=[]
    for i in ORDINALS:
        raws=tuple(meter.call('public_file_read',_file,p,65536) for p in admitted['binding']['observed_files'][i])
        packet=meter.call('input_packet_admit',media.admit_packet,raws)
        if packet.identity in EXCLUDED_OBSERVATIONS:
            raise ValueError('Old exact Stop-ceiling observation cannot enter continuation study')
        parts=[]
        for m,p in enumerate(admitted['binding']['embedding_files'][i]):
            raw=meter.call('public_file_read',_file,p,65536)
            value=meter.call('embedding_word_conversion',_decode_embedding,raw,admitted['embedded']['rows'][i]['modalities'][m])
            pair,unit=value['raw_f32_pair'],value['unit_promoted_f64']
            if (pair.shape!=(2,768) or pair.dtype.str!='<f4' or not np.isfinite(pair).all()
                or unit.shape!=(768,) or unit.dtype.str!='<f8' or not np.isfinite(unit).all()
                or abs(float(np.sum(unit*unit))-1)>1e-4):
                raise ValueError('Original finite promoted unit features')
            parts.append(unit)
        packets.append(packet);vectors.append(owned(np.stack(parts)[None,:,:]))
        pins.append({'ordinal':i,'episode_id':EPISODES[i],'group_id':GROUPS[i],
            'observation_identity':packet.identity,'input_sha256':tuple(hashlib.sha256(v).hexdigest() for v in raws)})
    if len({p.identity for p in packets})!=2: raise ValueError('Two distinct visible observations')
    return {'packets':tuple(packets),'embedding':tuple(vectors),'rows':tuple(pins),
        'all_16_exposed_development':True,'new_target_body_reads':0,'new_encoder_calls':0}
