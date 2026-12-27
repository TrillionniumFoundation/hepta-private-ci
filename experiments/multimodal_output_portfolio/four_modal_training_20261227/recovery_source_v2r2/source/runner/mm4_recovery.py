"""Explicit B-only recovery: original A/R and failed B retain their identities.

This file admits old artifacts and maps committed descriptor member names to
the already verified staged destinations. It never reads a private body or
replays a generator. Whole old archives may contain already-returned descriptor
bytes; their integrity readback is disclosed separately from source access.
"""
from pathlib import Path
import hashlib
import json
import math
from actor72_io import read, record, save, write, manifest, identity
from mm4_archive import verify_archive
from mm4_artifacts import _tool
import mm4_resume as original

SOURCE = Path(__file__).resolve().parents[1]
OLD_SOURCE = 'd0001b60af78ef8d1a6e1d873a191f8616f9c83ae0136856d89c3652263c2850'
OLD_EXECUTOR = 'a3d11635ba4ee2fc25188077261f2dbe46e30762166a4d5b5be749fc277475dd'
FAILED_JOB = '1a2b70297f3-d253-3ccb1'
FAILED_ROOT = '/home/qian-qi/work/ndu-four-modal-generation-training-29c21622-20261226-v2r1/first_training_q1'
MODIFIED = {'research/mm4_targets.py','runner/mm4_artifacts.py','runner/run_modal4.py'}
ADDED = {'runner/mm4_recovery.py','bindings/RECOVERY_CONTRACT.json',
    'bindings/RECOVERY_PRIOR_SOURCE_MANIFEST.original.json',
    'bindings/RECOVERY_PRIOR_EXECUTOR_MANIFEST.original.json'}


def _contract():
    value=json.loads(read(SOURCE/'bindings/RECOVERY_CONTRACT.json',65536))
    if (value['schema']!='ndu.modal4.recovery-contract.v2r2'
            or value['prior_source_manifest_sha256']!=OLD_SOURCE
            or value['prior_executor_manifest_sha256']!=OLD_EXECUTOR
            or value['failed_B_job_id']!=FAILED_JOB or value['failed_B_root']!=FAILED_ROOT
            or set(value['allowed_modified_source_members'])!=MODIFIED
            or set(value['added_source_members'])!=ADDED):
        raise ValueError('This one published failure and explicit source delta only')
    return value


def _parents():
    values=[]
    for name,wanted in (('SOURCE',OLD_SOURCE),('EXECUTOR',OLD_EXECUTOR)):
        raw=read(SOURCE/('bindings/RECOVERY_PRIOR_'+name+'_MANIFEST.original.json'),1<<20)
        if identity(raw)['sha256']!=wanted:raise ValueError('Original complete parent manifest')
        values.append(json.loads(raw)['files'])
    return tuple(values)


def source_compatibility(source_sha,source_files):
    old,_=_parents()
    if set(source_files)!=set(old)|ADDED:
        raise ValueError('No unreviewed source addition/removal')
    changed={k for k in old if source_files[k]!=old[k]}
    if changed!=MODIFIED:raise ValueError('Only target transport, provenance and B child differ')
    actual=manifest(SOURCE,'SOURCE_MANIFEST.json',source_sha)
    if actual!=source_files:raise ValueError('Actual current full source bytes')
    return {'schema':'ndu.modal4.exact-source-compatibility.v2r2',
        'original_source_manifest_sha256':OLD_SOURCE,'current_source_manifest_sha256':source_sha,
        'original_members':len(old),'unchanged_original_members':sorted(set(old)-MODIFIED),
        'modified_members':{k:{'original':old[k],'current':source_files[k]} for k in sorted(MODIFIED)},
        'added_members':{k:source_files[k] for k in sorted(ADDED)},
        'all_original_core_research_math_types_and_retention_primitives_unchanged':True}


def require_consumer_bridge(proof,admission):
    """A proof is never relabelled; current/source identities have separate fields."""
    if (proof.get('source_manifest_sha256')!=OLD_SOURCE
            or proof.get('stage_admission',{}).get('source_manifest_sha256')!=OLD_SOURCE):
        raise ValueError('A original source provenance must remain unchanged')
    pin=proof.get('consumer_source_bridge')
    raw=original.pinned(pin,1<<20);value=json.loads(raw)
    current=admission['source_manifest_sha256']
    if (value.get('schema')!='ndu.modal4.A-to-B-consumer-bridge.v2r2'
            or value.get('current_source_manifest_sha256')!=current
            or value.get('original_source_manifest_sha256')!=OLD_SOURCE
            or value.get('original_executor_manifest_sha256')!=OLD_EXECUTOR
            or value.get('generation_identity')!=proof['generation_identity']
            or value.get('handoff_manifest_sha256')!=proof['handoff_entry']['capture']['manifest_sha256']
            or value.get('original_failed_B_job_id')!=FAILED_JOB
            or value.get('new_A_calls')!=0 or value.get('new_identity_or_owner_constructions')!=0):
        raise ValueError('Explicit successful old-generation to new-consumer provenance')
    if value['compatibility']!=source_compatibility(current,manifest(SOURCE,'SOURCE_MANIFEST.json',current)):
        raise ValueError('Current actual source delta must still match the recorded bridge')
    return True


