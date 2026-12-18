"""Create a read-only review protocol from actual frozen receipts. No neural imports."""
from pathlib import Path
import ast,hashlib,json
ROOT=Path(__file__).resolve().parent
AUDIT=ROOT.parent/'pocket4_historical_independent_audit_20261218'
def canonical(v):return json.dumps(v,sort_keys=True,ensure_ascii=False,separators=(',',':')).encode()
def sha(b):return hashlib.sha256(b).hexdigest()
def unpack(r):
    if r.get('structuredContent') is not None:return r['structuredContent']
    return json.loads(next(x['text'] for x in r['content'] if x['type']=='text'))
def load(p):return json.loads(p.read_text())
def desc(row):return {'path':row['path'],'bytes':row.get('size',row.get('bytes')),'sha256':row['sha256']}
def dump(name,value):
    data=(json.dumps(value,ensure_ascii=False,sort_keys=True,indent=2)+'\n').encode()
    (ROOT/name).write_bytes(data);return sha(data)
ledger=load(AUDIT/'AUDIT_LEDGER.private.json')['files']
ledger.update(load(AUDIT/'SUPPLEMENT_FINAL.private.json')['files'])
historical_job_rows=unpack(load(AUDIT/'FORWARD_HISTORICAL_JOBS.private.json')['response'])['files']
for row in historical_job_rows:ledger[row['path']]=row
current_job_id='c216bbf84a164b52050b719f352e5c5e4f4feab18de2015af1cfd1ed00aab286'
device_root='/home/alex/.local/state/heptatrader/neuron-learning/laya-resident-reset-1791349390533'
current_row=ledger[device_root+'/control/jobs/'+current_job_id+'.json'];current=json.loads(current_row['text'])
jobs={'current':desc(current_row)};job_contents={'current':current}
for row in historical_job_rows:
    job_id=Path(row['path']).stem;key='historical_'+job_id[:8];jobs[key]=desc(row);job_contents[key]=json.loads(row['text'])
info_rows=load(AUDIT/'FORWARD_HISTORICAL_CANDIDATE_INFOS.private.json')
infos={r['request']['path']:unpack(r['response']) for r in info_rows}
cp=load(ROOT/'CURRENT_PARENT_WEIGHT_INFOS.private.json')
for r in cp:
    if r['status']=='fulfilled' and not r['value']['response'].get('isError'):infos[r['value']['request']['path']]=unpack(r['value']['response'])
r=load(ROOT/'PARENT_WEIGHT_INFO_RETRY.private.json');assert not r['response'].get('isError');infos[r['request']['path']]=unpack(r['response'])
endpoints={};candidate_contents={}
def add_endpoint(key,manifest_path,local_bytes=None):
    if local_bytes is None:
        row=ledger[manifest_path];data=row['text'].encode();md=desc(row)
    else:
        data=local_bytes;md=desc(infos[manifest_path])
    assert len(data)==md['bytes'] and sha(data)==md['sha256']
    m=json.loads(data);adapter_path=str(Path(manifest_path).with_name('adapter.safetensors'))
    ad=desc(infos[adapter_path]);assert ad['sha256']==m['adapter_sha256']
    endpoints[key]={'candidate_id':m['candidate_id'],'manifest':md,'adapter':ad}
    candidate_contents[key]=m
add_endpoint('parent',current['parent_directory']+'/candidate.json')
add_endpoint('current',device_root+'/candidates/'+current_job_id+'/artifact/candidate.json')
for p in sorted((AUDIT/'historical_candidates').glob('*/candidate.private.json')):
    job_id=p.parent.name
    add_endpoint('historical_'+job_id[:8],device_root+'/candidates/'+job_id+'/artifact/candidate.json',p.read_bytes())
