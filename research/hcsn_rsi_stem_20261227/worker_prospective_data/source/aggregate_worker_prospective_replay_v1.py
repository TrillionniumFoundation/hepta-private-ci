"""Post-finalization source-chain and aggregate audit; never changes a cohort."""
from pathlib import Path
from zoneinfo import ZoneInfo
from datetime import datetime, timezone
import collections, hashlib, json, os
import numpy as np

ROOT=Path('/home/alex/hcsn_stem49878/worker_observer_v1/replay_20261227_v1')

def sha_file(path):
    h=hashlib.sha256()
    with Path(path).open('rb') as f:
        for b in iter(lambda:f.read(1048576),b''):h.update(b)
    return h.hexdigest()

def canonical(value):
    return json.dumps(value,sort_keys=True,separators=(',',':'),allow_nan=False).encode()

def quantiles(values):
    values=np.asarray(values,np.float64)
    if not len(values):return {'count':0,'quantiles':None}
    assert np.isfinite(values).all()
    return {'count':len(values),'quantiles':dict(zip(('minimum','p25','median','p75','p95','maximum'),map(float,np.quantile(values,[0,.25,.5,.75,.95,1]))))}

def cohort_statistics(z,mask):
    n=int(mask.sum())
    if not n:return {'rows':0,'unique_input_vectors':0,'unique_request_groups':0,'duration_ms':quantiles([]),'nonzero_exits':0}
    _,input_counts=np.unique(z['features_raw'][mask],axis=0,return_counts=True)
    _,group_counts=np.unique(z['request_group_id'][mask],return_counts=True)
    classes=np.argmax(z['features_raw'][mask,:8],axis=1)
    return {
        'rows':n,'unique_input_vectors':len(input_counts),'input_repeated_presentations_above_one':int(n-len(input_counts)),
        'maximum_presentations_per_identical_input':int(input_counts.max()),
        'unique_request_groups':len(group_counts),'maximum_presentations_per_request_group':int(group_counts.max()),
        'executable_class_counts':{name:int((classes==i).sum()) for i,name in enumerate(('python','shell','build_tool','repository_tool','filesystem_inspection','system_tool','other_language_runtime','hepta_binary'))},
        'duration_ms':quantiles(z['duration_ms'][mask]),'nonzero_exits':int(z['exit_nonzero'][mask].sum()),
        'start_first_seen_after_producer_start_ms':quantiles(z['start_observed_wall_unix_ns'][mask]/1e6-z['producer_start_unix_ms'][mask]),
        'confirmed_label_after_producer_terminal_ms':quantiles(z['label_observed_wall_unix_ns'][mask]/1e6-z['producer_terminal_unix_ms'][mask])}