def failed_normal(originals,*,expected_request):
    request=json.loads(originals['request'])
    start,status,logs=(_tool(originals[k]) for k in ('start','status','logs'))
    if (request!=expected_request or start['job']['id']!=FAILED_JOB
            or status['job_id']!=FAILED_JOB or logs['job_id']!=FAILED_JOB
            or start['launch']['ok'] is not True or status['state']!='failed' or status['exit_code']!=1
            or any(status[k] is not True for k in ('output_complete','output_durable','terminal_publication_confirmed'))
            or any(status[k] is not False for k in ('automatic_retry','cancelled','timed_out'))):
        raise ValueError('Actual original failed1 normal, not promoted to success')
    for k in ('args','cwd','executable','host','idempotency_key'):
        if start['job'][k]!=request[k]:raise ValueError('Exact failed request '+k)
    streams={}
    for name in ('stdout','stderr'):
        item=logs[name];raw=bytes.fromhex(item['bytes_hex'])
        if (item['offset']!=0 or item['next_offset']!=item['size'] or item['size']!=len(raw)
                or item['eof'] is not True or raw!=item['text'].encode('utf8')
                or status['log_bytes'][name]!={'seen':len(raw),'stored':len(raw)}
                or status['log_synced'][name] is not True or status['log_errors'][name] is not None
                or status['log_truncated'][name] is not False):
            raise ValueError('Complete original failed normal streams')
        streams[name]=identity(raw)
    return {'original_status':'FAILED','original_exit_code':1,'job_id':FAILED_JOB,
        'all_normal_originals_verified':True,'streams':streams,
        'originals':{k:identity(v) for k,v in originals.items()}}


