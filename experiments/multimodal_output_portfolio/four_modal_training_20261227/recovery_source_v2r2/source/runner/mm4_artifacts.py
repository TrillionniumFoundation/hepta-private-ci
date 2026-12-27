"""Source/normal admission and streaming preservation; never marker-only pass."""
import gc,hashlib,json,re,resource
from pathlib import Path
from actor72_io import read,record,save,manifest,relative,identity
from mm4_archive import verify_archive,preserve

HEX=re.compile('[0-9a-f]{64}\\Z')

def descriptor(row,cap):
    if (type(row) is not dict or set(row)!={'name','bytes','sha256'}
        or type(row['bytes']) is not int or not 0<=row['bytes']<=cap
        or type(row['sha256']) is not str or HEX.fullmatch(row['sha256']) is None):
        raise ValueError('Complete original descriptor')
    relative(row['name']);return row

def checked(root,row,cap):
    descriptor(row,cap)
    return read(Path(root)/row['name'],cap,{k:row[k] for k in ('bytes','sha256')})

def admit_sources(source,source_sha,required_pins):
    files=manifest(source,'SOURCE_MANIFEST.json',source_sha)
    if type(required_pins) is not dict or not required_pins:raise ValueError('Pinned numerical/storage closure')
    for name,pin in required_pins.items():
        if files.get(name)!=pin:raise ValueError('Required unchanged source differs: '+name)
    return {'source_manifest_sha256':source_sha,'files':files,
        'all_source_bytes_verified':True,'target_or_model_data_read':False}

def source_after(source,before):
    files=manifest(source,'SOURCE_MANIFEST.json',before['source_manifest_sha256'])
    if files!=before['files']:raise ValueError('Complete source closure changed')
    return {'source_manifest_sha256':before['source_manifest_sha256'],'files':files,'unchanged':True}

def _tool(raw):
    row=json.loads(raw)
    if row.get('isError') is not False or len(row['content'])!=1 or row['content'][0]['type']!='text':
        raise ValueError('Successful actual normal tool original')
    return json.loads(row['content'][0]['text'])

def admit_normal(originals,*,expected_job,expected_request):
    """Caller retains these exact tool originals before interpretation."""
    if type(originals) is not dict or set(originals)!={'request','start','status','logs'}:
        raise ValueError('Four complete normal originals')
    if any(type(v) is not bytes for v in originals.values()):raise TypeError('Original UTF8 bytes')
    request=json.loads(originals['request']);start=_tool(originals['start'])
    status=_tool(originals['status']);logs=_tool(originals['logs'])
    if (request!=expected_request or start['job']['id']!=expected_job or status['job_id']!=expected_job
        or logs['job_id']!=expected_job or start['launch']['ok'] is not True
        or status['state']!='succeeded' or status['exit_code']!=0
        or any(status[k] is not True for k in ('output_complete','output_durable','terminal_publication_confirmed'))
        or any(status[k] is not False for k in ('automatic_retry','cancelled','timed_out'))):
        raise ValueError('Actual complete successful normal job')
    for k in ('args','cwd','executable','host','idempotency_key'):
        if start['job'][k]!=request[k]:raise ValueError('Exact actual request: '+k)
    streams={}
    for name in ('stdout','stderr'):
        item=logs[name];raw=bytes.fromhex(item['bytes_hex'])
        if (item['offset']!=0 or item['next_offset']!=item['size'] or item['size']!=len(raw)
            or item['eof'] is not True or raw!=item['text'].encode('utf8')
            or status['log_bytes'][name]!={'seen':len(raw),'stored':len(raw)}
            or status['log_synced'][name] is not True or status['log_errors'][name] is not None
            or status['log_truncated'][name] is not False):
            raise ValueError('Full original normal stream '+name)
        streams[name]={'bytes':len(raw),'sha256':hashlib.sha256(raw).hexdigest()}
    return {'passed':True,'job_id':expected_job,'streams':streams,
        'originals':{k:identity(v) for k,v in originals.items()},
        'source_receipt_and_full_archives_separately_required':True,
        'unobserved_launch_history_not_reclassified':True}