base_directory=current['base_directory'];base_row=ledger[base_directory+'/base-manifest.json'];bm=json.loads(base_row['text'])
base_id=sha(canonical(bm))
assert all(m['base_id']==base_id for m in candidate_contents.values())
parent=candidate_contents['parent'];zero=sha(canonical({'base':parent['base_id'],'profile':parent['profile'],'adapter':'ZERO_DELTA'}))
assert zero==parent['parent_id'] and zero!=parent['candidate_id']
def base_file(name):
    b=bm['files'][name];return {'path':base_directory+'/'+name,'bytes':b['size'],'sha256':b['sha256']}
obs=load(AUDIT/'public/OBSERVED_SAMPLE_INDEX.json');selected=[]
for job_id in sorted({r['job_id'] for r in obs}):
    row=min((r for r in obs if r['job_id']==job_id),key=lambda r:(r['anchor_ms'],r['slot'],r['input_id']))
    base=device_root+'/evaluation/'+job_id+'/'
    selected.append({'key':'historical_'+job_id[:8]+'_slot'+str(row['slot']),
       'job_id':job_id,'slot':row['slot'],'anchor_ms':row['anchor_ms'],'input_id':row['input_id'],
       'sample_id':row['sample_id'],'historical_endpoint':'historical_'+job_id[:8],
       'prediction':desc(ledger[base+f"prediction-{row['slot']:03d}.json"]),
       'committed_input':desc(ledger[base+f"input-{row['slot']:03d}.json"]),
       'plan':desc(ledger[base+'plan.json']),
       'observed_outcome':desc(ledger[base+f"outcome-{row['slot']:03d}.json"])})
selected.sort(key=lambda x:(x['anchor_ms'],x['job_id']))
assert len(selected)==2 and all(x['slot']==0 for x in selected)
shared=['model.py','resident_model.py','dataset.py','integrity.py','tokenizer.py','resident_price_input.py','resident_price_calibration_v3.py','resident_parent_calibration.py','resident_action_v2_research.py','resident_price_calibration.py','resident_training_v2.py']
compatibility=[]
for name in shared:
    values={key:j['runtime_sha256']['learn/laya_cell/'+name] for key,j in job_contents.items()}
    assert len(set(values.values()))==1,(name,values)
    compatibility.append({'source':name,'source_sha256_by_job':values,'exact_equal':True})
old=(AUDIT/'sources/older_runtime/resident_predict.py').read_text()
new=(AUDIT/'sources/deployed_runtime/resident_predict.py').read_text()
def fun(text,name):
    return ast.dump(next(n for n in ast.parse(text).body if isinstance(n,ast.FunctionDef) and n.name==name),include_attributes=False)
for name in ['_prediction_batches','_prediction_outputs']:
    assert fun(old,name)==fun(new,name)
compatibility.append({'source':'resident_predict.py','whole_files_equal':False,
    'old_sha256':sha(old.encode()),'current_sha256':sha(new.encode()),
    'identical_function_AST':['_prediction_batches','_prediction_outputs'],
    'whole_file_difference':'Two expired-slot checks around model preparation; preserved as observed difference.'})
installed=[desc(row) for path,row in ledger.items() if '/site-packages/laya/' in path and Path(path).name in ('common.py','revisions.py','__init__.py')]
tr=unpack(load(AUDIT/'FORWARD_TORCH_SOURCE_IDENTITY.private.json')['response'])['files'][0];installed.append(desc(tr))
ti=unpack(load(ROOT/'TRANSFORMERS_FILE_IDENTITY.private.json')['response']);installed.append(desc(ti))
assert len(installed)==5
budget={'worker_cpu_seconds_soft_hard':[240,245],'supervisor_cpu_seconds_soft_hard':[10,15],
 'worker_wall_seconds':300,'outer_timeout_seconds':330,'cpu_quota_percent':100,'nice':10,
 'systemd_memory_max_bytes':8*1024**3,'minimum_host_available_memory_bytes':10*1024**3,
 'worker_cpu_affinity_count':1,'torch_threads':1,'torch_interop_threads':1,
 'memory_limit_kind':'systemd MemoryMax; no claim that RLIMIT_AS caps RSS',
 'maximum_activation_output_bytes':8*1024**2}
