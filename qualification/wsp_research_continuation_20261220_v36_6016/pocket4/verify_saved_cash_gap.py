"""Independent saved-data check of the installed source's unresolved-order branch.
Does not import execution software, connect to a broker, or replay any order.
"""
from pathlib import Path
import base64, collections, gzip, hashlib, io, json, math, time
P=Path('/workspace/scratch/601614ff46a5/research_resume21/pocket4_source_execution_journal_20261220_v1')
t=time.process_time()
def sha(b): return hashlib.sha256(b).hexdigest()
def load(p): return json.loads(p.read_bytes())
def original(o):
    assert not o.get('isError')
    return json.loads(o['content'][0]['text'])
config=load(P/'RUNTIME_CONFIG_ORIGINAL_TOOL_RESPONSE.json')['structuredContent']['content'].encode()
assert len(config)==27424 and sha(config)=='b7a5b03e50e294353e4ca3dec6ff37ff38d780aa9750c818d68ca13b45ff23e3'
saved=P/'installed_source/ib_paper_execution_runtime_config.cpp'
assert saved.read_bytes() in (config,config+b'\n')
if saved.read_bytes()!=config: saved.write_bytes(config)
assert saved.read_bytes()==config
chunks=[]; version=None; offset=0
for batch in range(6):
    o=load(P/('FULL_GZIP_NATIVE_READBACK_%d.json'%batch))
    assert o['start_chunk']==batch*8 and len(o['results'])==8
    for result in o['results']:
        c=original(result); b=base64.b64decode(c['data_base64'],validate=True)
        if version is None: version=c['version']
        assert c['version']==version and c['offset']==offset and c['size']==3145299
        assert len(b)<=65536 and sha(b)==c['chunk_sha256']
        offset+=len(b); assert c['next_offset']==offset
        assert c['eof']==(offset==3145299)
        chunks.append(b)
compressed=b''.join(chunks)
assert len(chunks)==48 and len(compressed)==3145299
assert sha(compressed)=='ea79d5efc5d84720cdfb7bf511b4d8b7ecc889c28209add610189cf5f86c8683'
assert (P/'journal.full.original.jsonl.gz').read_bytes()==compressed
cp=original(load(P/'CHECKPOINT_SNAPSHOT_NATIVE_READBACK.json'))
checkpoint=base64.b64decode(cp['data_base64'],validate=True)
assert len(checkpoint)==192 and sha(checkpoint)=='d8cd76d6474bd318bbc30b7be80399fbb017f58cd8ec755bb9f942b17e57b447'
assert (P/'checkpoint.original').read_bytes()==checkpoint
lines=checkpoint.decode().splitlines(); assert len(lines)==2 and lines[0]=='HFXR1'
fields=lines[1].split('|'); assert len(fields)==9
assert 'sha256:'+sha(lines[1].rsplit('|',1)[0].encode())==fields[8]
baseline,observed,delta=map(float,fields[3:6])
assert all(map(math.isfinite,(baseline,observed,delta,baseline+delta)))
assert abs(baseline+delta-observed)<=1e-6
cutoff=int(fields[6]); assert cutoff==1793743883318
account,instrument,currency=fields[:3]
assert instrument=='EUR.USD' and currency=='EUR'
agent='pocket4-paper'; domain='PAPER'; client_id=701
full_hash=hashlib.sha256(); selected=[]; row_count=raw_bytes=0; events=collections.Counter()
with gzip.GzipFile(fileobj=io.BytesIO(compressed),mode='rb') as g:
    for raw in g:
        assert raw.endswith(b'\n')
        row_count+=1; raw_bytes+=len(raw); full_hash.update(raw)
        row=json.loads(raw); events[row['event']]+=1
        if row['ts_ms']>cutoff: selected.append((raw,row))