def verify_phase(reference,*,source_sha,expected_root,expected_named,expected_kind,expected_split_role=None):
    """Original closed controls and whole journal; no target or numerical replay."""
    root=Path(expected_root)
    if (reference.get('schema')!='ndu.modal4.phase-reference.v1'
        or reference['phase_root']!=str(root) or reference['source_manifest_sha256']!=source_sha
        or reference['kind']!=expected_kind or reference.get('split_role')!=expected_split_role
        or reference['counts']['named_calls']!=expected_named
        or reference['storage_success_only'] is not True
        or reference['actual_source_process_normal_and_archives_still_required'] is not True):
        raise ValueError('Explicit current source/profile phase reference')
    index=json.loads(checked(root,reference['logical_index'],16<<20))
    close=json.loads(checked(root,reference['group_close'],8<<20))
    rb=json.loads(checked(root,reference['readback'],16<<20))
    prefix=json.loads(read(root/'FINAL_PREFIX.json',16<<20))
    if (prefix['failed'] or prefix['first_failure'] is not None or prefix['open_calls']
        or close['status']!='ACKNOWLEDGED_COMPLETE' or close['error'] is not None
        or close['storage_failed'] or close['pending_capture_names'] or close['pending_content_records']
        or close['pending_array_cache_entries'] or close['failed_frames_recorded']
        or close['captures_recorded']!=close['captures_durable']
        or close['frontier']['completed_frames']!=close['frontier']['durable_frames']):
        raise ValueError('No failed or unacknowledged tail')
    journal=reference['journal'];descriptor(journal,3<<30)
    actual=record(root/journal['name'],3<<30)
    if actual!={k:journal[k] for k in ('bytes','sha256')} or actual!={k:close['file'][k] for k in ('bytes','sha256')}:
        raise ValueError('Whole original journal and actual close identity')
    n=reference['counts']['logical_returns']
    if (rb['passed'] is not True or rb['phase_id']!=reference['phase_id'] or rb['kind']!=expected_kind
        or rb['named_calls']!=expected_named or rb['logical_returns']!=n or len(index['entries'])!=n
        or len(rb['all_complete_typed_originals'])!=n or prefix['entries']!=index['entries']
        or any(v!=n for v in index['actual'].values())
        or any(not all(e[k] for k in ('recorded','data_durable','ack_returned')) for e in index['entries'])
        or close['captures_durable']!=reference['counts']['physical_captures']
        or close['frontier']['durable_frames']!=reference['counts']['frames']):
        raise ValueError('Actual complete logical/physical readback and count convergence')
    if expected_kind in ('full','direct'):
        seal=json.loads(checked(root,reference['payload_seal'],16<<20))
        b,p=(48,192) if expected_kind=='full' else (32,128)
        if (seal['verified'] is not True or seal['kind']!=expected_kind
            or (expected_split_role!='score_saved' and seal['phase_id']!=reference['phase_id'])
            or seal['bundles']!=b
            or seal['payloads']!=p or seal['full_original_payloads_read']!=p
            or seal!=rb['payload_seal'] or rb['complete_original_comparison']['comparison']['passed'] is not True):
            raise ValueError('Full actual hard byte seal and endpoint return identity')
    if expected_split_role=='score_saved':
        require_saved_generation(reference.get('saved_generation'),{'source_manifest_sha256':source_sha,
            'observation_identities':tuple(seal['observations'])})
    return {'phase_id':reference['phase_id'],'named_calls':expected_named,'kind':expected_kind,
        'split_role':expected_split_role,
        'journal':actual,'logical_returns':n,'physical_captures':close['captures_durable'],
        'source_process_and_archives_still_required':True}

def complete_stage(stage,normal,process,source_after_return,science_receipt,outer_receipt,phases,
                   *,source_sha,roots,science_root,science_zip,outer_root,outer_zip,
                   science_archive_pin,outer_archive_pin,science_cap,outer_cap):
    if (stage not in ('A','B') or normal.get('passed') is not True
        or process['status']!='PASSED' or process['error'] is not None or process['finalization_errors']
        or source_after_return['unchanged'] is not True
        or source_after_return['source_manifest_sha256']!=source_sha):
        raise ValueError('Actual normal/process/sourceafter before stage admission')
    for receipt in (science_receipt,outer_receipt):
        if receipt['passed'] is not True or receipt['error'] is not None or receipt['finalization_errors']:
            raise ValueError('Complete actual science/outer receipts')
    plan=({'inputs':('training',74,None),'baseline_generation':('full',1028,'generation_only')}
        if stage=='A' else {'targets':('training',22,None),'baseline_score':('full',463,'score_saved'),
            'training':('training',59,None),'shared':('full',1491,None),
            'direct':('direct',749,None),'summary':('training',1,None)})
    if set(phases)!=set(plan) or set(roots)!=set(plan):raise ValueError('Exact split-stage phase set')
    admitted=[verify_phase(phases[k],source_sha=source_sha,expected_root=roots[k],
        expected_kind=v[0],expected_named=v[1],expected_split_role=v[2]) for k,v in plan.items()]
    a=verify_archive(science_root,science_zip,science_archive_pin,science_cap)
    b=verify_archive(outer_root,outer_zip,outer_archive_pin,outer_cap)
    return {'schema':'ndu.modal4.completed-stage-admission.v1','passed':True,'stage':stage,
        'normal':normal,'source_manifest_sha256':source_sha,'phases':admitted,
        'named_calls':1102 if stage=='A' else 2785,
        'new_hard_bundles':48 if stage=='A' else 80,'new_hard_payloads':192 if stage=='A' else 320,
        'native_LINEARIZE':0 if stage=='A' else 16,'physical_ticks':256,
        'science_archive':a,'outer_archive':b,'development_fit_only':True,
        'new_target_or_numerical_calls_by_admission':0,'no_automatic_adoption':True}


