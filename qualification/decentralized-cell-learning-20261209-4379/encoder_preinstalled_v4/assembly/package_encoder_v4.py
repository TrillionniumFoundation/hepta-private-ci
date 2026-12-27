"""Bundle original V4 measurements and validate the independent source / asset pins."""
from pathlib import Path
import ast, base64, hashlib, json, shutil, zlib

work = Path(__file__).resolve().parent
out = work.parent / 'hepta_episode_work/qualification/decentralized-cell-learning-20261209-4379/encoder_preinstalled_v4'
sha = lambda b: hashlib.sha256(b).hexdigest()
read = lambda p: json.loads(p.read_text())
def original(name):
    raw = read(work / ('QWEN_MANAGED_' + name + '.json'))
    log = json.loads(raw['read']['value']['content'][0]['text'])
    assert log['stdout']['eof'] and not log['stderr']['text']
    return json.loads(log['stdout']['text'])

evidence = work / 'qwen_managed_v4'
router = read(evidence / 'router-receipt.json')
assert original('COLLECT_V4')['result'] == router
assert router['state'] == 'COLLECTED' and router['outcome']['provider_terminal_state'] == 'ERROR'
assert not router['outcome']['compute_succeeded'] and not router['outputs']['files']
assert [event.get('stage') for event in router['events'] if event['event']=='effect_intent_persisted'] == ['submit']
assert router['execution_configuration'] == {'network':'disabled','visibility':'private_notebook'}
assert not router['intent']['kaggle_internet'] and router['intent']['accelerator']=='T4'
assert router['intent']['kaggle_model_sources'] == ['qwen-lm/qwen-3/transformers/0.6b/1']
page, = read(evidence/'provider-log-pages.json')
log=(evidence/'stdout.log').read_bytes()
assert log==page['text'].encode() and page['eof'] and not page['redacted'] and len(log)==6701
assert router['provider_request_id']==page['request_id'] and page['notebook_version']==1
assert sha(log)==page['snapshot_sha256']==router['outputs']['logs']['stdout']['sha256']=='59142869fe04fcd74cc5b54baf32ab232f6c0be87d120b728cbfdbc918afaa8a'
result, = [json.loads(e['data']) for e in json.loads(log) if e['stream_name']=='stdout']
assert result==read(evidence/'RESULT_FROM_STDOUT.json')
source=(work/'qwen_profile_restore_v4.py').read_bytes()
assert sha(source)==router['intent']['source_sha256']==result['source_sha256']==original('SOURCE_FREEZE_V4')['source_sha256']=='00e530a0775c7bc0d288be5e138cb53028eafadf75140728db6554fc6ccfac55'
assert len(source)==34292
constants={n.targets[0].id:ast.literal_eval(n.value) for n in ast.parse(source).body if isinstance(n,ast.Assign) and isinstance(n.targets[0],ast.Name) and n.targets[0].id in ('ASSETS','REPOSITORY','REVISION')}
model=read(work/'encoder_research_v1/originals/rog-v5/assets-manifest.json')['models'][0]
assert constants['REPOSITORY']==model['repo_id'] and constants['REVISION']==model['revision']
pins={x['filename']:(x['bytes'],x['sha256']) for x in model['files']}
assert pins=={x['filename']:(x['bytes'],x['sha256']) for x in constants['ASSETS']} and len(pins)==9
weight=result['managed_weight']
assert weight['verified'] and weight['stable_stat_before_after'] and (weight['bytes_read'],weight['sha256'])==pins['model.safetensors']
assert result['verified_asset_count']==9 and len(result['small_asset_verification'])==8
assert {r['filename'] for r in result['small_asset_verification']}==set(pins)-{'model.safetensors'}
for r in result['small_asset_verification']:
    assert r['verified'] and (r['bytes_read'],r['actual_sha256'])==pins[r['filename']]
metadata=original('HF_METADATA_V4')
assert metadata['ok'] and metadata['bytes_read']==35040 and len(metadata['calls'])==3
for r in metadata['calls']:
    assert r['http_status']==200 and r['verified'] and (r['bytes_read'],r['actual_sha256'])==pins[r['name']]
assert sum(b for b,_ in pins.values())==1519207673==weight['bytes_read']+result['mounted_small_bytes_read']+result['prestaged_original_metadata_bytes']
assert not result['ok'] and result['error']=='T4 task lacks CUDA; no CPU substitution'
assert result['dependencies_actual']['torch']=='2.11.0+cpu'
assert not result['resource_limits_changed'] and not result['network_enabled_by_task']
assert all(result[k]==0 for k in ('downloaded_bytes','package_install_attempts','model_loads','forward_attempts','forward_completed','new_task_utility_samples','training_updates','user_episodes','managed_weight_bytes_written'))
summary={
    'schema':'hepta.preinstalled-qwen-assets-only.v4','request_id':router['request_id'],'provider_request_id':page['request_id'],
    'provider_version':1,'source_sha256':sha(source),'provider_log_sha256':sha(log),'model':model['repo_id'],'model_revision':model['revision'],
    'verified_assets':constants['ASSETS'],'verified_asset_bytes':1519207673,'weight_bytes_written':0,'mount_alone_equals_historical_revision':False,
    'operations':{'submissions':1,'terminal_provider_state':'ERROR','router_state':'COLLECTED','collected_artifacts':0,'model_loads':0,'forward_attempts':0,'completed_forwards':0,'training_steps':0,'new_user_episodes':0,'new_utility_evaluations':0,'shared_encoder_owner_calls':0},
    'resources':{'requested':'T4','verified_gpu_execution':False,'installed':result['dependencies_actual'],'preparation_public_hf_metadata_network_bytes':35040,'preparation_wall_seconds':metadata['wall_seconds'],'task_model_download_bytes':0,'dependency_installs':0,'model_task_wall_seconds':result['wall_seconds'],'weight_hash_wall_seconds':weight['hash_wall_seconds'],'billing_seconds_or_charge':None},
    'failure':result['error'],'v3_follow_up':'runtime_receipts/QWEN_MANAGED_INSPECT_V3_POSTLOGS_03.json',
}
out.mkdir(exist_ok=False,parents=True)
def copy(f,folder):
    (out/folder).mkdir(exist_ok=True)
    shutil.copyfile(f,out/folder/f.name)
for name in ('qwen_profile_restore_v4.py','qwen_profile_restore_v4.template.py','create_qwen_managed_v4_template.py','freeze_qwen_managed_v4.py','fetch_qwen_exact_metadata_v4.py'):
    copy(work/name,'source')
for filename in sorted(work.glob('QWEN_MANAGED_*V4*.json')):
    copy(filename,'runtime_receipts')
copy(work/'QWEN_MANAGED_INSPECT_V3_POSTLOGS_03.json','runtime_receipts')
for filename in sorted(evidence.iterdir()):
    copy(filename,'evidence')
copy(Path(__file__),'assembly')
(out/'SOURCE_AND_RESULT_PINS.json').write_text(json.dumps(summary,indent=2)+'\n')
print(len(list(out.rglob('*'))),out)
