"""Recover original outputs and check saved arithmetic/identity; no target import."""
from pathlib import Path
from fractions import Fraction as F
import base64
import hashlib
import json
import os
import struct

R=Path(__file__).resolve().parent
O=R/'downloaded_output'
def pin(b):return dict(bytes=len(b),sha256=hashlib.sha256(b).hexdigest())
def load(p):return json.loads(p.read_bytes())
def unwrap(v):
    if v.get('status')=='fulfilled':v=v['value']
    assert v.get('isError') is not True
    return json.loads(v['content'][0]['text'])
def create(p,b):
    with p.open('xb') as f:f.write(b);f.flush();os.fsync(f.fileno())
    assert p.read_bytes()==b

profile=(R.parent/'synthetic_execution/downloaded_output/QUALIFIED_SOLVER_PROFILE.json').read_bytes()
for name in ('QUALIFIED_SOLVER_PROFILE.json','SOLVER_PROFILE_BEFORE.json'):
    info=unwrap(load(R/(name+'.FILE_INFO.json')))
    assert pin(profile)==dict(bytes=info['size'],sha256=info['sha256'])
    create(O/name,profile)
binary=unwrap(load(R/'LAMBDA.f64le.BINARY_ORIGINAL.json'))
raw=base64.b64decode(binary['data_base64'],validate=True)
assert binary['eof'] and binary['offset']==0 and binary['next_offset']==binary['size']==len(raw)==36552
assert hashlib.sha256(raw).hexdigest()==binary['chunk_sha256'];create(O/'LAMBDA.f64le',raw)
info=unwrap(load(R/'OPEN_AUDIT.json.FILE_INFO.json'));parts=[];cursor=0;chunks=[]
for p in sorted((R/'binary_transfer').glob('OPEN_AUDIT.json.*.json')):
    item=load(p);v=unwrap(item['response']);b=base64.b64decode(v['data_base64'],validate=True)
    assert item['request']['expected_version']==v['version']==info['version']
    assert v['path']==info['path'] and v['size']==info['size'] and v['offset']==cursor
    assert hashlib.sha256(b).hexdigest()==v['chunk_sha256'] and v['next_offset']==cursor+len(b)
    cursor=v['next_offset'];parts.append(b);chunks.append(dict(offset=v['offset'],**pin(b)))
assert v['eof'];data=b''.join(parts);assert pin(data)==dict(bytes=info['size'],sha256=info['sha256']);create(O/'OPEN_AUDIT.json',data)
s,l=[unwrap(load(R/n)) for n in ('ORIGINAL_SCIENCE_H_TERMINAL.json','ORIGINAL_SCIENCE_H_COMPLETE_LOGS.json')]
start=unwrap(load(R/'ORIGINAL_SCIENCE_H_START.json'));request=load(R/'ORIGINAL_SCIENCE_H_REQUEST.json')
assert start['job']['id']==s['job_id']==l['job_id']=='1a29de0f4b6-d253-a803'
assert s['state']=='succeeded' and s['exit_code']==0 and s['output_complete'] and s['output_durable']
assert s['terminal_publication_confirmed'] and not s['timed_out'] and not s['cancelled']
for name in ('stdout','stderr'):
    v=l[name];data=bytes.fromhex(v['bytes_hex']);assert data==v['text'].encode()
    assert v['offset']==0 and v['eof'] and v['next_offset']==v['size']==len(data)
    assert s['log_bytes'][name]==dict(seen=len(data),stored=len(data))
    assert s['log_synced'][name] and not s['log_truncated'][name] and s['log_errors'][name] is None
result,end,manifest,proposal,witness=[load(O/n) for n in ('RESULT.json','END.json','OUTPUT_MANIFEST.json','DUAL_PROPOSAL.json','EXACT_WITNESS.json')]
assert len(manifest)==11
for row in manifest:assert pin((O/row['name']).read_bytes())=={k:row[k] for k in ('bytes','sha256')}
for role,name in [('result','RESULT.json'),('manifest','OUTPUT_MANIFEST.json')]:assert pin((O/name).read_bytes())=={k:end[role][k] for k in ('bytes','sha256')}
outer=json.loads(l['stdout']['text']);assert outer['result']==end['result'] and outer['complete'] and end['complete']
assert result['complete'] and result['verified'] and witness==result['witness'] and witness['verified']
assert result['new_dual_calls']==proposal['solver_calls']==1 and proposal['lambda_clipped'] is False
assert result['original_primal_replayed'] is False and result['prior_primal_attempts_started']==2
assert result['weight_candidates']==result['new_head']==result['new_DP']==result['new_BFS']==result['new_worlds']==0
assert len(result['input_reads'])==25 and sum(r['bytes'] for r in result['input_reads'])==result['actual_input_bytes']==2931010
assert len(raw)==8*4569
words=struct.unpack('<4569d',raw);weights=[F(*v.as_integer_ratio()) for v in words]
assert all(v>=0 for v in weights) and sum(v>0 for v in weights)==witness['lambda_positive_count']==23
assert sum(weights,F(0))==F(witness['lambda_sum_exact'])
returned=[float.fromhex(x) for x in proposal['returned_point_f64_hex']]
assert len(returned)==4716 and struct.pack('<4569d',*returned[:4569])==raw
lower=[F(x) for x in witness['lower_weighted_columns']];assert len(lower)==147
minimum=sum((min(F(0),v) for v in lower),F(0));upper=F(witness['upper_weighted_bound'])
assert minimum==F(witness['lower_box_minimum']) and minimum-upper==F(witness['delta_lower'])>0
assert end['protocol_sha256']==request['args'][-1]==start['job']['args'][-1]
assert request['idempotency_key']==start['job']['idempotency_key']==end['event']
assert end['ledger']['dual_LP_calls_started']==end['ledger']['dual_LP_calls_completed']==1
record=dict(complete=True,job_id=s['job_id'],request_digest=start['job']['request_digest'],
    manifest_members=11,recovered_output_bytes=sum(p.stat().st_size for p in O.iterdir()),
    profiles_materialized_from='identical fully recovered synthetic bytes after independent actual file_info SHA/size checks',
    binary_open_audit_chunks=chunks,lambda_words_checked=4569,positive_lambda=23,
    delta_lower=witness['delta_lower'],lambda_sum_exact=witness['lambda_sum_exact'],
    exact_saved_scalar_and_word_consistency=True,original_durable_complete_logs=True,
    no_original_CSR_reopened=True,no_target_import_solver_or_new_criterion=True,
    cost_after_fsync_before_stdout_flush=dict(CPU=outer['CPU_after_fsync'],wall=outer['wall_after_fsync']))
create(R/'FULL_ACTUAL_SAVED_OUTPUT_AUDIT.json',(json.dumps(record,indent=2,sort_keys=True)+'\n').encode())
print(json.dumps({k:v for k,v in record.items() if k!='binary_open_audit_chunks'},sort_keys=True))