def require_saved_generation(proof,admission):
    """Check the output of admit_generation, not an operator-supplied success bit."""
    # A retains its original source identity; only an explicit
    # verified consumer revision can admit it under a different current MF.
    compatible = type(proof) is dict and proof.get('source_manifest_sha256') == admission['source_manifest_sha256']
    if not compatible and type(proof) is dict:
        from mm4_recovery import require_consumer_bridge
        compatible = require_consumer_bridge(proof, admission)
    if (type(proof) is not dict or proof.get('schema')!='ndu.modal4.admitted-generation.v1'
        or proof.get('passed') is not True or not compatible
        or proof['stage_admission']['passed'] is not True or proof['stage_admission']['stage']!='A'
        or proof['stage_admission']['named_calls']!=1102
        or proof['stage_admission']['new_hard_payloads']!=192
        or proof['stage_admission']['native_LINEARIZE']!=0
        or proof['stage_admission']['normal']['passed'] is not True
        or proof['payload_readback']['verified'] is not True
        or proof['payload_readback']['payloads']!=192
        or proof['payload_readback']['full_original_payloads_read']!=192
        or tuple(proof['payload_readback']['observations'])!=tuple(admission['observation_identities'])
        or proof['full_typed_readback_passed'] is not True):
        raise ValueError('Complete prior source/normal/archives/typed192 admission')
    for k in ('cohort_identity','base_identity','actuator_identity','kernel_identity','critic_identity'):
        if k in admission and proof[k]!=admission[k]:raise ValueError('Prior generation identity differs: '+k)
    for name in ('science_archive','outer_archive'):
        if proof['stage_admission'][name]['full_member_sha_and_eof_crc_checked'] is not True:
            raise ValueError('Prior whole archive proof missing')
    return proof