assert row_count==47519 and raw_bytes==53092563
assert full_hash.hexdigest()=='1ca0aac88a70ba36cac799b2e6b91805f2a08ab2debc5cf0682a8048a04a2e80'
selected_raw=b''.join(raw for raw,row in selected)
assert selected_raw==(P/'journal.after_checkpoint.original.jsonl').read_bytes()
assert len(selected)==12 and sha(selected_raw)=='854ff95a47f7ca88745f89e1c9667b2a1bf1655908f5bc927db51d2e16e79024'
tool_source='agent.tool:'+agent; broker_source='agent:'+agent
filtered=[row for _,row in selected if row['source'] in (tool_source,broker_source)]
assert len(filtered)==5 and all(row['instrument']==instrument for row in filtered)
submissions=[row for row in filtered if row['event'] in ('place_sent','flatten_sent')]
acceptances=[row for row in filtered if row['event']=='broker_order_accepted' and row['source']==broker_source]
executions=[row for row in filtered if row['event']=='broker_execution' and row['source']==broker_source]
statuses=[row for row in filtered if row['event']=='broker_order_status' and row['source']==broker_source]
assert len(submissions)==len(acceptances)==len(statuses)==1 and len(executions)==0
s,a,st=submissions[0],acceptances[0],statuses[0]
submission_checks={
    'tool_source':s['source']==tool_source, 'nonnegative_order_id':s['order_id']>=0,
    'trace_nonempty':bool(s['trace_id']), 'account':s['account']==account,
    'domain':s['execution_domain']==domain, 'strategy':s['strategy']=='agent-native',
    'instrument_nonempty':bool(s['instrument']), 'correlation_nonempty':bool(s['venue_correlation_id']),
    'positive_finite_quantity':math.isfinite(s['qty']) and s['qty']>0,
}
acceptance_checks={
    'order_identity':a['order_id']==s['order_id'],
    'command_identity':not a['req_id'] or not s['req_id'] or a['req_id']==s['req_id'],
    'optional_correlation':not a['venue_correlation_id'] or a['venue_correlation_id']==s['venue_correlation_id'],
    'trace':a['trace_id']==s['trace_id'], 'account':a['account']==account,
    'strategy':a['strategy']=='agent-native','domain':a['execution_domain']==s['execution_domain'],
    'instrument':a['instrument']==s['instrument'],'side':a['side']==s['side'],
    'finite_equal_quantity':math.isfinite(a['qty']) and a['qty']==s['qty'],
    'service_epoch_nonempty':bool(a['broker_service_epoch']),
    'connection_epoch_nonzero':a['broker_connection_epoch']!=0,
    'acceptance_no_later_than_send':a['ts_ms']<=s['ts_ms'],
    'acceptance_within_5000ms':s['ts_ms']-a['ts_ms']<=5000,
}
assert all(submission_checks.values()) and all(acceptance_checks.values())
assert st['order_id']==s['order_id'] and st['status']=='PreSubmitted'
assert st['qty']==st['price']==0 and st['broker_remaining_quantity']==s['qty']
assert a['broker_client_id']==st['broker_client_id']==client_id
assert not any(row['status'] in ('Cancelled','ApiCancelled') for row in statuses)
sources={}
for name,expected in {
    'ib_paper_fx_cash_restart_catchup.cpp':'ec1a2a010af230b3b166ac4c8c1926c53647eb92244a940267cdfca2f8f0e916',
    'ib_paper_execution_runtime_state.cpp':'1f9801d0acac0b654cff244d9e58cf9569f60198145e9735032e522a834361ff',
    'ib_paper_execution_runtime_config.cpp':'b7a5b03e50e294353e4ca3dec6ff37ff38d780aa9750c818d68ca13b45ff23e3',
}.items():
    b=(P/'installed_source'/name).read_bytes(); assert sha(b)==expected
    sources[name]={'bytes':len(b),'sha256':expected}
public={
    'schema':'hepta.pocket4.saved-cash-gap-source-diagnosis.v1',
    'status':'UNRESOLVED_ACCEPTED_ORDER_BRANCH_IDENTIFIED_IN_PINNED_DATA',
    'installed_source_commit':'9682ccade08f936c1ffe48952e3036d06244a684',
    'journal_complete_rows':row_count,'journal_complete_bytes':raw_bytes,'journal_sha256':full_hash.hexdigest(),
    'all_48_normal_native_chunks_verified':True,'after_checkpoint_rows':12,
    'after_source_filter_rows':5,'submission_count':1,'acceptance_count':1,
    'execution_count_after_checkpoint':0,'status_count':1,'last_order_status':'PreSubmitted',
    'valid_zero_fill_cancellation_count':0,'all_submission_predicates':submission_checks,
    'all_acceptance_predicates':acceptance_checks,'acceptance_before_send_ms':s['ts_ms']-a['ts_ms'],
    'zero_reported_fill_and_full_remaining_in_last_status':True,
    'source_branch':'accepted && completedOrders absent && zeroFillCancellations absent',
    'matching_live_error':'IB_FX_CASH_RESTART_CATCHUP_EXECUTION_INVALID',
    'diagnostic_kind':'saved-data predicate verification against pinned source; not installed C++ execution',
    'external_broker_actual_fill_or_cancel_status':'UNKNOWN; no terminal evidence in this local snapshot',
    'safe_next_step':'obtain authoritative read-only broker completion evidence and use the supported reconciliation procedure',
    'weight_edit_can_supply_missing_broker_evidence':False,
    'new_model_forwards':0,'broker_calls':0,'runtime_state_writes':0,'service_control_calls':0,
    'source_pins':sources,'cpu_seconds':time.process_time()-t,
}
with (P/'SAVED_CASH_GAP_SOURCE_DIAGNOSIS_PUBLIC.json').open('x') as f:
    json.dump(public,f,indent=2,sort_keys=True);f.write('\n')
print(json.dumps(public,ensure_ascii=False))
