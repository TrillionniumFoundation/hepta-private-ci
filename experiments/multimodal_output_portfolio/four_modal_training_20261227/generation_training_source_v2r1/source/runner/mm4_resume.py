"""Admit successful Stage A, then restore its actual typed graph without replay.

Private paths are only admitted after the original normal/archives/192-byte
seal. This module does not open a private descriptor or target payload.
"""
from pathlib import Path
import json
from actor72_io import read,record,write,save,identity,manifest
from mm4_artifacts import admit_normal,admit_generation,restore_generation


def pinned(row,cap):
    if (type(row) is not dict or set(row)!={'path','bytes','sha256'}
            or type(row['path']) is not str or not Path(row['path']).is_absolute()
            or type(row['bytes']) is not int or not 0<=row['bytes']<=cap):
        raise ValueError('Complete actual bounded original pin')
    return read(Path(row['path']),cap,{k:row[k] for k in ('bytes','sha256')})


def admit_stage_a(binding,*,source_sha,executor_sha,source_files,output,publication):
    readonly=type(binding) is dict and binding.get('schema')=='ndu.modal4.stage-a-readonly-input.v2'
    needed={'schema','source_manifest_sha256','executor_manifest_sha256','stage_A'}
    if not readonly:needed|={'target_release','independent_A_readback'}
    if (type(binding) is not dict or set(binding)!=needed
            or binding['schema'] not in ('ndu.modal4.stage-b-input-binding.v2','ndu.modal4.stage-a-readonly-input.v2')
            or binding['source_manifest_sha256']!=source_sha or binding['executor_manifest_sha256']!=executor_sha):
        raise ValueError('Separate exact Stage B source and recovery binding')
    a=binding['stage_A'];expected={'root','job_id','normal_originals','result','science_receipt',
        'outer_receipt','science_archive','control_archive','handoff_manifest_sha256'}
    if type(a) is not dict or set(a)!=expected:raise ValueError('Complete original Stage A authority')
    root=Path(a['root']);science=root/'science';control=root/'control'
    if (not root.is_absolute() or root.name!='first_generation_q1' or root.is_symlink()
            or publication['stage_A_job_id']!=a['job_id']
            or publication['stage_A_result_sha256']!=a['result']['sha256']):
        raise ValueError('Actual successful Stage A selected before private release')
    if type(a['normal_originals']) is not dict or set(a['normal_originals'])!={'request','start','status','logs'}:
        raise ValueError('All four original normal controls, no substituted summary')
    normal={k:pinned(v,16<<20) for k,v in a['normal_originals'].items()}
    for k,raw in normal.items():write(Path(output)/('PRIOR_A_NORMAL_'+k+'.original.json'),raw)
    request=json.loads(normal['request'])
    checked_normal=admit_normal(normal,expected_job=a['job_id'],expected_request=request)
    if (request['host']!='rog' or request['executable']!='/usr/bin/python3.14'
            or request['idempotency_key']!='ndu-modal4-stage-a-first-29c21622-20261226-v2r1'
            or '--stage' not in request['args'] or request['args'][request['args'].index('--stage')+1]!='A'
            or source_sha not in request['args'] or executor_sha not in request['args']
            or '--output' not in request['args'] or request['args'][request['args'].index('--output')+1]!=str(root)):
        raise ValueError('Original reviewed once-only Stage A command')
    for key,path in (('result',science/'RESULT.json'),('science_receipt',control/'science.RECEIPT.json'),
                     ('outer_receipt',root/'OUTER_RECEIPT.json')):
        if a[key]['path']!=str(path):raise ValueError('Exact original Stage A product path')
    result_raw=pinned(a['result'],16<<20);result=json.loads(result_raw)
    write(Path(output)/'PRIOR_A_RESULT.original.json',result_raw)
    receipts={}
    for key in ('science_receipt','outer_receipt'):
        raw=pinned(a[key],16<<20);write(Path(output)/('PRIOR_A_'+key+'.original.json'),raw)
        value=json.loads(raw);receipts[key]=value
        if value['passed'] is not True or value['error'] is not None or value['finalization_errors']:
            raise ValueError('Both original Stage A receipts must be actual success')
    process=json.loads(read(science/'PROCESS.json',16<<20))
    child=json.loads(read(control/'CHILD_PROCESS.original.json',65536))
    after=json.loads(read(science/'SOURCE_AFTER.json',1<<20))
    if (process['status']!='PASSED' or process['error'] is not None or process['finalization_errors']
            or child['exit_code']!=0 or child['timed_out'] or child['stream_limit_exceeded']
            or after!={'source_manifest_sha256':source_sha,'files':source_files,'unchanged':True}
            or manifest(control/'source','SOURCE_MANIFEST.json',source_sha)!=source_files):
        raise ValueError('Normal success does not waive process or complete original source')
    for key,path,cap in (('science_archive',root/'science.original.zip',4<<30),
                         ('control_archive',root/'control.original.zip',256<<20)):
        if a[key]['path']!=str(path):raise ValueError('Two separate original archive paths')
        receipt=receipts['science_receipt' if key=='science_archive' else 'outer_receipt']
        if receipt['archive']['archive_record']!={k:a[key][k] for k in ('bytes','sha256')}:
            raise ValueError('Actual archive identity in the original corresponding receipt')
    study=result['study']
    if (result['schema']!='ndu.modal4.actual-stage-result.v2' or result['stage']!='A' or result['passed'] is not True
            or result['source_manifest_sha256']!=source_sha or result['executor_manifest_sha256']!=executor_sha
            or study['schema']!='ndu.modal4.stage-a.result.v2' or study['actual_named_calls']!=1102
            or study['actual_calls_by_phase']!={'inputs':74,'baseline_generation':1028}
            or study['hard_payloads']!=192 or study['hard_bundles']!=48
            or any(study[k]!=0 for k in ('new_target_descriptor_payload_reads','native_calls','encoder_calls','training_updates'))):
        raise ValueError('Original complete pre-target generation, not a synthesized table')
    phases=study['phase_references'];receipt=study['handoff_receipt']
    if (receipt['sha256']!=a['handoff_manifest_sha256'] or receipt['durable'] is not True):
        raise ValueError('Complete actual handoff capture and returned ACK')
    stage_arguments={'normal':checked_normal,'process':process,'source_after_return':after,
        'science_receipt':receipts['science_receipt'],'outer_receipt':receipts['outer_receipt'],
        'phases':phases,'source_sha':source_sha,
        'roots':{k:str(science/'phases'/k) for k in ('inputs','baseline_generation')},
        'science_root':science,'science_zip':root/'science.original.zip',
        'outer_root':control,'outer_zip':root/'control.original.zip',
        'science_archive_pin':{k:a['science_archive'][k] for k in ('bytes','sha256')},
        'outer_archive_pin':{k:a['control_archive'][k] for k in ('bytes','sha256')},
        'science_cap':4<<30,'outer_cap':256<<20}
    proof=admit_generation(study,stage_arguments,audit_root=Path(output)/'ADMITTED_STAGE_A')
    if proof['handoff_entry']['capture']['manifest_sha256']!=a['handoff_manifest_sha256']:
        raise ValueError('The whole readback admits exactly the root-bound handoff')
    timing=json.loads(read(science/'ACTUAL_WORK_TIME.json',65536));elapsed=timing['work_seconds']
    if type(elapsed) is not float or not 0<=elapsed<600:raise ValueError('Original A work within fixed600')
    report=dict(proof,executor_manifest_sha256=executor_sha,job_id=a['job_id'],
        stage_A_result=a['result'],handoff_receipt=receipt,A_work_seconds=elapsed,
        target_file_reads=0,replayed_model_calls=0)
    save(Path(output)/'STAGE_A_ADMISSION_RETURN.json',report)
    return report


