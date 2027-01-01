"""Recover and bind immutable saved output bytes; no scientific target import."""
from pathlib import Path
from fractions import Fraction
import base64
import hashlib
import json
import os

R=Path(__file__).resolve().parent
O=R/'downloaded_output'
def pin(raw):return dict(bytes=len(raw),sha256=hashlib.sha256(raw).hexdigest())
def load(path):return json.loads(path.read_bytes())
def unwrap(value):
    if value.get('status')=='fulfilled':value=value['value']
    assert value.get('isError') is not True
    return json.loads(value['content'][0]['text'])
def create(path,raw):
    if path.exists():
        assert path.read_bytes()==raw
        return
    with path.open('xb') as f:f.write(raw);f.flush();os.fsync(f.fileno())
    assert path.read_bytes()==raw

transfers=[]
for name in ('QUALIFIED_SOLVER_PROFILE.json','OPEN_AUDIT.json'):
    info=unwrap(load(R/(name+'.FILE_INFO.json')));data=[];offset=0
    for offset_key in range(0,info['size'],65536):
        p=R/'binary_transfer'/(name+'.'+str(offset_key).zfill(6)+'.json')
        x=load(p)
        if x['response']['value'].get('isError') is True:
            x=load(p.with_name(p.name+'.retry01.json'))
        v=unwrap(x['response']);b=base64.b64decode(v['data_base64'],validate=True)
        assert v['path']==info['path'] and v['version']==info['version'] and v['size']==info['size']
        assert x['request']['expected_version']==info['version'] and v['offset']==offset
        assert hashlib.sha256(b).hexdigest()==v['chunk_sha256'] and v['next_offset']==offset+len(b)
        assert len(b)==x['request']['limit'];offset=v['next_offset'];data.append(b)
        transfers.append(dict(file=name,offset=v['offset'],bytes=len(b),sha256=v['chunk_sha256'],version=v['version']))
    raw=b''.join(data);assert v['eof'] and pin(raw)==dict(bytes=info['size'],sha256=info['sha256'])
    create(O/name,raw)
before=unwrap(load(R/'SOLVER_PROFILE_BEFORE.json.FILE_INFO.json'))
profile=(O/'QUALIFIED_SOLVER_PROFILE.json').read_bytes()
assert pin(profile)==dict(bytes=before['size'],sha256=before['sha256'])
create(O/'SOLVER_PROFILE_BEFORE.json',profile)
result,end,manifest=[load(O/n) for n in ('RESULT.json','END.json','OUTPUT_MANIFEST.json')]
status,logs=[unwrap(load(R/n)) for n in ('ORIGINAL_SCIENCE_H_TERMINAL.json','ORIGINAL_SCIENCE_H_COMPLETE_LOGS.json')]
start=unwrap(load(R/'ORIGINAL_SCIENCE_H_START.json'))
assert status['job_id']==logs['job_id']==start['job']['id']=='1a29dda73bf-d253-a768'
assert status['state']=='succeeded' and status['exit_code']==0 and status['output_complete'] and status['output_durable']
assert status['terminal_publication_confirmed'] and not status['timed_out'] and not status['cancelled']
for name in ('stdout','stderr'):
    row=logs[name];raw=bytes.fromhex(row['bytes_hex'])
    assert row['offset']==0 and row['eof'] and row['size']==row['next_offset']==len(raw)
    assert status['log_bytes'][name]==dict(seen=len(raw),stored=len(raw))
    assert status['log_synced'][name] and not status['log_truncated'][name] and status['log_errors'][name] is None
for row in manifest:assert pin((O/row['name']).read_bytes())=={k:row[k] for k in ('bytes','sha256')}
assert pin((O/'RESULT.json').read_bytes())=={k:end['result'][k] for k in ('bytes','sha256')}
assert pin((O/'OUTPUT_MANIFEST.json').read_bytes())=={k:end['manifest'][k] for k in ('bytes','sha256')}
outer=json.loads(logs['stdout']['text']);assert outer['result']==end['result'] and outer['complete'] and end['complete']
assert result['complete'] and (result['synthetic_configurations'],result['independent_vertex_evaluations'],result['F64_words'],result['rejections'])==(6561,26244,12,12)
assert result['actual_input_bytes']==result['actual_payload_reads']==result['actual_worlds']==result['new_head']==result['new_DP']==0
assert result['one_dual_LP']['solver_calls']==1 and result['tiny_separator']['verified'] and Fraction(result['tiny_separator']['delta_lower'])>0
assert end['ledger']['dual_LP_calls_started']==end['ledger']['dual_LP_calls_completed']==1
protocol=load(R.parent/'SYNTHETIC_PROTOCOL_FROZEN.json')
assert end['protocol_sha256']==start['job']['args'][-1]==pin((R.parent/'SYNTHETIC_PROTOCOL_FROZEN.json').read_bytes())['sha256']
assert start['job']['idempotency_key']==protocol['event']
record=dict(complete=True,job_id=status['job_id'],request_digest=start['job']['request_digest'],
    manifest_members_verified=len(manifest),full_qualified_profile_recovered=pin(profile),
    before_profile_recovery='same complete qualified bytes and independent original before file_info SHA/size',
    recovered_output_bytes=sum(p.stat().st_size for p in O.iterdir()),binary_transfers=transfers,
    original_terminal_and_full_logs_verified=True,no_target_import_or_scientific_rerun=True,
    original_fsync_snapshot_CPU=outer['CPU_after_fsync'],original_fsync_snapshot_wall=outer['wall_after_fsync'])
create(R/'FULL_QUALIFICATION_READBACK.json',(json.dumps(record,indent=2,sort_keys=True)+'\n').encode())
print(json.dumps({k:v for k,v in record.items() if k!='binary_transfers'},sort_keys=True))