def main():
    os.umask(0o077)
    protocol=json.loads((ROOT/'protocol.json').read_text());freeze=json.loads((ROOT/'freeze_receipt.json').read_text())
    dataset=ROOT/'worker_prospective_replay_v1.npz';manifest=json.loads(dataset.with_suffix('.manifest.json').read_text())
    verification=json.loads(dataset.with_suffix('.verification.json').read_text())
    assert verification['verified'] and sha_file(dataset)==manifest['dataset_sha256']==verification['dataset_sha256']
    capture=Path(protocol['capture_dir']);summary=json.loads((capture/'summary.json').read_text());source=capture/'events.jsonl'
    assert sha_file(source)==summary['events_sha256']==manifest['source_events_sha256']
    chain='0'*64;previous=-1;prefix=hashlib.sha256();byte_count=0;event_counts=collections.Counter();terminal_counts=collections.Counter()
    first=None;last=None;future_source_starts=0;future_start_reasons=collections.Counter()
    with source.open('rb') as f:
        for i,line in enumerate(f,1):
            r=json.loads(line);record=r.pop('record_sha256')
            assert r['sequence']==i and r['previous_record_sha256']==chain and hashlib.sha256(canonical(r)).hexdigest()==record
            if summary['gap_free_duration_complete']:assert r['observer_monotonic_ns']>=previous
            previous=r['observer_monotonic_ns'];chain=record;byte_count+=len(line)
            if byte_count<=freeze['prefix_complete_bytes']:prefix.update(line)
            event_counts[r['event']]+=1
            if first is None:first=r
            last=r
            if r['event']=='terminal_observed':terminal_counts[r['disposition']]+=1
            if r['event']=='start_observed' and r['sequence']>freeze['observer_sequence_exclusive_cutoff'] and r['observer_monotonic_ns']>freeze['freeze_monotonic_ns']:
                future_source_starts+=1;future_start_reasons.update(r['ineligible_reasons'])
    assert first['event']=='coverage_start' and last['event']=='coverage_end'
    assert chain==summary['final_chain_sha256'] and i==summary['event_records'] and byte_count==summary['events_bytes']
    assert prefix.hexdigest()==freeze['prefix_complete_sha256'] and future_source_starts==manifest['rows']
    ny=lambda ns:datetime.fromtimestamp(ns/1e9,timezone.utc).astimezone(ZoneInfo('America/New_York')).isoformat()
    with np.load(dataset,allow_pickle=False) as z:
        primary=z['duration_mask'];secondary=z['new_group_mask'];measured=z['measurement_mask'];n=len(primary)
        result={
            'schema':'hepta.worker.prospective.source-and-aggregate-audit.v1',
            'source_chain_independently_verified':True,'prefix_before_freeze_unchanged':True,'final_duration_complete':bool(summary['gap_free_duration_complete']),
            'source_total_records':i,'source_bytes':byte_count,'source_event_counts':dict(event_counts),
            'whole_capture_terminal_dispositions_including_excluded_prefix':dict(terminal_counts),
            'capture_start_New_York':ny(first['observer_wall_unix_ns']),'capture_end_New_York':ny(last['observer_wall_unix_ns']),
            'frozen_replay_cutoff_New_York':ny(freeze['freeze_wall_unix_ns']),
            'freeze_monotonic_ns':freeze['freeze_monotonic_ns'],'exclusive_start_sequence_cutoff':freeze['observer_sequence_exclusive_cutoff'],
            'post_cutoff_start_rows':n,'physically_measured_normal_rows':int(measured.sum()),'unknown_or_censored_rows':int((~measured).sum()),
            'primary':cohort_statistics(z,primary),'secondary_new_request_group':cohort_statistics(z,secondary),
            'outcome_dispositions_after_cutoff':dict(collections.Counter(v.decode() for v in z['disposition'])),
            'post_cutoff_START_ineligibility_reason_counts_not_mutually_exclusive':dict(future_start_reasons),
            'all_row_exclusion_flags_not_mutually_exclusive':{
                'not_observer_candidate':int((~z['observer_candidate']).sum()),'invalid_input':int((~z['input_valid']).sum()),
                'historical_physical_execution_overlap':int(z['historical_train_or_development_execution_overlap'].sum()),
                'unknown_or_censored_label':int((~measured).sum()),
                'measured_but_not_primary':int((measured&~primary).sum())},
            'old_worker_test_overlap':'unknown_not_inspected','all_old_worker_test_arrays_or_labels_read':False,
            'models_run_by_this_audit':0,'cohort_changed':False,'new_weights_fit':False,
            'population':'Newly observed Pocket4 worker executions during this research window; may include research and coordinator operations. Command/task contents were not used to select or classify cases.',
            'interpretation':'Conditional supervisor wall elapsed and qualified nonzero process exit only. Independent future physical executions do not imply independent requests, task families, or feature vectors. Offline first-seen observation replay, not online or prelaunch model prediction.',
            'sources':{str(p):{'bytes':p.stat().st_size,'sha256':sha_file(p)} for p in (Path(__file__),ROOT/'protocol.json',ROOT/'freeze_receipt.json',capture/'summary.json',source,dataset,dataset.with_suffix('.manifest.json'),dataset.with_suffix('.verification.json'))}}
    target=ROOT/'worker_prospective_replay_v1.aggregate.json'
    with target.open('x') as f:json.dump(result,f,indent=2,allow_nan=False);f.write('\n');f.flush();os.fsync(f.fileno())
    print(json.dumps({'aggregate_path':str(target),'sha256':sha_file(target),'primary_rows':result['primary']['rows'],'secondary_rows':result['secondary_new_request_group']['rows']}))

if __name__=='__main__':main()