def restore(admitted,*,source_sha,output):
    # All imports are source-bound by the child before this point. The live
    # object graph is restored from actual fields; constructors/models are not
    # called, and no old native factor/session exists in Stage A.
    live,restoration=restore_generation(admitted)
    report={'schema':'ndu.modal4.live-recovery-return.v2','source_manifest_sha256':source_sha,
        'actual_prior_capture':admitted['handoff_entry']['capture'],'restoration':restoration,
        'constructor_or_model_replay':0,'target_reads':0,
        'recovery_IO_is_separate_from_3887_scientific_named_calls':True}
    save(Path(output)/'LIVE_RECOVERY_RETURN_BEFORE_ASSERT.json',report)
    keys={'schema','profile','source_manifest_sha256','public_binding_sha256','base','initial_actuator',
        'initial_critic','kernel','public','admitted_public','initial_owner_word_binding','fees','fee_policy',
        'fee_records','target_binding','rows','generation_close','generation_expected_work','full_expected_work',
        'new_target_descriptor_payload_reads','new_native_calls','scientific_stage'}
    if (type(live) is not dict or set(live)!=keys or live['schema']!='ndu.modal4.stage-a.live-handoff.v2'
            or live['source_manifest_sha256']!=source_sha or live['new_native_calls']!=0
            or live['new_target_descriptor_payload_reads']!=0
            or live['generation_close']['identity']!=admitted['generation_identity']
            or live['public']['cohort_identity']!=admitted['cohort_identity']
            or list(p.identity for p in live['public']['packets'])!=admitted['observation_identities']):
        raise ValueError('Complete restored original A handoff with exact source and observations')
    import modal_finite_table as table
    table.verify_closed(live['rows'],live['generation_close'])
    for obj in (live['base'],live['initial_actuator'],live['initial_critic']):obj.validate()
    live['kernel'].check()
    integrity={'table_verify_closed':True,'original_base_validate':True,
        'original_actuator_validate':True,'original_critic_validate':True,'original_kernel_check':True,
        'existing_seal_hash_integrity_recomputed':True,'new_owner_constructions_or_identity_replacements':0,
        'scientific_model_forward_calls':0,'scope':'post_restore_readonly_integrity_predicates'}
    save(Path(output)/'LIVE_RECOVERY_INTEGRITY_RETURN.json',integrity)
    return live,dict(report,integrity_validation=integrity)