def admit_failed_B(row,contract,old_files,old_exec,output):
    wanted={k:contract[k] for k in ('failed_B_job_id','failed_B_root','failed_B_normal',
        'failed_B_products','science_archive','control_archive')}
    if row!=wanted:raise ValueError('Pinned original FAILED attempt, no substitute failure')
    raw={k:original.pinned(v,16<<20) for k,v in row['failed_B_normal'].items()}
    for k,value in raw.items():write(output/('PRIOR_FAILED_B_NORMAL_'+k+'.original.json'),value)
    request=json.loads(raw['request'])
    if (request['host']!='rog' or request['executable']!='/usr/bin/python3.14'
            or request['idempotency_key']!='ndu-modal4-stage-b-first-29c21622-20261226-v2r1'
            or OLD_SOURCE not in request['args'] or OLD_EXECUTOR not in request['args']
            or request['args'][request['args'].index('--output')+1]!=FAILED_ROOT):
        raise ValueError('Exact failed V2R1 B command')
    normal=failed_normal(raw,expected_request=request)
    values={}
    for k,pin in row['failed_B_products'].items():
        body=original.pinned(pin,16<<20);write(output/('PRIOR_FAILED_B_'+k+'.original.json'),body)
        values[k]=json.loads(body)
    root=Path(FAILED_ROOT);process=values['process'];prefix=values['study_failed_prefix'];phases=values['phase_control']
    after=json.loads(read(root/'science/SOURCE_AFTER.json',1<<20))
    if (after!={'source_manifest_sha256':OLD_SOURCE,'files':old_files,'unchanged':True}
            or manifest(root/'control/source','SOURCE_MANIFEST.json',OLD_SOURCE)!=old_files
            or manifest(root/'control/execution','EXECUTOR_MANIFEST.json',OLD_EXECUTOR)!=old_exec):
        raise ValueError('Original FAILED source and executor still unchanged')
    child=json.loads(read(root/'control/CHILD_PROCESS.original.json',65536))
    if (process['status']!='FAILED' or process['stage']!='B' or process['finalization_errors']
            or process['setup']['study_returned'] is not False
            or process['setup']['prior_A_admitted'] is not True
            or process['setup']['restored_without_replay'] is not True
            or child['exit_code']!=1 or child['timed_out'] or child['stream_limit_exceeded']
            or child['supervision_errors'] or child['full_streams'] is not True):
        raise ValueError('Original failure happened after restoration and before training')
    for stream in ('stdout','stderr'):
        saved=record(root/'control'/(stream+'.original'),2<<20)
        if saved['bytes']!=child['seen'][stream] or child['seen'][stream]!=child['stored'][stream]:
            raise ValueError('Complete child original stream')
    target=prefix['target_source_record'];expected_labels=[
        'mm4.target.descriptor_source_read','mm4.target.descriptor_parse','mm4.target.descriptor_admission']*2
    expected_labels+=['mm4.target.payload_source_read']
    if (prefix['stage']!='baseline_score' or prefix['error']['type']!='FileNotFoundError'
            or prefix['completed_compact_results'] or prefix['completed_phase_references']
            or target['failed'] is not True or (target['descriptor_reads'],target['payload_reads'],target['decodes'])!=(2,0,0)
            or phases['actual_named_calls']!={'targets':7,'baseline_score':1}
            or phases['references'] or phases['stage']!='baseline_score'
            or phases['phase_close_attempted_exactly_once'] is not True):
        raise ValueError('The exact original failed frontier must not be erased')
    ledgers=phases['actual_recorder_ledgers']
    if (set(ledgers)!={'targets','baseline_score'}
            or [v['label'] for v in ledgers['targets']['rows']]!=expected_labels
            or [v['returned'] for v in ledgers['targets']['rows']]!=[True]*6+[False]
            or [v['returned'] for v in ledgers['baseline_score']['rows']]!=[False]
            or any(any(v!=0 for v in ledger[k].values()) for ledger in ledgers.values()
                   for k in ('reserved','returned_work'))):
        raise ValueError('No original generator/score/training work can be replayed or counted as returned')
    elapsed=process['work_wall_seconds']
    if (type(elapsed) is not float or not math.isfinite(elapsed) or elapsed<=0
            or elapsed!=contract['prior_failed_B_work_seconds_from_PROCESS']):
        raise ValueError('Use actual PROCESS time; no invented ACTUAL_WORK_TIME file')
    archives={}
    for key,receipt_name,where,cap in (('science_archive','science_receipt',root/'science',6<<30),
            ('control_archive','outer_receipt',root/'control',256<<20)):
        receipt=values[receipt_name];a=receipt['archive'];pin=row[key]
        if (receipt['passed'] is not False or receipt['error'] is None or receipt['finalization_errors']
                or a['preservation_passed'] is not True or a['within_fixed_cap'] is not True
                or a['full_member_sha_and_eof_crc_checked'] is not True or a['errors']
                or a['archive_record']!={k:pin[k] for k in ('bytes','sha256')}):
            raise ValueError('FAILED outcome with successfully retained whole original archive')
        archives[key]=verify_archive(where,Path(pin['path']),{k:pin[k] for k in ('bytes','sha256')},cap)
    report={'schema':'ndu.modal4.prior-failed-B-admission.v2r2','job_id':FAILED_JOB,
        'normal':normal,'original_status':'FAILED','original_exit_code':1,
        'work_seconds':elapsed,'named_attempts':8,'completed_named_returns':6,'failed_named_returns':2,
        'target_source_record':target,'archives':archives,'training_updates':0,
        'native_LINEARIZE':0,'model_or_codec_replays_by_admission':0,
        'new_private_source_reads_by_admission':0,
        'archive_integrity_reads_include_previously_returned_descriptor_bytes':True}
    save(output/'PRIOR_FAILED_B_ADMISSION_RETURN.json',report)
    return report


