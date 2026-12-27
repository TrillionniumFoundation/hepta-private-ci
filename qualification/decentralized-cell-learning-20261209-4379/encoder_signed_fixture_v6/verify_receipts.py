"""Offline validation of the V6 submission record only; no remote queries."""
from pathlib import Path
import hashlib
import json


def sha(b):
    return hashlib.sha256(b).hexdigest()


def read(file):
    return json.loads((ROOT/'runtime_receipts'/file).read_bytes())


def stdout(file):
    result=read(file)
    status=result['status']
    status=json.loads(status.get('value',status)['content'][0]['text'])
    assert status['exit_code']==0 and status['output_complete']
    r=result['read']
    raw=json.loads(r.get('value',r)['content'][0]['text'])
    assert raw['stdout']['eof'] and raw['job_id']==status['job_id']
    assert bytes.fromhex(raw['stdout']['bytes_hex'])==raw['stdout']['text'].encode()
    value=json.loads(raw['stdout']['text'])
    assert value['ok']
    return value['result']


ROOT=Path(__file__).resolve().parent
if not __debug__:
    raise SystemExit('Assertions must be enabled')
frozen=read('QWEN_MANAGED_SOURCE_FREEZE_V6.json')
src=(ROOT/'source/qwen_profile_restore_v6.py').read_bytes()
assert len(src)==37048 and sha(src)==frozen['source_sha256']=='1d6a6c0e54c33996c8aecf72b2036315232f744f58066acee4684ac0b5753093'
body=(ROOT/'input/OBJECTIVE.json').read_bytes()
assert len(body)==2576 and sha(body)==frozen['fixture_sha256']=='8b3e8c8228263c0281cfdd2b76b0dac2e4234c776ed747c83c14e394d2be2159'
assert src.count(repr(body).encode())==1
assert frozen['maximum_forwards']==1 and frozen['max_prompt_tokens']==1024 and not frozen['truncate']
plan=stdout('QWEN_MANAGED_PLAN_V6.json')
assert plan['state']=='PLANNED' and not plan['effects']
assert plan['request_id']==frozen['request_id']
assert plan['intent']['accelerator']=='cpu' and plan['intent']['timeout']==600
assert plan['execution_configuration']=={'network':'disabled','visibility':'private_notebook'}
assert plan['intent']['source_sha256']==plan['execution_source']['original_sha256']==sha(src)
execution=stdout('QWEN_MANAGED_EXECUTE_V6_READ.json')
for row in [execution,stdout('QWEN_MANAGED_INSPECT_V6_01.json'),stdout('QWEN_MANAGED_INSPECT_V6_02.json')]:
    assert row['digest']==plan['digest'] and row['request_id']==plan['request_id']
    assert row['provider_request_id']==plan['provider_request_id']
    assert row['state']=='RECONCILIATION_REQUIRED'
    assert row['effects']['submit']['status']=='unknown' and not row['receipts']
    assert [e['stage'] for e in row['events'] if e['event']=='effect_intent_persisted']==['submit']
inspection=stdout('QWEN_MANAGED_PROVIDER_INSPECT_V6_01.json')
status=stdout('QWEN_MANAGED_PROVIDER_STATUS_V6_01.json')
assert inspection['observation']=='local_ledger_only'
assert status['observed_remote'] is False and status['input_digest']==inspection['input_digest']
for row in [inspection,status]:
    assert row['request_id']==plan['provider_request_id']
    assert row['intent']['source_sha256']==plan['execution_source']['sha256']
    assert row['intent']['model_sources']==plan['intent']['kaggle_model_sources']
    assert row['remote_effect_unknown'] and row['remote_submission_state']=='MAY_HAVE_BEEN_SENT'
    assert row['remote_state']==row['submission_state']=='UNKNOWN'
    assert row['notebook_version'] is None and row['kernel_id'] is None and not row['identity_verified']
    assert row['last_error']['details']=={'http_status':499,'remote_effect_unknown':True,'rpc_action':'submit'}
print(json.dumps({
    'schema':'hepta.signed-fixture-qwen-v6.unconfirmed-submission',
    'state':'UNKNOWN','request_id':plan['request_id'],'provider_request_id':plan['provider_request_id'],
    'source_sha256':sha(src),'wrapped_source_sha256':plan['execution_source']['sha256'],
    'body_sha256':sha(body),'body_bytes':len(body),'provider_input_digest':status['input_digest'],
    'submit_intents':1,'last_submit_http_status':499,'provider_observed_remote':False,
    'provider_version':None,'provider_remote_execution':None,'model_loads':None,'forward_attempts':None,
    'forward_completed':None,'verified_model_assets_in_v6':None,'runtime_seconds':None,
    'provider_download_bytes':None,'billed_seconds':None,'cost':None,'collected_model_artifacts':0,
    'observed_user_episodes':0,'verified_new_utility_samples':0,'accepted_training_updates':0,
    'recorded_rust_replays_of_v6':0,'max_program_forwards_if_executed':1,
    'reissued_submit':False,'owner_tests_pending':'requires exact original artifact and version receipt',
},indent=2))