def independent_readback(binding,prior,*,source_sha,executor_sha,output,publication):
    """Actual independent normal readback completed BEFORE operator target I/O."""
    row=binding['independent_A_readback']
    keys={'root','job_id','normal_originals','result','receipt','archive'}
    if type(row) is not dict or set(row)!=keys:raise ValueError('Complete independent readback authority')
    root=Path(row['root'])
    if (not root.is_absolute() or root.name!='first_generation_readback_q1'
            or publication['A_readback_job_id']!=row['job_id']
            or publication['A_readback_result_sha256']!=row['result']['sha256']
            or type(row['normal_originals']) is not dict
            or set(row['normal_originals'])!={'request','start','status','logs'}):
        raise ValueError('Root-selected complete independent A audit')
    raw={k:pinned(v,16<<20) for k,v in row['normal_originals'].items()}
    for k,v in raw.items():write(Path(output)/('PRIOR_A_READBACK_NORMAL_'+k+'.original.json'),v)
    request=json.loads(raw['request']);normal=admit_normal(raw,expected_job=row['job_id'],expected_request=request)
    if (request['host']!='rog' or request['executable']!='/usr/bin/python3.14'
            or request['idempotency_key']!='ndu-modal4-stage-a-readback-first-29c21622-20261226-v2r1'
            or source_sha not in request['args'] or executor_sha not in request['args']
            or '--output' not in request['args'] or request['args'][request['args'].index('--output')+1]!=str(root)):
        raise ValueError('Exact independent zero-science original command')
    if (row['result']['path']!=str(root/'RESULT.json') or row['receipt']['path']!=str(root)+'.RECEIPT.json'
            or row['archive']['path']!=str(root)+'.original.zip'):
        raise ValueError('Fixed readback original product paths')
    result_raw=pinned(row['result'],16<<20);result=json.loads(result_raw)
    write(Path(output)/'PRIOR_A_READBACK_RESULT.original.json',result_raw)
    receipt_raw=pinned(row['receipt'],16<<20);receipt=json.loads(receipt_raw)
    write(Path(output)/'PRIOR_A_READBACK_RECEIPT.original.json',receipt_raw)
    if (receipt['passed'] is not True or receipt['error'] is not None or receipt['finalization_errors']
            or receipt['archive']['archive_record']!={k:row['archive'][k] for k in ('bytes','sha256')}
            or result['schema']!='ndu.modal4.independent-generation-readback.v2' or result['passed'] is not True
            or result['source_manifest_sha256']!=source_sha or result['executor_manifest_sha256']!=executor_sha
            or result['stage_A_job_id']!=prior['job_id']
            or result['stage_A_result_sha256']!=prior['stage_A_result']['sha256']
            or result['generation_identity']!=prior['generation_identity']
            or result['handoff_manifest_sha256']!=prior['handoff_entry']['capture']['manifest_sha256']
            or result['typed_192_payload_readback_passed'] is not True
            or result['complete_live_saved_words_restored_and_compared'] is not True
            or any(result[k]!=0 for k in ('new_target_reads','new_model_codec_native_calls','new_owner_constructions_or_identity_replacements'))
            or result['existing_seal_hash_integrity_checks_recomputed'] is not True):
        raise ValueError('Successful independent complete actual saved graph, never just producer passed')
    from mm4_archive import verify_archive
    archive=verify_archive(root,Path(row['archive']['path']),
        {k:row['archive'][k] for k in ('bytes','sha256')},128<<20)
    after=json.loads(read(root/'SOURCE_AFTER.json',1<<20))
    if after['source_manifest_sha256']!=source_sha or after['unchanged'] is not True:
        raise ValueError('Independent readback bound unchanged source')
    return {'schema':'ndu.modal4.independent-A-readback-admission.v2','passed':True,
        'job_id':row['job_id'],'result':row['result'],'normal':normal,'archive':archive,
        'generation_identity':prior['generation_identity'],'new_target_reads':0}


