"""Freeze text/AST only; never import a candidate module."""
import ast
import difflib
import hashlib
import json
from pathlib import Path

BASE=Path(__file__).resolve().parent
ROOT=BASE/'source_v3';OLD=BASE/'source_v2';META=BASE/'final_metadata_v3'
canonical=lambda v:(json.dumps(v,sort_keys=True,separators=(',',':'),allow_nan=False)+'\n').encode()
sha=lambda b:hashlib.sha256(b).hexdigest()
desc=lambda p:{'path':str(p),'bytes':len(p.read_bytes()),'sha256':sha(p.read_bytes())}
def save(p,raw):
    p.parent.mkdir(parents=True,exist_ok=True)
    with p.open('xb') as f:f.write(raw)
    assert p.read_bytes()==raw
def val(n):
    if isinstance(n,ast.Dict):return {val(k):val(v) for k,v in zip(n.keys,n.values)}
    if isinstance(n,ast.List):return [val(v) for v in n.elts]
    if isinstance(n,ast.Tuple):return tuple(val(v) for v in n.elts)
    if isinstance(n,ast.BinOp) and isinstance(n.op,(ast.Add,ast.Mult)):
        a,b=val(n.left),val(n.right)
        return a+b if isinstance(n.op,ast.Add) else a*b
    return ast.literal_eval(n)
def assignment(p,name):
    found=[n.value for n in ast.parse(p.read_bytes()).body if isinstance(n,ast.Assign)
           and any(isinstance(t,ast.Name) and t.id==name for t in n.targets)]
    assert len(found)==1
    return val(found[0])
checks=[]
def check(name,ok):
    checks.append({'name':name,'passed':bool(ok)})
    assert ok,name
def relocate(x):
    if isinstance(x,str):
        return x.replace('ndu-colab-encoder-execution-29c21622-v1','ndu-colab-encoder-execution-29c21622-v3').replace('private-owned-gpu-encoder-29c21622-v1','private-owned-gpu-encoder-29c21622-v3').replace('source_v2','source_v3').replace('first_pure10_v1','first_pure13_v3')
    if isinstance(x,list):return [relocate(v) for v in x]
    if isinstance(x,dict):return {k:relocate(v) for k,v in x.items()}
    return x

check('frozen_V2_manifest_exact',sha((OLD/'SOURCE_MANIFEST.json').read_bytes())=='9523c767d9f458395a95c593a81cc69bd346f501339bc3d55ff52b7cffdfd832')
for row in json.loads((OLD/'SOURCE_MANIFEST.json').read_bytes())['files']:
    raw=(OLD/row['name']).read_bytes()
    check('V2_unchanged:'+row['name'],len(raw)==row['bytes'] and sha(raw)==row['sha256'])
paths=sorted(p for p in ROOT.rglob('*') if p.is_file())
check('40_nonempty_source_members',len(paths)==40 and all(p.stat().st_size>0 for p in paths))
python=[]
for p in paths:
    if p.suffix=='.py':
        ast.parse(p.read_bytes(),filename=str(p));compile(p.read_bytes(),str(p),'exec');python.append(desc(p))
check('27_Python_AST_only',len(python)==27)
protocol=ROOT/'adapter_overlay/colab_private_owned_gpu.py'
prep=assignment(protocol,'PREPARATION_CONTRACT');resources=assignment(protocol,'GPU_RESOURCE_CONTRACT')
process=assignment(protocol,'PROCESS_PROFILE');recipe=assignment(protocol,'PREPARATION_RECIPE')
observer=assignment(ROOT/'owned_gpu_cli.py','LOCAL_OBSERVER_BUDGETS')
sources=json.loads((ROOT/'SCIENCE_SOURCES_MANIFEST.json').read_bytes())
origin_python=json.loads((BASE/'provenance/GPU_ENVIRONMENT.original.json').read_bytes())['python']
expected_python={'executable':origin_python['executable'],**origin_python['resolved_binary'],'version':'3.13.18'}
check('raw_alias_and_resolved_binary_origin_bound',prep['python_identity']==expected_python)
check('probe_interpreter_exact_same',assignment(ROOT/'environment_probe.py','PYTHON_IDENTITY')==expected_python)
check('embedded_preparer_original',assignment(protocol,'PREPARATION_SOURCE').encode()==(ROOT/'protocol/gpu_prepare.py').read_bytes())
check('embedded_preparer_sha',prep['source']=={k:desc(ROOT/'protocol/gpu_prepare.py')[k] for k in ('bytes','sha256')})
for name,row in sources.items():check('science_pin:'+name,row=={k:desc(ROOT/'science'/name)[k] for k in ('bytes','sha256')})
for name,v in [('GPU_RESOURCE_CONTRACT',resources),('PROCESS_PROFILE',process),('PREPARATION_RECIPE',recipe)]:
    check('unchanged_cloud_contract:'+name,v==assignment(OLD/'adapter_overlay/colab_private_owned_gpu.py',name))
