"""Local publication of already completed receipts; no remote or native execution."""
from pathlib import Path
import hashlib
import json
import os

PUB = Path(__file__).resolve().parent
PRIVATE = Path('/workspace/scratch/c072924da547/private_runtime_native_checkpoint/controlled-fresh-recovery-v1')


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def read(path):
    return json.loads(path.read_bytes())


def body(value):
    if 'value' in value:
        value = value['value']
    assert not value.get('isError')
    return value.get('structuredContent') or json.loads('\n'.join(
        x['text'] for x in value['content'] if x['type']=='text'))


def safe(value):
    if isinstance(value,dict):
        return {(k+'_sha256' if k=='boot_id' else k):
                (sha(v.encode()) if k=='boot_id' else safe(v)) for k,v in value.items()
                if k not in ('launch_nonce','ssh_target')}
    if isinstance(value,list):
        return [safe(v) for v in value]
    return value


def identity(path):
    raw=path.read_bytes()
    return {'bytes':len(raw),'sha256':sha(raw)}


def put(name,value):
    raw=(json.dumps(value,sort_keys=True,indent=2,allow_nan=False)+'\n').encode()
    fd=os.open(PUB/name,os.O_WRONLY|os.O_CREAT|os.O_EXCL,0o600)
    with os.fdopen(fd,'wb') as stream:
        stream.write(raw)
    return {'file':name,'bytes':len(raw),'sha256':sha(raw)}