def admit_recovery(binding,*,source,source_sha,executor_sha,source_files,output,publication):
    output=Path(output);contract=_contract();old_files,old_exec=_parents()
    required={'schema','source_manifest_sha256','executor_manifest_sha256','prior_input_binding',
        'prior_failed_B','no_new_operator_target_transfer'}
    if (type(binding) is not dict or set(binding)!=required
            or binding['schema']!='ndu.modal4.stage-b-recovery-input.v2r2'
            or binding['source_manifest_sha256']!=source_sha
            or binding['executor_manifest_sha256']!=executor_sha
            or binding['prior_input_binding']!=contract['prior_input_binding']
            or binding['no_new_operator_target_transfer'] is not True
            or publication.get('previous_B_job_id')!=FAILED_JOB
            or publication.get('previous_B_preserved_as_FAILED') is not True
            or publication.get('explicit_recovery_after_source_review') is not True
            or publication.get('no_new_operator_target_transfer') is not True
            or publication.get('original_A_source_manifest_sha256')!=OLD_SOURCE
            or publication.get('original_A_executor_manifest_sha256')!=OLD_EXECUTOR):
        raise ValueError('New independently published B recovery; no changed A or hidden retry')
    compatibility=source_compatibility(source_sha,source_files)
    failed=admit_failed_B(binding['prior_failed_B'],contract,old_files,old_exec,output)
    raw=original.pinned(binding['prior_input_binding'],1<<20)
    write(output/'PRIOR_STAGE_B_INPUT_BINDING.original.json',raw);old_binding=json.loads(raw)
    if (old_binding['schema']!='ndu.modal4.stage-b-input-binding.v2'
            or old_binding['source_manifest_sha256']!=OLD_SOURCE
            or old_binding['executor_manifest_sha256']!=OLD_EXECUTOR):
        raise ValueError('Original B input still names the actual original A/R/transfer')
    # Original gates receive the original manifests, never the new source SHA.
    prior=original.admit_stage_a(old_binding,source_sha=OLD_SOURCE,executor_sha=OLD_EXECUTOR,
        source_files=old_files,output=output,publication=publication)
    independent=original.independent_readback(old_binding,prior,source_sha=OLD_SOURCE,
        executor_sha=OLD_EXECUTOR,output=output,publication=publication)
    save(output/'INDEPENDENT_A_READBACK_ADMISSION.json',independent)
    live,restoration=original.restore(prior,source_sha=OLD_SOURCE,output=output)
    admitted,release=original.admit_target_release(old_binding,live,prior,independent,
        source=source,output=output)
    # Use the already retained metadata bytes. No new private source open.
    ledger=json.loads(read(output/'TARGET_OPERATOR_RELEASE.original.json',1<<20))
    rows=[]
    for i,staged in enumerate(admitted['binding']['target_rows']):
        payloads=[];metadata=admitted['selected'][i]['target_metadata']['targets']
        for m,item in enumerate(metadata):
            matches=[v for v in ledger['files'] if v['local_row']==i and v['mode']==m]
            if len(matches)!=1:raise ValueError('One admitted destination per original modality')
            pin=dict(matches[0]['destination_file'])
            if (item['name']!='private/targets/'+str(m)+'.raw'
                    or set(pin)!={'path','bytes','sha256'}
                    or pin['path']!=str(Path(staged['files_root'])/'targets'/(str(m)+'.raw'))
                    or {k:pin[k] for k in ('bytes','sha256')}!={k:item[k] for k in ('bytes','sha256')}):
                raise ValueError('Original member and existing physical destination must be one exact word identity')
            payloads.append(pin)
        rows.append(dict(staged,payloads=payloads))
    combined=dict(admitted['binding'],target_rows=rows)
    admitted=dict(admitted,binding=combined)
    original_target_binding=live['target_binding']
    current_target_binding=dict(original_target_binding,
        reader_source_sha256=source_files['research/mm4_targets.py']['sha256'])
    # Only this new reader-metadata view changes; every A model, output,
    # receipt, graph alias, owner and original handoff remains untouched.
    save(output/'TARGET_READER_BINDING_REVISION.json',{
        'original':original_target_binding,'current':current_target_binding,
        'descriptor_source_names_and_staged_destinations':rows,
        'original_A_graph_not_modified':True,'new_owner_constructions':0,
        'new_private_body_reads':0})
    live=dict(live,target_binding=current_target_binding)
    if release.pop('scientific_target_release_has_not_occurred') is not True:
        raise ValueError('Original operator transfer preceded the original failed B')
    release.update(scientific_target_release_has_not_occurred_in_this_recovery=True,
        prior_failed_B_target_source_record=failed['target_source_record'],prior_failed_B_job_id=FAILED_JOB)
    save(output/'TARGET_RELEASE_ADMISSION.json',release)
    bridge={'schema':'ndu.modal4.A-to-B-consumer-bridge.v2r2',
        'current_source_manifest_sha256':source_sha,'current_executor_manifest_sha256':executor_sha,
        'original_source_manifest_sha256':OLD_SOURCE,'original_executor_manifest_sha256':OLD_EXECUTOR,
        'generation_identity':prior['generation_identity'],
        'handoff_manifest_sha256':prior['handoff_entry']['capture']['manifest_sha256'],
        'original_failed_B_job_id':FAILED_JOB,'compatibility':compatibility,
        'new_A_calls':0,'new_identity_or_owner_constructions':0,
        'original_A_provenance_never_relabelled':True}
    pin=save(output/'RECOVERY_SOURCE_BRIDGE.json',bridge)
    prior=dict(prior,consumer_source_bridge={'path':str(output/'RECOVERY_SOURCE_BRIDGE.json'),**pin})
    require_consumer_bridge(prior,{'source_manifest_sha256':source_sha})
    return {'prior_A':prior,'live':live,'restoration':restoration,'admitted_targets':admitted,
        'operator_release':release,'prior_failed_B':failed,'source_bridge':bridge}
