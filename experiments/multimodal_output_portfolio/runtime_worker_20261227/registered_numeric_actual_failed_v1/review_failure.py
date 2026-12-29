"""Verify complete saved failure; never relabel a failed dispatch as success."""
from pathlib import Path
import hashlib,json
D=Path(__file__).resolve().parent;B=D.parent;O=D/'originals';O.mkdir(exist_ok=True)
def unpack(d):return d.get('structuredContent') or json.loads(next(c['text'] for c in d['content'] if c['type']=='text'))
def read(n):return unpack(json.loads((D/n).read_bytes()))
def pin(b):return {'bytes':len(b),'sha256':hashlib.sha256(b).hexdigest()}
s=read('STATUS_TOOL.original.json');logs=read('LOGS_TOOL.original.json')
assert s['job_id']==logs['job_id']=='1a2b5e7d892-d253-39ed2' and s['state']=='failed' and s['exit_code']==1
assert s['output_complete'] and s['output_durable'] and s['terminal_publication_confirmed']
assert not any(s[k] for k in ('timed_out','cancelled','automatic_retry'))
for name,size in [('stdout',1059),('stderr',0)]:
 r=logs[name];raw=bytes.fromhex(r['bytes_hex']);assert raw.decode()==r['text'] and len(raw)==size==r['size']==r['next_offset'] and r['offset']==0 and r['eof']
 assert s['log_bytes'][name]=={'seen':size,'stored':size} and s['log_synced'][name] and not s['log_truncated'][name]
 (O/('NORMAL_'+name.upper()+'.original')).write_bytes(raw)
receipt=json.loads(logs['stdout']['text']);assert not receipt['passed'] and receipt['execute'] and receipt['finalization_errors']==[]
prefix='/home/qian-qi/work/ndu-numeric-dispatch-profile-29c21622-20261226-v1/first_numeric_dispatch_v1/'
saved={}
for n in ['SCIENCE_FAILURE_READ_TOOL.original.json','DISPATCH_READ_TOOL.original.json','FAILURE_READ_TOOL.original.json']:
 d=read(n);assert not d['truncated']
 for f in d['files']:
  assert f['path'].startswith(prefix) and f['eof'];raw=f['text'].encode();assert pin(raw)=={'bytes':f['size'],'sha256':f['sha256']}
  rel=f['path'][len(prefix):];p=O/rel;p.parent.mkdir(parents=True,exist_ok=True)
  if p.exists():assert p.read_bytes()==raw
  else:p.write_bytes(raw)
  saved[rel]=pin(raw)
run=next(p for p in (O/'runs').iterdir());process=json.loads((run/'science/PROCESS.json').read_bytes())
failed=json.loads((run/'science/RESULT.json').read_bytes());dispatch=json.loads((O/'dispatch/DISPATCH_RESULT.json').read_bytes())
fields=json.loads((O/'dispatch/RUNTIME_RECEIPT_FIELDS.json').read_bytes())
assert process['body_returned'] is False and process['cpu_children_seconds']==0
assert failed['body'] is None and failed['actual_hard_quality_claimed'] is False
assert any(x['message']=='Original normal runtime job identity required' for x in failed['errors'])
assert fields['status']=='Failed' and fields['exit_code']==1 and fields['terminal_observed'] and not fields['retryable']
assert fields['authority']==dispatch['authority']=='DENY_ALL'
assert dispatch['new_adapter_dispatch_calls']==1 and dispatch['native_receipt_matches_intent'] and not dispatch['passed']
source=B/'runtime_hia_numeric_dispatch_profile_v1/source/host_profile_v1/run_dispatch.py';raw=source.read_bytes()
assert b"env={k:'1'" in raw and b'HEPTA_RUNTIME_JOB_ID' not in raw
rust=B/'runtime_hia_bounded_numeric_worker_v1/rust/src/bounded_worker.rs';rb=rust.read_bytes()
assert b'if let Some(id)=std::env::var_os("HEPTA_RUNTIME_JOB_ID")' in rb
out={'schema':'ndu.registered-numeric-v1-failure-review.v1','passed':True,
 'meaning':'failure preservation and root-cause review passed; actual scientific dispatch FAILED',
 'normal_job_id':s['job_id'],'exit_code':1,'normal_complete_durable_stdout_stderr':[1059,0],
 'actual_registered_dispatches':1,'actual_scientific_body_returned':False,
 'actual_model_or_native_calls_reached':False,'raw_runtime_receipt_identity':dispatch['runtime_receipt']['artifact'],
 'full_remote_archive_producer_verified':receipt['archive'],'full_remote_archive_downloaded_by_this_reader':False,
 'failure_cause':'Host launcher constructed an explicit child environment without original HEPTA_RUNTIME_JOB_ID; inherited Rust forwarding received no ID; unchanged scientific bind_job rejected before model work.',
 'host_source':pin(raw),'original_Rust_forwarder':pin(rb),'saved_remote_originals':saved,
 'new_execution_or_retry_by_this_reader':False,'failed_operation_key_not_reused_for_changed_source':True}
(D/'ROOT_FAILURE_REVIEW.json').write_text(json.dumps(out,indent=2,sort_keys=True)+'\n')
print(json.dumps({k:v for k,v in out.items() if k!='saved_remote_originals'}))