def admit_generation(actual_result,stage_arguments,*,audit_root):
    """Source-bound Stage A is fully re-read before restoration or target release.

    stage_arguments are the actual normal/process/sourceafter/archives supplied
    to complete_stage, with their original bytes admitted by the outer caller.
    No target file or numerical entry is touched here.
    """
    from mm4_readback import Session,read_all,receipt_matches
    stage=complete_stage('A',**stage_arguments)
    source_sha=stage_arguments['source_sha'];root=Path(stage_arguments['roots']['baseline_generation'])
    if (actual_result.get('schema')!='ndu.modal4.stage-a.result.v2'
        or actual_result['source_manifest_sha256']!=source_sha
        or actual_result['actual_named_calls']!=1102
        or actual_result['actual_calls_by_phase']!={'inputs':74,'baseline_generation':1028}
        or actual_result['hard_payloads']!=192 or actual_result['hard_bundles']!=48
        or actual_result['new_target_descriptor_payload_reads']!=0 or actual_result['native_calls']!=0
        or actual_result['training_updates']!=0
        or actual_result['phase_references']!=stage_arguments['phases']
        or actual_result['handoff_label']!='mm4.stage_a.complete_generation_return'):
        raise ValueError('Exact completed zero-target initial generation result')
    ref=actual_result['phase_references']['baseline_generation']
    index=json.loads(checked(root,ref['logical_index'],16<<20))
    rb=json.loads(checked(root,ref['readback'],16<<20))
    prefix=json.loads(read(root/'FINAL_PREFIX.json',16<<20))
    seal=json.loads(checked(root,ref['payload_seal'],16<<20));entries=tuple(index['entries'])
    candidates=[e for e in entries if e['label']==actual_result['handoff_label']]
    if len(candidates)!=1 or not receipt_matches(actual_result['handoff_receipt'],candidates[0],ref['phase_id']):
        raise ValueError('Unique original full handoff capture and actual ACK')
    typed=read_all(root/'records',entries,phase_id=ref['phase_id'],kind='full',
        ledger=prefix['ledger'],expected_named=1028,expected_work=ref['counts']['work'],
        payload_seal=seal,complete_comparison=rb['complete_original_comparison'],split_role='generation_only')
    audit=Path(audit_root);audit.mkdir(parents=False,exist_ok=False)
    pin=save(audit/'COMPLETE_A_TYPED_READBACK.json',typed)
    proof={'schema':'ndu.modal4.admitted-generation.v1','passed':True,
        'source_manifest_sha256':source_sha,'phase_root':str(root),'phase_reference':ref,
        'stage_admission':stage,'payload_readback':seal,'handoff_entry':candidates[0],
        'journal':typed['journal'],'full_typed_readback_passed':typed['passed'],
        'typed_audit':{'path':str(audit/'COMPLETE_A_TYPED_READBACK.json'),**pin},
        'generation_identity':actual_result['generation_identity'],
        **{k:actual_result[k] for k in ('cohort_identity','base_identity','actuator_identity','kernel_identity','critic_identity')},
        'observation_identities':actual_result['observation_identities'],
        'extra_readonly_work_not_scientific_calls':True,'new_target_or_model_calls':0}
    require_saved_generation(proof,dict(proof,observation_identities=actual_result['observation_identities']))
    save(audit/'GENERATION_ADMISSION.json',proof)
    return proof


def restore_generation(proof,*,classes=None):
    """Return exact admitted live handoff and full word-comparison report."""
    from mm4_readback import Session
    from mm4_typed import admitted_classes
    require_saved_generation(proof,proof)
    report_raw=read(proof['typed_audit']['path'],16<<20,
        {k:proof['typed_audit'][k] for k in ('bytes','sha256')})
    if json.loads(report_raw)['passed'] is not True:raise ValueError('Actual independent typed audit original')
    session=Session(Path(proof['phase_root'])/'records');view=None
    try:
        if {k:session.index[k] for k in ('bytes','sha256')}!=proof['journal']:
            raise ValueError('Exact whole admitted original journal')
        view=session.view(proof['handoff_entry'])
        restored,report=view.restore_live(admitted_classes() if classes is None else classes)
        # The original root fields and identity strings are restored as words.
        # This is not resealing an owner or a new forward/native computation.
        if (type(restored) is not dict or restored.get('schema')!='ndu.modal4.stage-a.live-handoff.v2'
            or restored['source_manifest_sha256']!=proof['source_manifest_sha256']
            or restored['generation_close']['identity']!=proof['generation_identity']
            or restored['new_target_descriptor_payload_reads']!=0 or restored['new_native_calls']!=0):
            raise ValueError('Actual restored public generation handoff binding')
        return restored,dict(report,original_capture=proof['handoff_entry']['capture'],
            original_journal=proof['journal'],source_manifest_sha256=proof['source_manifest_sha256'],
            actual_normal_job_id=proof['stage_admission']['normal']['job_id'],
            additional_readonly_work_only=True,new_target_reads=0)
    finally:
        if view is not None:view.close()
        session.close()


def complete_run(*args,**kwargs):
    raise ValueError('Two independently admitted stages are required; no monolithic success shortcut')


def archive_after_release(root,archive,cap,release):
    """Caller clears its own large locals. No fake guarantee of Python RSS."""
    if not callable(release):raise TypeError('Explicit caller graph/cache release')
    returned=release()
    # The release return is retained before interpreting optional diagnostics.
    save(Path(root)/'CALLER_RELEASE_RETURN.json',returned)
    collected=gc.collect();usage=resource.getrusage(resource.RUSAGE_SELF)
    save(Path(root)/'READBACK_MEMORY_RELEASE.json',{'schema':'ndu.modal4.memory-release.v1',
        'gc_unreachable_collected':collected,'max_rss_kib':usage.ru_maxrss,
        'archive_chunk_bytes':1<<20,'all_scientific_graphs_already_retained':True,
        'peak_memory_or_archive_success_not_promised':True})
    return preserve(root,archive,cap)
