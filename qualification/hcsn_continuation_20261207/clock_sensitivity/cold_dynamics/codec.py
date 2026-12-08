"""Versioned non-pickle state capsules with an external admission anchor."""
import hashlib
import io
import json
import os
from pathlib import Path
import platform
import sys
import numpy as np

SCHEMA='hepta.learned-dynamics-capsule.v1'
ROOT=Path(__file__).resolve().parents[4]
HERE=Path(__file__).resolve().parent.parent


def canonical(value):return json.dumps(value,sort_keys=True,separators=(',',':'),allow_nan=False)
def digest(value):return hashlib.sha256(canonical(value).encode()).hexdigest()
def sha(path):return hashlib.sha256(Path(path).read_bytes()).hexdigest()
def write(path,value):Path(path).write_text(canonical(value)+'\n')


def environment():
    core=[Path(m.__file__) for n,m in sys.modules.items() if n.endswith('._multiarray_umath')
        and getattr(m,'__file__','').endswith(('.so','.pyd'))]
    if len(core)!=1:raise ValueError('unique numerical core binary required')
    return {'python':platform.python_version(),'numpy':np.__version__,'machine':platform.machine(),
        'python_binary_sha256':sha(sys.executable),'numpy_core_binary_sha256':sha(core[0]),
        'numpy_build':getattr(np.__config__,'CONFIG',None),'byteorder':sys.byteorder,'float64_epsilon':float(np.finfo(float).eps),
        'threads':{n:os.environ.get(n) for n in ('OPENBLAS_NUM_THREADS','OMP_NUM_THREADS','MKL_NUM_THREADS','NUMEXPR_NUM_THREADS')}}


def array_record(value):
    a=np.asarray(value)
    if a.dtype.hasobject:raise ValueError('object array forbidden')
    return {'shape':list(a.shape),'dtype':a.dtype.str,'sha256':hashlib.sha256(a.tobytes(order='C')).hexdigest()}


def components(contract):
    result={name:digest(contract[name]) for name in ('source_sha256','target_identity','environment','qualification','prior')}
    groups={name:{} for name in ('clock','normalizer','readout','geometry','parameters','prior_metric','state')}
    for model in contract['models']:
        key=model['id'];groups['clock'][key]={n:model[n] for n in ('dt','tick','input_factor','phase','backend','state_size','tracks')}
        for name,record in model['arrays'].items():
            group='prior_metric' if name=='head.metric' else ('state' if name.startswith(('fast.','eligibility.','slow.')) else (
                'normalizer' if name in ('head.scale','head.output_scale','memory.center','memory.scale') else (
                'readout' if name in ('head.weights','memory.weights') else (
                'geometry' if name.startswith(('geo.','model.','clock.')) else 'parameters'))))
            groups[group][key+'__'+name]=record
    result.update({name:digest(value) for name,value in groups.items()});return result


def save(folder,contract,arrays):
    folder=Path(folder);folder.mkdir(parents=True,exist_ok=False)
    for model in contract['models']:
        prefix=model['id']+'__';model['arrays']={n[len(prefix):]:array_record(v) for n,v in arrays.items() if n.startswith(prefix)}
    contract['schema']=SCHEMA;write(folder/'CONTRACT.json',contract)
    np.savez_compressed(folder/'arrays.npz',**arrays)
    write(folder/'MANIFEST.json',{n:sha(folder/n) for n in ('CONTRACT.json','arrays.npz')})
    return {'schema':SCHEMA,'manifest_sha256':sha(folder/'MANIFEST.json'),'components':components(contract),
        'model_ids':[m['id'] for m in contract['models']],'restoration_authority':'research continuation only',
        'adoption_status':'HOLD','utility_status_inherited_without_promotion':True}


def required(model):
    names={'params.input','params.bias','params.recurrent','params.base_recurrent','params.basis','params.eta',
        'model.features','physics.constants','head.weights','head.scale','head.output_scale','head.metric',
        'memory.weights','memory.center','memory.scale','slow.value','slow.total','slow.duration','slow.previous','slow.age'}
    for track in model['tracks']:names.update(('fast.'+track,'eligibility.'+track))
    if model['backend'] in ('tanh','ordinary_linear'):
        names.update(('model.gain','model.threshold','clock.half_alpha','clock.alpha'))
    else:names.update(('geo.dx','geo.force','geo.reset'))
    return names


def load(folder,anchor_path,anchor_sha):
    folder=Path(folder)
    if sha(anchor_path)!=anchor_sha:raise ValueError('external_anchor_identity')
    anchor=json.loads(Path(anchor_path).read_text());manifest=json.loads((folder/'MANIFEST.json').read_text())
    if set(manifest)!={'CONTRACT.json','arrays.npz'} or any(sha(folder/n)!=s for n,s in manifest.items()):
        raise ValueError('capsule_file_integrity')
    contract=json.loads((folder/'CONTRACT.json').read_text())
    if contract.get('schema')!=SCHEMA:raise ValueError('capsule_schema')
    arrays=dict(np.load(io.BytesIO((folder/'arrays.npz').read_bytes()),allow_pickle=False))
    expected=set()
    for model in contract['models']:
        if not required(model).issubset(model['arrays']):raise ValueError('missing_required_state_or_parameter')
        for name,record in model['arrays'].items():
            key=model['id']+'__'+name;expected.add(key)
            if key not in arrays or array_record(arrays[key])!=record:raise ValueError('array_shape_dtype_or_bytes')
            if arrays[key].dtype.kind=='f' and not np.isfinite(arrays[key]).all():raise ValueError('nonfinite_capsule_array')
    if set(arrays)!=expected:raise ValueError('unexpected_or_missing_array')
    observed=components(contract)
    for name,expected_digest in anchor['components'].items():
        if observed.get(name)!=expected_digest:raise ValueError('qualification_identity_changed:'+name)
    if sha(folder/'MANIFEST.json')!=anchor['manifest_sha256']:raise ValueError('checkpoint_identity_changed')
    if environment()!=contract['environment']:raise ValueError('runtime_environment_changed')
    if [m['id'] for m in contract['models']]!=anchor['model_ids']:raise ValueError('candidate_roster_changed')
    for name,expected_digest in contract['source_sha256'].items():
        path=(ROOT/name).resolve()
        if not path.is_relative_to(ROOT) or sha(path)!=expected_digest:raise ValueError('executed_source_changed:'+name)
    for model in contract['models']:
        if model['phase']!='after_full_step' or model['dt'] not in (.025,.0125) or model['input_factor']!=round(.025/model['dt']):
            raise ValueError('unsupported_clock_or_partial_stage')
        if model['tick']%model['input_factor'] or model['tick']*model['dt']!=contract['checkpoint_seconds']:raise ValueError('checkpoint_clock_boundary')
    return contract,arrays,anchor