protocol={'schema':'hepta.pocket4.actual-forward-probe.v1','review_state':'DRAFT_NOT_AUTHORIZED_TO_LAUNCH',
 'host':'pocket4','python':current['python'],'runtime_directory':current['runtime_directory'],
 'jobs':jobs,'endpoints':endpoints,'base_id':base_id,'zero_delta_ancestor_id':zero,
 'base_directory':base_directory,'base_manifest':desc(base_row),'base_checkpoint':base_file('model.safetensors'),
 'tokenizer_file':base_file('tokenizer/tokenizer.json'),'installed_code_files':installed,
 'expected_versions':{'python':'3.14.4','torch':'2.13.0+rocm7.14.0','transformers':'5.20.2','laya':'0.3.28'},
 'shared_math_modules':shared,'inputs':selected,'selection':'Earliest observed anchor per each of the two already exposed historical jobs; no selection by label or model quality.',
 'maximum_full_forwards':6,'full_forward_order_per_input':['parent','corresponding_historical_child','current'],
 'saved_parent_identity_is_trained_parent_not_zero_delta':True,'no_saved_current_child_reference_on_these_rows':True,
 'route':{'selected':'OFFLINE_POCKET4_CPU_DIAGNOSTIC','no_live_model_mutation':True,'GPU_initialization_allowed':False,
   'cloud_input_boundary':'Existing standard Colab route rejects explicit independent input/network references; pinned 643835514-byte base exceeds ordinary Kaggle private-input cap 67108864 bytes.',
   'backend_scope':'Original enforce_gpu=False loader and exact installed tokenizer files; saved references are ROCm FP32, so agreement is tolerance-bound, not bitwise cross-backend identity.',
   'hidden_source':'Actual passive hooks from full model; no synthetic activation or two-logit-cache substitution'},
 'probability_tolerance':{'atol':1e-5,'rtol':1e-4,'chosen_before_execution':True,'no_adaptive_relaxation':True},
 'same_cpu_path_exact_gates':['unmerged original last layers reconstruct captured logits','frozen marker representation and pooled prefix','cached parent scorer path equals full trained parent'],
 'preserved_historical_parent_cache_contract':'Saved raw parent probabilities were computed from historical child frozen scorer input. Six forwards independently test complete parent and explicitly compare the original cached path.',
 'budget':budget,'optimizer_steps':0,'backward_calls':0,'new_weight_candidates':0,'broker_orders':0,
 'fresh_holdout':False,'promotion_authority':False,'parent_raw_training_dataset_bytes_missing':True}
protocol_sha=dump('PROTOCOL_DRAFT.json',protocol)
dump('HISTORICAL_RUNTIME_COMPATIBILITY.json',compatibility)
dump('CHECKPOINT_AND_SOURCE_BINDINGS.json',{'schema':'hepta.pocket4.six-forward-exact-bindings.v1',
 'base_id':base_id,'base_checkpoint':protocol['base_checkpoint'],'tokenizer':protocol['tokenizer_file'],
 'endpoints':endpoints,'zero_delta_ancestor_id':zero,'trained_parent_id':parent['candidate_id'],
 'parent_is_zero_delta':False,'runtime_compatibility':compatibility,'installed_sources':installed,
 'inputs':selected,'current_price_calibration_model_weight':candidate_contents['current']['price_calibration']['model_weight']})
print(json.dumps({'protocol_sha256':protocol_sha,'protocol_bytes':(ROOT/'PROTOCOL_DRAFT.json').stat().st_size,
 'source_bytes':(ROOT/'source/probe_worker.py').stat().st_size,'endpoints':{k:v['adapter']['sha256'] for k,v in endpoints.items()},
 'inputs':[{k:v for k,v in x.items() if k in ('key','job_id','slot','anchor_ms','input_id')} for x in selected],
 'model_forwards':0,'ready_for_static_review':True},ensure_ascii=False))