for k in ('execute','collect'):
    check(k+'_local_budget_with_reserves',sum(observer[k]['requested_call_timeouts'])+45<=observer[k]['work_seconds']<observer[k]['normal_seconds'])
    check(k+'_normal_final_reserve',observer[k]['normal_seconds']-observer[k]['work_seconds']==60)
old_map=(OLD/'ORIGINAL_RELEASE_MAP.json').read_bytes()
check('original_map_whole_unchanged',(ROOT/'ORIGINAL_RELEASE_MAP.json').read_bytes()==old_map)
maps=json.loads((ROOT/'NEW_RELEASE_MAP.json').read_bytes());previous=json.loads(old_map)
for key,row in previous['original_routing']['job_registry']['releases'].items():
    check('old_registered_release_preserved:'+key,maps['original_routing']['job_registry']['releases'][key]==row)
install=json.loads((ROOT/'INSTALL_PLAN.json').read_bytes())
check('new_release_label_v3',maps['original_routing']['job_registry']['current']=='private-owned-gpu-encoder-29c21622-v3')
check('no_profile_or_ledger_mutation',install['profile_or_ledger_changes'] is False)
for name,pin in install['changed_files'].items():
    p=ROOT/name if name=='owned_gpu_cli.py' else ROOT/'adapter_overlay'/name
    check('new_release_whole_pin:'+name,sha(p.read_bytes())==pin)
records=[{'name':str(p.relative_to(ROOT)),'bytes':len(p.read_bytes()),'sha256':sha(p.read_bytes())} for p in paths]
manifest={'schema':'ndu.gpu-encoder-source.v3','candidate_imported':False,'science_executed':False,'files':records}
mf_raw=canonical(manifest);mf_sha=sha(mf_raw)
save(ROOT/'SOURCE_MANIFEST.json',mf_raw)
metadata={p.name:relocate(json.loads(p.read_bytes())) for p in (BASE/'final_metadata_v2').glob('*.json')}
for name,obj in metadata.items():
    if 'source_manifest_sha256' in obj:obj['source_manifest_sha256']=mf_sha
    if 'encoder_source_manifest_sha256' in obj:obj['encoder_source_manifest_sha256']=mf_sha
    if name.startswith('NORMAL_'):obj['idempotency_key']=obj['idempotency_key'].removesuffix('-v1')+'-v3'
metadata['NORMAL_EXECUTE.template.json']['timeout_seconds']=observer['execute']['normal_seconds']
metadata['NORMAL_COLLECT.template.json']['timeout_seconds']=observer['collect']['normal_seconds']
pure=metadata.pop('NORMAL_PURE10.template.json');pure['idempotency_key']=pure['idempotency_key'].replace('pure10','pure13')
pure['args']=[a.replace('pure10','pure13') if isinstance(a,str) else a for a in pure['args']]
metadata['NORMAL_PURE13.template.json']=pure
probe=metadata['ENVIRONMENT_QUALIFICATION_CONTRACT.json']
probe['source']={'name':'source/environment_probe.py',**{k:desc(ROOT/'environment_probe.py')[k] for k in ('bytes','sha256')}}
probe['raw_and_resolved_interpreter_identity']=expected_python
probe['unknown_is_actual_same_session_ACTIVE_gate']=True
env_submit=metadata['NORMAL_ENV_SUBMIT.template.json']
env_submit['args']=[a.replace('ndu-prospective-gpu-environment-lock-29c21622-v1','ndu-prospective-gpu-environment-lock-29c21622-v3') if isinstance(a,str) else a for a in env_submit['args']]
lock=metadata['ENCODER_LOCK.template.json']
lock.update(preparation_contract=prep,science_sources=sources,resource_contract=resources,
            process_profile=process,local_observer_budgets=observer,preparation_plan_identity=None)