def main():
    result=read(PUB/'RESULT.public.json')
    assert identity(PUB/'RESULT.public.json')=={'bytes':30405,
        'sha256':'2a229e6422587deaa8c3847a4b0f7e983f0486623d08f8f0e49710f2f4f852e0'}
    assert safe(read(PRIVATE/'RESULT.private.json'))==result
    protocol=read(PUB/'PROTOCOL.json')
    first,second=result['phase1'],result['phase2']
    waits=[read(PRIVATE/(name+'_WAIT.private.json')) for name in ('PHASE1','PHASE2')]
    assert [x['exit_code'] for x in waits]==[76,0]
    assert all(x['wait_and_reap_completed'] for x in waits)
    for phase,wait in zip((first,second),waits):
        assert safe(wait['process'])==phase['python_process']
        assert phase['before']==phase['after']==result['before']
        assert phase['native_exit']['normal_eof'] and phase['native_exit']['exit_code']==0
        assert phase['native_exit']['cleanup_signals']==[]
        assert phase['HIA_calls']==phase['model_calls']==0 and phase['quality_status'] is None
    assert result['before']==result['after'] and len(result['before'])==13
    receipts=[json.loads(read(PRIVATE/name)['result']['content'][0]['text'])
              for name in ('PATCH_RESPONSE.private.json','RESTORE_RESPONSE.private.json')]
    infos={k:body(v) for k,v in read(PRIVATE/'H_POST_FILE_INFO.private.json').items()}
    expected=dict(result['before'])
    expected.update({'artifact/candidate':first['native_patch_receipt']['actual_file'],
        'artifact/candidate_manifest':first['native_patch_receipt']['manifest_file'],
        'artifact/restored':second['native_restore_receipt']['actual_file'],
        'artifact/restored_manifest':second['native_restore_receipt']['manifest_file']})
    assert set(infos)==set(expected)
    rows=[]
    for role,item in infos.items():
        prior=expected[role]
        assert item['size']==prior['bytes'] and item['sha256']==prior['sha256']
        assert item['mode']==prior['mode'] and item['metadata']['uid']==prior['uid']
        assert item['metadata']['link_count']==1
        assert list(map(int,item['version'].split(':')))==[
            prior[k] for k in ('device','inode','bytes','mtime_ns','ctime_ns')]
        if role.startswith('artifact/'):
            receipt=receipts[0] if role in ('artifact/candidate','artifact/candidate_manifest') else receipts[1]
            assert item['path']==receipt['manifest_path' if role.endswith('_manifest') else 'artifact_path']
        rows.append({'role':role,'bytes':item['size'],'sha256':item['sha256'],'mode':item['mode'],
            'version':item['version'],'uid':item['metadata']['uid'],'matches_original_runtime_record':True,
            'actual_native_returned_path_verified':role.startswith('artifact/')})
    output=[put('POST_FILE_INFO.public.json',{
        'schema':'hepta.controlled-fresh-recovery.independent-file-info.v1','all_17_matched':True,
        'original_identity_count':13,'native_artifact_files_and_manifests':4,'records':rows,
        'raw_private':identity(PRIVATE/'H_POST_FILE_INFO.private.json'),'new_native_or_model_calls':0})]
    lifecycle=read(PRIVATE/'LIFECYCLE_QUALIFICATION.private.json')
    start,terminal,logs=(body(lifecycle[k]) for k in ('start','terminal','read'))
    request=lifecycle['request']
    assert start['reused'] is False and start['job']['id']==terminal['job_id']=='1a2c5ad175f-49c7-1e21e'
    assert terminal['state']=='succeeded' and terminal['exit_code']==0
    assert terminal['output_complete'] and terminal['output_durable']
    assert not any(terminal[k] for k in ('automatic_retry','timed_out','cancelled'))
    assert logs['stderr']['size']==0 and logs['stdout']['size']==295
    assert logs['stdout']['eof'] and logs['stderr']['eof']
    summary=json.loads(logs['stdout']['text'])
    assert {k:summary['result'][k] for k in ('bytes','sha256')}==identity(PUB/'RESULT.public.json')
    assert start['job']['args']==request['args']
    assert request['idempotency_key']==protocol['planned_h_process_idempotency_key']
    assert {k:request[k] for k in protocol['outer_limits']}==protocol['outer_limits']
    execution={'schema':'hepta.controlled-fresh-recovery.execution.v1',
        'protocol':identity(PUB/'PROTOCOL.json'),'source_files_sha256':protocol['source_files_sha256'],
        'host_alias':'x230','job_id':start['job']['id'],'idempotency_key':request['idempotency_key'],
        'request_digest':start['job']['request_digest'],'created_unix_ms':start['job']['created_unix_ms'],
        'terminal':safe(terminal),'job_reused':False,'resources_requested':protocol['outer_limits'],
        'resources_observed':result['resources_after'],'wall_seconds':result['wall_seconds'],
        'qualification_launches':1,'separate_create_only_staging_jobs':1,'automatic_retries':0,
        'result':identity(PUB/'RESULT.public.json'),
        'processes':{'coordinator_pid':result['coordinator']['pid'],
            'phase1_python_pid':first['python_process']['pid'],'phase1_actual_exit':waits[0]['exit_code'],
            'phase2_python_pid':second['python_process']['pid'],'phase2_actual_exit':waits[1]['exit_code'],
            'both_python_wait_and_reap_completed':True,'phase1_Rust_pid':first['native_process']['pid'],
            'phase2_Rust_pid':second['native_process']['pid'],
            'Rust_exits':[first['native_exit'],second['native_exit']]},
        'native_tool_call_counts':result['native_tool_call_counts'],'HIA_calls':0,'model_calls':0,
        'quality_status':None,'recovery_policy':result['quality_policy'],
        'native_artifacts':{'patch':first['native_patch_receipt'],'restore':second['native_restore_receipt']},
        'original_input_identities_unchanged':13,
        'all_9988_restored_bytes_equal_original':second['all_9988_bytes_equal_original_child'],
        'same_config_processes_after':result['same_config_processes_after'],
        'production_activation':False,'trusted_external_receipt':False,
        'production_crash_recovery_qualified':False,
        'raw_lifecycle_private':identity(PRIVATE/'LIFECYCLE_QUALIFICATION.private.json'),
        'actual_handoff_records':{name:identity(PRIVATE/name) for name in
            ('PHASE1_WAIT.private.json','PHASE2_WAIT.private.json','CANDIDATE_INTENT.private.json',
             'NATIVE_OWNER_EXIT.private.json','PATCH_RESPONSE.private.json','RESTORE_RESPONSE.private.json')},
        'public_projection':'Original JSON parsed with exact Python integers; nonce/SSH target omitted. No rerun.'}
    output.append(put('EXECUTION.public.json',execution))
    output.append(put('PROCESS_HANDOFF.public.json',{
        'schema':'hepta.controlled-fresh-recovery.handoff-readback.v1',
        'phase1_actual_wait':safe(waits[0]),'phase2_actual_wait':safe(waits[1]),
        'original_native_EOF':safe(read(PRIVATE/'NATIVE_OWNER_EXIT.private.json')),
        'new_execution_count':0,'boot_ids_hashed':True}))
    stage_raw=read(PUB/'STAGE_STDOUT.public.json')
    initial=read(PUB/'STAGING.public.json')
    exact=dict(initial)
    exact['stage_result']=stage_raw
    exact['terminal']=safe(body(read(PRIVATE/'LIFECYCLE_STAGE.private.json')['stage_terminal']))
    exact['publication_note']='Exact integer projection from preserved original stdout; initial projection retained.'
    output.append(put('STAGING_EXACT.public.json',exact))
    changes=[{'file':name,'field':key,'initial_value':initial['stage_result']['files'][name][key],
              'exact_value':value} for name,row in stage_raw['files'].items() for key,value in row.items()
             if initial['stage_result']['files'][name][key]!=value]
    assert all(x['field'] in ('mtime_ns','ctime_ns') for x in changes)
    output.append(put('PUBLICATION_HISTORY.public.json',{
        'schema':'hepta.controlled-fresh-recovery.publication-history.v1',
        'original_source_protocol_result_bytes_unchanged':True,
        'local_export':'First combined export rejected before local process creation: argument list too long (os error7). Immutable outputs then copied in four bounded batches; no remote execution repeated.',
        'stage_projection':{'initial':identity(PUB/'STAGING.public.json'),
            'exact':identity(PUB/'STAGING_EXACT.public.json'),
            'cause':'JavaScript Number rounded nanosecond integers in initial derived staging projection. Original stdout, staged files and qualification results were unaffected.',
            'changed_integer_fields':changes,'SHA_size_mode_fields_changed':False},
        'new_scientific_execution_count':0}))
    print(json.dumps(output,sort_keys=True))


if __name__=='__main__':
    main()
