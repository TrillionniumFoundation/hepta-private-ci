"""Coordinate-versioned complete state; the external anchor is not self-issued authority."""
import copy
import hashlib
import io
import json
from pathlib import Path
import sys
import numpy as np

HERE=Path(__file__).resolve().parent.parent
sys.path.insert(0,str(HERE/'cold_dynamics'))
from codec import ROOT,array_record,canonical,components as original_components,digest,environment,required,sha,write

SCHEMA='hepta.coordinate-dynamics-capsule.v1'


def components(contract):
    result=original_components(contract)
    result['coordinates']=digest({'identity':contract['coordinate_identity'],'models':[
        {n:m[n] for n in ('id','populations','coordinate_stage','fixed_geometry_sha256')} for m in contract['models']]})
    return result


def save(folder,contract,arrays):
    folder=Path(folder);folder.mkdir(parents=True,exist_ok=False);contract=copy.deepcopy(contract)
    for model in contract['models']:
        prefix=model['id']+'__';model['arrays']={n[len(prefix):]:array_record(v) for n,v in arrays.items() if n.startswith(prefix)}
    contract['schema']=SCHEMA;write(folder/'CONTRACT.json',contract)
    buffer=io.BytesIO();np.savez_compressed(buffer,**arrays);payload=buffer.getvalue()
    if (folder/'arrays.npz').write_bytes(payload)!=len(payload):raise OSError('incomplete_capsule_write')
    write(folder/'MANIFEST.json',{'CONTRACT.json':sha(folder/'CONTRACT.json'),
        'arrays.npz':hashlib.sha256(payload).hexdigest()})
    return {'schema':SCHEMA,'manifest_sha256':sha(folder/'MANIFEST.json'),'components':components(contract),
        'model_ids':[m['id'] for m in contract['models']],'restoration_authority':'restricted development continuation only',
        'adoption_status':'HOLD','task_utility_qualification_transferred':False}


def load(folder,anchor_path,anchor_sha):
    folder=Path(folder)
    if sha(anchor_path)!=anchor_sha:raise ValueError('external_anchor_identity')
    anchor=json.loads(Path(anchor_path).read_text())
    if anchor.get('schema')!=SCHEMA:raise ValueError('coordinate_anchor_schema')
    manifest=json.loads((folder/'MANIFEST.json').read_text())
    if set(manifest)!={'CONTRACT.json','arrays.npz'} or any(sha(folder/n)!=s for n,s in manifest.items()):
        raise ValueError('capsule_file_integrity')
    contract=json.loads((folder/'CONTRACT.json').read_text())
    if contract.get('schema')!=SCHEMA:raise ValueError('coordinate_capsule_schema')
    arrays=dict(np.load(io.BytesIO((folder/'arrays.npz').read_bytes()),allow_pickle=False));expected=set()
    for model in contract['models']:
        if not required(model).issubset(model['arrays']):raise ValueError('missing_required_state_or_parameter')
        for name,record in model['arrays'].items():
            key=model['id']+'__'+name;expected.add(key)
            if key not in arrays or array_record(arrays[key])!=record:raise ValueError('array_shape_dtype_or_bytes')
            if arrays[key].dtype.kind=='f' and not np.isfinite(arrays[key]).all():raise ValueError('nonfinite_capsule_array')
    if set(arrays)!=expected:raise ValueError('unexpected_or_missing_array')
    observed=components(contract)
    if set(observed)!=set(anchor['components']):raise ValueError('complete_coordinate_anchor_required')
    for name,value in anchor['components'].items():
        if observed[name]!=value:raise ValueError('qualification_identity_changed:'+name)
    if sha(folder/'MANIFEST.json')!=anchor['manifest_sha256']:raise ValueError('checkpoint_identity_changed')
    if environment()!=contract['environment']:raise ValueError('runtime_environment_changed')
    if [m['id'] for m in contract['models']]!=anchor['model_ids']:raise ValueError('candidate_roster_changed')
    for name,value in contract['source_sha256'].items():
        path=(ROOT/name).resolve()
        if not path.is_relative_to(ROOT) or sha(path)!=value:raise ValueError('executed_source_changed:'+name)
    for m in contract['models']:
        if m['phase']!='after_full_step' or m['dt'] not in (.025,.0125) or m['input_factor']!=round(.025/m['dt']):
            raise ValueError('unsupported_clock_or_partial_stage')
        if m['tick']%m['input_factor'] or m['tick']*m['dt']!=contract['checkpoint_seconds']:raise ValueError('checkpoint_clock_boundary')
        if (m['coordinate_stage'],m['populations']) not in (('base',8),('split',9),('merged',8)):
            raise ValueError('coordinate_population_identity')
    return contract,arrays,anchor