lock['preprocessing_source_pins']={k:sources[k] for k in lock['preprocessing_source_pins']}
lock['raw_and_resolved_python_requirement']=expected_python
api=metadata['ACTUAL_ADMISSION_BINDING.template.json']
api.update(science_sources=sources,resource_contract=resources,process_profile=process,
           preparation_recipe_sha256=prep['recipe_sha256'],code_sha256=assignment(protocol,'SCIENCE_SOURCE_SHA256'))
api['reader_sources']={k:sources[k] for k in ('gpu_io.py','gpu_returns.py')}
approval=metadata['INSTALL_APPROVAL.template.json']
approval.update(install_plan_sha256=sha((ROOT/'INSTALL_PLAN.json').read_bytes()),new_map_sha256=install['new_map_sha256'])
env_schema=metadata['ENVIRONMENT_ACTUAL_SCHEMA.json']
env_schema['python_identity']='Actual unmodified executable alias plus resolved path/bytes/SHA/version; both match the reviewed requirement. No GPU path resolution on ROG.'
plan=metadata['EXECUTION_PLAN.json'];plan['local_observer_budgets']=observer
plan['pure_qualification']={'cases':13,'prior_10_actual_runs':0,'new_directory_fault_cases':2,'new_python_identity_case':1,'actual_run':None}
plan['directory_sync_semantics']='Root+ancestor sync once; every new directory and parent; every file fsync+readback+parent sync before ACK. Actual normal/PROCESS success mandatory; a marker alone is insufficient.'
plan['ordered_gates']=[x.replace('pure10','pure13') for x in plan['ordered_gates']]
metadata['LOCAL_OBSERVER_BUDGETS.json']=observer
check('lock_has_no_identity_cycle',lock['preparation_plan_identity'] is None and lock['seven_video_inputs_included'] is False)
check('actual_environment_still_unobserved',lock['locked'] is False and lock['environment_lock'] is None)
check('actual_request_still_unauthorized',metadata['GPU_REQUEST.template.json']['execution_authorized'] is False)
check('new_install_still_unauthorized',approval['installation_authorized'] is False)
check('reader_source_keys_exact',set(api['reader_sources'])=={'gpu_io.py','gpu_returns.py'})
for name,obj in metadata.items():save(META/name,canonical(obj))
changed=[row['name'] for row in records if (OLD/row['name']).read_bytes()!=(ROOT/row['name']).read_bytes()]
difference=''.join(''.join(difflib.unified_diff((OLD/name).read_text().splitlines(True),
    (ROOT/name).read_text().splitlines(True),fromfile='source_v2/'+name,tofile='source_v3/'+name)) for name in changed)
save(BASE/'SOURCE_V3_DIFF.patch',difference.encode())
review={'schema':'ndu.gpu-encoder-v3-static.v1','passed':True,'checks':checks,
        'source_manifest':desc(ROOT/'SOURCE_MANIFEST.json'),'python_AST':python,
        'changed_from_V2':changed,'old_V2_preserved':True,'candidate_imports':0,
        'pure_cases_executed':0,'new_cloud_runs':0,'model_loads':0,
        'scope':'Text identity, AST/compile and data-contract arithmetic only; no fixture execution'}
save(BASE/'STATIC_REVIEW_V3.json',canonical(review))
print(json.dumps({'source_manifest':desc(ROOT/'SOURCE_MANIFEST.json'),'checks':len(checks),
                  'source_members':len(records),'metadata_members':len(metadata),'changed':changed}))
