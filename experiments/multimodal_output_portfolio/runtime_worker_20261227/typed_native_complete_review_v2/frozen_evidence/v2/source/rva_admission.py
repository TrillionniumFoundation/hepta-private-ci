"""Pinned successful original Runtime and root archive-array audit admission."""
from pathlib import Path
import hashlib,zipfile
import rva_common as c

def admit(root,source,a):
    source_raw=(source/'SOURCE_MANIFEST.json').read_bytes();c.check('frozen audit MF',hashlib.sha256(source_raw).hexdigest()==a.source_manifest)
    mf=c.parse(source_raw);actual={p.relative_to(source).as_posix() for p in source.rglob('*') if p.is_file()}
    c.check('frozen audit source set',actual==set(mf['files'])|{'SOURCE_MANIFEST.json'})
    for name,pin in mf['files'].items():c.read(source/name,pin,1<<20)
    raw=(root/'INPUT_BINDING.json').read_bytes();c.check('input binding bytes',hashlib.sha256(raw).hexdigest()==a.input_sha256);b=c.parse(raw)
    original={}
    # Prior failed independent audit is retained as FAILED; not scientific failure.
    for name,pin in b['local_inputs'].items():original[name]=c.parse(c.read(root/name,pin,2<<20))
    c.normal(*(original['inputs/'+n] for n in ('NORMAL_REQUEST.json','NORMAL_START.tool.json','NORMAL_STATUS.tool.json','NORMAL_LOGS.tool.json')),b['original_normal_job'])
    prior=b['prior_readonly_failure'];status=c.unwrap(original['inputs/PRIOR_STATUS.tool.json']);logs=c.unwrap(original['inputs/PRIOR_LOGS.tool.json'])
    c.check('prior readonly failed original preserved',status['job_id']==prior['job'] and status['state']=='failed' and status['exit_code']==1 and status['output_complete'] and status['output_durable'] and not status['timed_out'] and logs['job_id']==prior['job'])
    for stream in ('stdout','stderr'):
        row=logs[stream];raw0=bytes.fromhex(row['bytes_hex']);c.check('prior failed full '+stream,row['offset']==0 and row['eof'] and row['next_offset']==row['size']==len(raw0) and status['log_bytes'][stream]=={'seen':len(raw0),'stored':len(raw0)})
    c.read(prior['archive']['path'],{k:prior['archive'][k] for k in ('bytes','sha256')},1<<20)
    with zipfile.ZipFile(prior['archive']['path']) as z:
        names0=z.namelist();m0=c.parse(z.read('FILE_MANIFEST.json'))['files'];c.check('prior all25 archived members',len(names0)==25 and len(set(names0))==25 and set(names0)==set(m0)|{'FILE_MANIFEST.json'})
        for n in names0:
            data=z.read(n)
            if n!='FILE_MANIFEST.json':c.check('prior archived '+n,c.identity(data)==m0[n])
        f0=c.parse(z.read('FAILURE.json'));c.check('exact prior ABI failure',f0==original['inputs/PRIOR_FAILURE.original.json'] and f0['message']=='Readonly check: scalar coefficient/increment originals 2')
        for n in ('FAILURE.json','PROCESS.json','FILE_MANIFEST.json'):c.put(c.OUT/'prior_readonly_failed'/n,z.read(n))
    qreq=c.unwrap(original['inputs/READONLY_V2_REQUEST.tool.json'])
    c.normal(qreq,*(original['inputs/'+n] for n in ('READONLY_V2_START.tool.json','READONLY_V2_STATUS.tool.json','READONLY_V2_LOGS.tool.json')),b['inherited_archive_audit_normal_job'])
    accepted=original['inputs/ROOT_SUCCESS_V3_ARCHIVE_AND_ARRAY_READBACK.json']
    c.check('accepted archive array audit scope',accepted['passed'] and accepted['all_member_SHA_CRC_EOF'] and accepted['all_array_original_bytes_and_domains_checked'] and accepted['outer_members']==154 and accepted['inner_members']==26 and accepted['arrays']==682 and accepted['gradient_words']==829263 and accepted['independently_checked_ACK_groups']==64 and accepted['original_normal_job_id']==b['original_normal_job'] and accepted['audit_normal_job_id']==b['inherited_archive_audit_normal_job'])
    dispatch=original['inputs/DISPATCH_RESULT.json'];science=Path(dispatch['worker_output'])/'science'
    c.check('fixed explicit original output',str(science)==b['science_root'] and dispatch['passed'] and dispatch['native_receipt_matches_intent'] and dispatch['authority']=='DENY_ALL')
    docs={}
    names=('ACTUAL_COUNTS.json','ACTUAL_COUNTS_FINALLY.json','GROUP_CLOSE_RETURN.json','FINAL_CALL_INDEX.json','NUMERICAL_RESULT.json','RESULT.json','BODY_RETURN.original.json','FINAL_STATUS.json','TYPED_READBACK.json','PROCESS.json','PROFILE.original.json','BUILD_BINDING.json','SOURCE_BEFORE.json','SOURCE_AFTER.json','ENVIRONMENT_BEFORE.json','ENVIRONMENT_AFTER.json','NATIVE_STARTS.original.json','ARCHIVE_RECEIPT.json','RUNTIME_PARENT.original.json','RETENTION_TIMING.json')
    for name in names:
        pin=dispatch['artifacts'][name];raw=c.read(science/name,pin);docs[name]=c.parse(raw);c.put(c.OUT/'originals'/name,raw)
    count=docs['ACTUAL_COUNTS.json'];index=docs['FINAL_CALL_INDEX.json'];numerical=docs['NUMERICAL_RESULT.json'];result0=docs['RESULT.json'];profile=docs['PROFILE.original.json'];close=docs['GROUP_CLOSE_RETURN.json']
    c.check('original science success unchanged',result0['passed'] is True and result0['errors']==[] and result0['mode']=='retained-ndu-vjp' and result0['authority']=='DENY_ALL' and result0['actual_hard_quality_claimed'] is False and docs['FINAL_STATUS.json']['status']=='COMPLETE' and docs['FINAL_STATUS.json']['all_originals_archived'])
    c.check('same complete body and numeric result',result0['body']==docs['BODY_RETURN.original.json'] and result0['body']['result']['numerical']==numerical and result0['body']['counts']==count and result0['body']['new_scientific_entry_executed'] and result0['body']['result']['model_calls']=={'dynamic_tree':1,'static_tree':0,'whole_graph_vjp':1})
    c.check('610 original actual recorded durable calls',count==docs['ACTUAL_COUNTS_FINALLY.json']==index['counts'] and count['actual_returned_calls']==count['recorded_return_calls']==count['durable_return_calls']==610 and count['last_call_id']==821 and not any(count[x] for x in ('logging_errors','open_call_ids','pending_return_ids','actual_returned_without_complete_capture_ids')) and index['actual_returned_ids']==index['recorded_ids']==index['durable_ids'] and len(index['calls'])==610)
    c.check('all original calls succeeded',sum(v['returned'] for v in count['calls'].values())==610 and all(v['returned']==v['attempted']==v['requested'] and v['failed']==v['refused_before_call']==0 for v in count['calls'].values()))
    c.check('original measured primitive counts',count['measured_after_complete_append']=={'c0_scalar_forwards_returned':20,'c0_scalar_reverses_returned':20,'qvi_step_examples_returned':640,'complete_head_examples_returned':42,'complete_tree_examples_returned':2})
    sb=docs['SOURCE_BEFORE.json'];sa=docs['SOURCE_AFTER.json']
    c.check('actual original source before after',sa['unchanged'] and sa['before']==sa['after']==sb and sb['mode']=='retained-ndu-vjp' and sb['scientific']['manifest']==profile['scientific_source_manifest'] and sb['worker']==profile['worker_files'])
    sr=Path(profile['scientific_source_root']);pyroot=sr.parent/'python';module_pins={}
    for name,pin in sb['scientific']['files'].items():c.read(sr/name,pin,2<<20);module_pins[str(sr/name)]=pin
    c.read(sr/'SOURCE_MANIFEST.json',sb['scientific']['manifest'])
    for name,pin in sb['worker'].items():c.read(pyroot/name,pin)
    registry_raw=c.read(sr/'TYPED_REGISTRY.json',b['registry_pin']);registry=c.parse(registry_raw)
    c.check('same original typed registry',registry==c.parse((source/'TYPED_REGISTRY.original.json').read_bytes()))
    for name,pin in b['reader_original_pins'].items():c.check('qualified original reader '+name,mf['files']['vendor/'+name]==pin and sb['scientific']['files']['group/'+name]==pin)
    journal=science/'records/RETURNS.frames';journal_pin=dispatch['artifacts']['records/RETURNS.frames'];before_journal=c.stream_identity(journal,journal_pin)
    marker_raw=c.read(science/'records/GROUP_CLOSE.json',dispatch['artifacts']['records/GROUP_CLOSE.json']);c.check('same original complete close marker',c.parse(marker_raw)==close)
    c.check('64 fully closed groups',close['captures_durable']==close['captures_recorded']==1111 and close['events_durable']==close['events_recorded']==322 and close['frontier']==index['group_frontier'] and close['frontier']['groups_acknowledged']==64 and close['frontier']['closed'] and close['frontier']['open_frame'] is None and close['frontier']['pending_complete_frames']==[] and close['error'] is None and not close['storage_failed'])
    return b,mf,dispatch,science,docs,accepted,registry,module_pins,before_journal