def admit_target_release(binding,live,prior,independent,*,source,output):
    part=binding['target_release']
    if (type(part) is not dict or set(part)!={'operator_ledger','rows','stage_A_job_id','stage_A_result_sha256'}
            or part['stage_A_job_id']!=prior['job_id']
            or part['stage_A_result_sha256']!=prior['stage_A_result']['sha256']
            or type(part['rows']) is not list or len(part['rows'])!=2):
        raise ValueError('New explicit target release after this exact complete Stage A')
    raw=pinned(part['operator_ledger'],1<<20)
    write(Path(output)/'TARGET_OPERATOR_RELEASE.original.json',raw);ledger=json.loads(raw)
    if (ledger['schema']!='ndu.modal4.after-stage-a-target-release.v2' or ledger['passed'] is not True
            or ledger['stage_A_job_id']!=prior['job_id']
            or ledger['stage_A_result_sha256']!=prior['stage_A_result']['sha256']
            or ledger['source_manifest_sha256']!=binding['source_manifest_sha256']
            or ledger['stage_A_normal_and_two_archives_verified_before_source_access'] is not True
            or ledger['stage_A_typed_192_payload_readback_verified_before_source_access'] is not True
            or ledger['stage_A_generation_identity']!=prior['generation_identity']
            or ledger['independent_readback_job_id']!=independent['job_id']
            or ledger['independent_readback_result_sha256']!=independent['result']['sha256']
            or ledger['independent_readback_normal_archive_verified_before_source_access'] is not True
            or ledger['source_descriptor_full_returns']!=2 or ledger['source_target_full_returns']!=8
            or ledger['installer_local_validation_reads']!=10
            or ledger['target_values_used_for_selection'] is not False
            or ledger['scientific_target_calls_before_stage_B']!=0
            or type(ledger['files']) is not list or len(ledger['files'])!=10):
        raise ValueError('Actual separately disclosed operator I/O, never pretended zero project exposure')
    original=json.loads(read(Path(source)/'bindings/PRIVATE_SOURCE_BINDING.metadata.json',65536))
    for i,expected in enumerate(original['rows']):
        staged=part['rows'][i]
        if type(staged) is not dict or set(staged)!={'descriptor','files_root'}:
            raise ValueError('Exact staged descriptor and target base directory')
        if (not Path(staged['files_root']).is_absolute()
                or {k:staged['descriptor'][k] for k in ('bytes','sha256')}
                    !={k:expected['descriptor'][k] for k in ('bytes','sha256')}):
            raise ValueError('The original committed descriptor cannot be replaced')
        for mode in (-1,0,1,2,3):
            old=expected['descriptor'] if mode==-1 else expected['targets'][mode]
            old={k:old[k] for k in ('path','bytes','sha256')}
            hits=[v for v in ledger['files'] if v['local_row']==i and v['mode']==mode]
            if len(hits)!=1:raise ValueError('Exactly one complete operator source return per file')
            item=hits[0]
            dest=staged['descriptor'] if mode==-1 else {
                'path':str(Path(staged['files_root'])/'targets'/(str(mode)+'.raw')),
                'bytes':old['bytes'],'sha256':old['sha256']}
            if (item['source_host']!='desktop' or item['destination_host']!='rog'
                    or item['source_file']!=old or item['destination_file']!=dest
                    or item['full_destination_readback_equal'] is not True):
                raise ValueError('Every original target identity and actual completed staged copy')
    admitted=dict(live['admitted_public']);combined=dict(admitted['binding'])
    combined['target_rows']=part['rows'];admitted['binding']=combined
    return admitted,{'operator_ledger':part['operator_ledger'],'stage_A_job_id':prior['job_id'],
        'independent_readback_admission':independent,
        'source_descriptor_full_returns':2,'source_target_full_returns':8,
        'installer_local_validation_reads':10,'new_private_body_reads_by_this_admission':0,
        'scientific_target_release_has_not_occurred':True}
