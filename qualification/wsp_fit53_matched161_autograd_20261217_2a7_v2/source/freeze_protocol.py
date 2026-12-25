"""Bind prepared sources, profiles and sanitized evidence before any science."""
from pathlib import Path
import hashlib,json,os

ROOT=Path(__file__).resolve().parents[1]
EXPECTED_SOURCE={'common.py','environment_profile.py','evaluate_a3_after_bp.py','evidence_io.py',
 'fixed_value_core.py','joint_curvature_compiler.py','limits.py','original.py','prepare_inputs.py',
 'qualify_datafree.py','reach_constraints.py','replay.py','rigorous_tanh.py','run_once.py',
 'supervise_once.py','tensor_io.py','train_autograd.py','train_io.py','verify_endpoint.py','freeze_protocol.py'}
THREAD_KEYS=('OPENBLAS_NUM_THREADS','OMP_NUM_THREADS','MKL_NUM_THREADS','NUMEXPR_NUM_THREADS','VECLIB_MAXIMUM_THREADS','BLIS_NUM_THREADS')
MODELS={'parent':'f4ffb8bb33d261299accdef21610ab4b09f7e090848664e719a0dc91cad83bfa',
 'robust_f32':'4fb6dc02dfd1ed5f6c7622efbe61d0d7650dd195fa3d0a356a12c482eb14e429',
 'directA3_eval_only':'932b1783c795956621097a09a788be905522062d5b2371586381810e034eeac2'}
WORLD_SHA='13cb6f9a455661c67adcd127704839fbceaf8fc98cb1dcce8b0e0775f0fd4c7b'
H_SHA='87b0998485a4c0063231378486fbca93a20da5f4db58a1b1ebb821c8255307be'
def sha(raw):return hashlib.sha256(raw).hexdigest()
def save(path,obj):
    raw=json.dumps(obj,sort_keys=True,indent=2,allow_nan=False).encode()+b'\n'
    with path.open('xb') as f:f.write(raw);f.flush();os.fsync(f.fileno())
    return sha(raw)

def main():
    if any((ROOT/name).exists() for name in ('output','SCIENTIFIC_CLAIM.json','LAUNCH_INTENT.json','PROTOCOL_FROZEN.json','SOURCE_MANIFEST.json')):raise ValueError('already reserved or frozen')
    draft=json.loads((ROOT/'PROTOCOL_DRAFT.json').read_bytes())
    if draft['status']!='DRAFT_NOT_FROZEN_NO_SCIENCE' or draft['execution_root']!=str(ROOT):raise ValueError('prefreeze design root/status')
    sources={p.name:p.read_bytes() for p in sorted((ROOT/'source').glob('*.py'))}
    if set(sources)!=EXPECTED_SOURCE:raise ValueError('complete source set')
    pins={'source/'+name:sha(raw) for name,raw in sources.items()}
    names=['WORLD_SCOPE.json','SANITIZED_WORLD_INDEX.json','INPUT_MANIFEST.json','PROTOCOL_DRAFT.json',
        'REUSED_SOURCE_PROVENANCE.json','DESIGN_AND_BOUNDARIES_ZH.md','RESOURCE_DECISION.json',
        'NUMERIC_PROFILE_FROZEN.json','CONTROL_QUALIFICATION.json','TORCH_CONTROL_QUALIFICATION.json',
        'PREFREEZE_RECOVERY_AND_A3_REVISION.json']
    # Check all required bytes before the first exclusive freeze-file write.
    declarations={name:(ROOT/name).read_bytes() for name in names}
    profile=json.loads(declarations['NUMERIC_PROFILE_FROZEN.json'])
    if set(profile)!={'actor','trainer'}:raise ValueError('separate Actor/trainer profile')
    for role in ('actor','trainer'):
        q=profile[role]
        if q['numpy']!='2.3.5' or q['scipy']!='1.17.0' or q['fegetround']!=0 or q['float_mant_dig']!=53:raise ValueError('numerical prerequisites '+role)
    t=profile['trainer']['torch']
    if (t['version'],t['threads'],t['interop_threads'],t['default_dtype'],t['deterministic_algorithms'])!=('2.9.1+cpu',1,1,'torch.float64',True):raise ValueError('Torch prerequisites')
    if profile['actor']['python_invocation']!=profile['trainer']['python_invocation']:raise ValueError('same target interpreter')
    for name,want in [('CONTROL_QUALIFICATION.json',False),('TORCH_CONTROL_QUALIFICATION.json',True)]:
        q=json.loads(declarations[name])
        if q['status']!='PASS' or q['with_torch']!=want or q['source_pins']!=pins or not all(x['pass'] for x in q['checks']):raise ValueError('current complete source qualification '+name)
        if want and q['trainer_profile']!=profile['trainer']:raise ValueError('qualified trainer profile')
    scope=json.loads(declarations['WORLD_SCOPE.json'])
    if sha(declarations['WORLD_SCOPE.json'])!=WORLD_SHA or len(scope['worlds'])!=161 or sum(r['states'] for r in scope['worlds'])!=71433:raise ValueError('original complete161 scope')
    manifest=json.loads(declarations['INPUT_MANIFEST.json']);seen=set()
    if len(manifest['files'])!=501:raise ValueError('501 sanitized/eval-only input files')
    for row in manifest['files']:
        rel=Path(row['path']);path=ROOT/rel
        if rel.is_absolute() or '..' in rel.parts or str(rel) in seen or not path.resolve().is_relative_to(ROOT):raise ValueError('unique bounded input path')
        seen.add(str(rel));b=path.read_bytes()
        if (len(b),sha(b))!=(row['bytes'],row['sha256']):raise ValueError('input pin '+str(rel))
    for name,rel in [('parent','inputs/models/parent.safetensors'),('robust_f32','inputs/models/robust_f32.safetensors'),('directA3_eval_only','inputs/eval_only/directA3.safetensors')]:
        raw=(ROOT/rel).read_bytes()
        if len(raw)!=17592 or sha(raw)!=MODELS[name]:raise ValueError('complete fixed model '+name)
    if sha((ROOT/'inputs/FIXED_HIDDEN49.private.npz').read_bytes())!=H_SHA:raise ValueError('source H49 words')
    source_manifest={'schema':'matched161-source-manifest-v2','files':[{'path':'source/'+name,'bytes':len(raw),'sha256':sha(raw)} for name,raw in sources.items()]}
    source_manifest_sha=save(ROOT/'SOURCE_MANIFEST.json',source_manifest)
    p=dict(draft);p.update({'status':'FROZEN_BEFORE_MATCHED161_SCIENCE','source_pins':pins,
        'declaration_pins':{name:sha(raw) for name,raw in declarations.items()},
        'source_manifest_sha256':source_manifest_sha,'input_manifest_sha256':sha(declarations['INPUT_MANIFEST.json']),
        'model_sha256':MODELS,'fixed_hidden49_sha256':H_SHA,'world_scope_sha256':WORLD_SHA,
        'python_executable':profile['actor']['python_invocation'],'thread_keys':list(THREAD_KEYS)})
    p['declaration_pins']['SOURCE_MANIFEST.json']=source_manifest_sha
    pin=save(ROOT/'PROTOCOL_FROZEN.json',p)
    print(json.dumps({'status':p['status'],'protocol_sha256':pin,'source_files':len(sources),'input_files':len(seen),
        'Actor_calls':0,'training_calls':0,'new_worlds':0,'new_entropy':0},sort_keys=True),flush=True)

if __name__=='__main__':main()
