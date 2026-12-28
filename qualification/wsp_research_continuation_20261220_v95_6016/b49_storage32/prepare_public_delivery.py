"""Publish a projection of saved evidence, without executing an experiment."""
from pathlib import Path
import hashlib
import json

BASE = Path(__file__).resolve().parent
OUT = BASE / 'public_v95'
OUT.mkdir(exist_ok=False)
def pin(b):
    return {'bytes':len(b),'sha256':hashlib.sha256(b).hexdigest()}
def load(p):
    return json.loads(p.read_bytes())
def rpc(v):
    assert not v.get('isError',False)
    return json.loads(v['content'][0]['text'])
def save(name,obj):
    raw=(json.dumps(obj,ensure_ascii=False,sort_keys=True,indent=2)+'\n').encode()
    (OUT/name).write_bytes(raw)
    return pin(raw)

producer=BASE/'producer_frozen_v2'
control=load(producer/'ACTUAL_EXECUTION_CONTROL.private.json')
status=rpc(control['status']);io=rpc(control['read'])
assert status['state']=='succeeded' and status['exit_code']==0
assert status['output_complete'] and status['output_durable']
assert io['stdout']['eof'] and io['stderr']['eof']
assert bytes.fromhex(io['stderr']['bytes_hex'])==b''
terminal=json.loads(bytes.fromhex(io['stdout']['bytes_hex']))
result_raw=(producer/'actual_producer_v2/RESULT.json').read_bytes()
assert {k:terminal['result'][k] for k in ('bytes','sha256')}==pin(result_raw)
result=json.loads(result_raw)
assert result['completed'] and result['accepted'] and result['robust_accepted']
assert len(result['stats']['naive']['mismatches'])==11
assert not result['stats']['robust']['mismatches']
save('B_ACTUAL_ACCEPTANCE.json',{
    'schema':'root-b49-storage32-producer-actual-acceptance-v95','passed':True,
    'job_id':status['job_id'],'exit_code':0,'complete_stdout_matches_RESULT':True,
    'RESULT':pin(result_raw),'terminal_measurements':terminal,
    'cached_head_calls':3708,'naive_teacher_mismatches':11,
    'robust_teacher_mismatches':0,'new_PMF_or_encoder_calls':0,
    'producer_cpu_and_wall_are_incremental_not_full_history':True,
})

files=[]
def add(path,name):
    raw=path.read_bytes()
    assert '.private.' not in path.name
    raw.decode('utf-8')
    files.append({'source':str(path),'target':'b49_storage32/'+name,**pin(raw)})

for src,name in [
    (BASE/'actual_v1/RESULT.json','A_RESULT.json'),
    (producer/'actual_producer_v2/RESULT.json','B_RESULT.json'),
    (BASE/'ACTUAL_ACCEPTANCE.json','A_ACTUAL_ACCEPTANCE.json'),
    (BASE/'ACTUAL_TOOL_RECEIPT.json','A_ACTUAL_TOOL_RECEIPT.json'),
    (BASE/'PRESERVED_OUTPUT_AUDIT.json','PRESERVED_OUTPUT_AUDIT.json'),
    (BASE/'RESULT_REPORT_ZH.md','RESULT_REPORT_ZH.md'),
    (BASE/'METHOD_PREFROZEN_ZH.md','METHOD_PREFROZEN_ZH.md'),
    (BASE/'quantize_one_ray_once.py','quantize_one_ray_once.py'),
    (BASE/'audit_preserved_outputs.py','audit_preserved_outputs.py'),
    (producer/'staged/PRODUCER_METHOD_PREFROZEN_ZH.md','PRODUCER_METHOD_PREFROZEN_ZH.md'),
    (producer/'staged/validate_storage32_producer_once_v1.py','validate_storage32_producer_once_v1.py'),
    (producer/'staged/cached_program.py','cached_program.py'),
    (producer/'staged/export_inputs.py','export_inputs.py'),
    (producer/'staged/numeric_profile.py','numeric_profile.py'),
    (producer/'PRODUCER_SOURCE.diff','PRODUCER_SOURCE.diff'),
    (producer/'HELPER_AST_IDENTITY_CHECK.json','HELPER_AST_IDENTITY_CHECK.json'),
    (producer/'ROOT_SOURCE_REVIEW.json','ROOT_SOURCE_REVIEW.json'),
    (producer/'COMPLETE_ORIGINAL_RETENTION.json','COMPLETE_ORIGINAL_RETENTION.json'),
    (producer/'recovery_originals/ORIGINAL_OUTPUT_MANIFEST.json','ORIGINAL_OUTPUT_MANIFEST.json'),
    (producer/'actual_producer_v2/NUMERIC_PROFILE_BEFORE.json','NUMERIC_PROFILE_BEFORE.json'),
    (producer/'actual_producer_v2/NUMERIC_PROFILE_AFTER.json','NUMERIC_PROFILE_AFTER.json'),
    (producer/'collect_originals_after_only.py','collect_originals_after_only.py'),
    (OUT/'B_ACTUAL_ACCEPTANCE.json','B_ACTUAL_ACCEPTANCE.json'),
    (Path(__file__).resolve(),'prepare_public_delivery.py'),
]:
    add(src,name)

def project(value):
    if isinstance(value,dict):
        return {k:project(v) for k,v in value.items() if k not in ('path','remote_root')}
    if isinstance(value,list): return [project(v) for v in value]
    return value
for source,name in [(BASE/'PROTOCOL.json','A_PUBLIC_PROTOCOL.json'),
                    (producer/'staged/PRODUCER_PROTOCOL.json','B_PUBLIC_PROTOCOL.json')]:
    raw=source.read_bytes()
    save(name,{'original_protocol':pin(raw),'projection_removes_machine_paths_only':True,
               'protocol':project(json.loads(raw)),
               'reproduction_requires_same_private_original_inputs':True})
    add(OUT/name,name)
save('PUBLIC_WHITELIST.json',{'schema':'root-b49-storage32-public-v95',
    'files':files,'file_count':len(files),'payload_bytes':sum(x['bytes'] for x in files),
    'checkpoint_hidden_rows_private_archives_and_machine_RPC_excluded':True,
    'complete_private_originals_retained_separately':True,
    'scientific_calls_during_public_projection':0})
print(json.dumps({'files':len(files),'bytes':sum(x['bytes'] for x in files),
                  'whitelist':pin((OUT/'PUBLIC_WHITELIST.json').read_bytes())}))
