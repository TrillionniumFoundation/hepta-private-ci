"""Assemble only already saved tool responses; no remote or provider calls."""
from pathlib import Path
import base64, hashlib, json
ROOT=Path(__file__).resolve().parent
def load_tool(p):
    value=json.loads(p.read_bytes())
    assert value.get('isError') is not True
    text=''.join(c['text'] for c in value['content'] if c.get('type')=='text')
    return text.encode(),json.loads(text)
def write(p,b):
    with p.open('xb') as f:f.write(b)
def pin(p):
    b=p.read_bytes();return dict(path=str(p.relative_to(ROOT)),bytes=len(b),sha256=hashlib.sha256(b).hexdigest())
rows=[]
for provider in ('colab','kaggle'):
    d=ROOT/provider;req=json.loads((d/'REQUEST.json').read_bytes())
    start_raw,start=load_tool(d/'EXACT_REQUEST_RECONCILIATION.tool.json')
    status_raw,status=load_tool(d/'STATUS.tool.json');logs_raw,logs=load_tool(d/'LOGS.tool.json')
    job=start['job'];assert job['idempotency_key']==req['idempotency_key']
    for key in ('args','cwd','executable','host'):assert job[key]==req[key]
    assert start['launch']['ok'] is True and job['launch_state']=='launched'
    assert logs['job_id']==status['job_id']==job['id']
    assert status['state']=='succeeded' and status['exit_code']==0
    assert status['output_complete'] is True and status['output_durable'] is True
    assert status['terminal_publication_confirmed'] is True
    assert not status['timed_out'] and not status['cancelled'] and not status['automatic_retry']
    for name,raw in [('START.original.json',start_raw),('STATUS.original.json',status_raw),('LOGS.original.json',logs_raw)]:write(d/name,raw)
    for stream in ('stdout','stderr'):
        s=logs[stream];raw=bytes.fromhex(s['bytes_hex'])
        assert s['offset']==0 and s['eof'] is True and s['next_offset']==s['size']==len(raw)
        assert s['text'].encode()==raw
        assert status['log_bytes'][stream]=={'seen':len(raw),'stored':len(raw)}
        assert status['log_synced'][stream] is True and not status['log_truncated'][stream] and status['log_errors'][stream] is None
        write(d/(stream+'.original.log'),raw)
    observed=json.loads((d/'stdout.original.log').read_bytes())
    assert observed['ok'] is True
    result=observed['result'];assert result['schema']=='hepta-compute-evaluation-v1'
    assert result['automatic_account_rotation'] is False and result['quota_is_allocation_guarantee'] is False
    assert len(result['candidates'])==1
    candidate=result['candidates'][0]
    assert candidate['provider']==provider and candidate['account']=='qiqian' and candidate['resource']['accelerator']=='T4'
    assert candidate['ready'] is False
    rows.append(dict(provider=provider,job_id=job['id'],request_digest=job['request_digest'],key=req['idempotency_key'],reused=start['reused'],normal_exit_code=0,stdout_bytes=len((d/'stdout.original.log').read_bytes()),stderr_bytes=0,candidate=candidate,evaluation_elapsed_seconds=result['elapsed_seconds'],exact_original_request=pin(d/'REQUEST.json'),originals={n:pin(d/n) for n in ('START.original.json','STATUS.original.json','LOGS.original.json','stdout.original.log','stderr.original.log')}))
_,helper=load_tool(ROOT/'RECOVERY_HELPER_RESULT.tool.json')
raw=base64.b64decode(helper['data_base64'],validate=True)
assert helper['offset']==0 and helper['eof'] is True and len(raw)==helper['size']==helper['next_offset']==609
assert hashlib.sha256(raw).hexdigest()==helper['chunk_sha256']=='d0fe0207fa106b31b686cd45a63637b3cdf8a13aa2f012d37c0f6808cc063ee5'
write(ROOT/'RECOVERY_HELPER_RESULT.original.json',raw)
summary=dict(schema='repo-audit.current-two-cloud-readiness.complete.v1',rows=rows,ready_candidates=0,readiness_not_allocation=True,first_two_MCP_internal_errors_preserved=True,identical_request_reconciliation_authorized_by_root=True,new_keys_or_accounts_used=False,training_or_allocation_requests=0,credential_files_manually_read=0,login_attempts=0,metadata_helper=dict(job_id='1a2b6753b03-d253-3b6ce',result=pin(ROOT/'RECOVERY_HELPER_RESULT.original.json'),result_is_incomplete_search_not_absence_evidence=True),interpretation={'colab':'Current account/request lock contention; authenticated=false was initialized before the lock check and is not evidence of an invalid credential. No lock changed or removed.','kaggle':'Current HTTP_ERROR only; no actual HTTP status or body supplied, so do not infer 403, quota exhaustion, or invalid credentials.','scope':'Normal evaluate success is distinct from ready. Both current candidates are not ready. Continue authorized bounded CPU source/research work; no automatic cloud retry.'})
write(ROOT/'RESULT.json',(json.dumps(summary,sort_keys=True,indent=2)+'\n').encode())
files=[pin(p) for p in sorted(ROOT.rglob('*')) if p.is_file() and p.name not in ('PUBLICATION_INDEX.json','READY.json')]
write(ROOT/'PUBLICATION_INDEX.json',(json.dumps({'schema':'repo-audit.cloud-current-readiness.files.v1','members':files},sort_keys=True,indent=2)+'\n').encode())
ready={'schema':'repo-audit.cloud-current-readiness.ready.v1','directory':str(ROOT),'result':pin(ROOT/'RESULT.json'),'publication_index':pin(ROOT/'PUBLICATION_INDEX.json'),'members':len(files),'original_requests_each_same_key_reconciliation_calls':1,'normal_jobs':[r['job_id'] for r in rows],'ready_candidates':0,'status':'COMPLETE_CURRENT_OBSERVATION_NOT_READY','do_not_rewrite_historical_UNKNOWN_or_437':True}
write(ROOT/'READY.json',(json.dumps(ready,sort_keys=True,indent=2)+'\n').encode())
print(json.dumps({'ready':pin(ROOT/'READY.json'),'result':pin(ROOT/'RESULT.json'),'index':pin(ROOT/'PUBLICATION_INDEX.json'),'members':len(files)}))
