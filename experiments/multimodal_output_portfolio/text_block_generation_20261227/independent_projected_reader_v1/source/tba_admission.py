"""Admit one root-bound T V3r2 result without reopening any private input.

Actual normal/commit/archive identities must be supplied after execution.
Original failure controls are retained before the complete-success gate;
an independent read never changes the original scientific outcome.
"""
import json
import re
from pathlib import Path
from actor72_io import read,write,save,record,identity,manifest,verify_archive
from tba_contract import *


def tool(raw):
    value=json.loads(raw)
    if value.get('isError') is not False or len(value['content'])!=1 or value['content'][0]['type']!='text':
        raise ValueError('Exact successful original normal tool object')
    return json.loads(value['content'][0]['text'])


def descriptor(value,cap):
    if (type(value) is not dict or set(value)!={'bytes','sha256'}
        or type(value['bytes']) is not int or not 0<=value['bytes']<=cap
        or type(value['sha256']) is not str or re.fullmatch('[0-9a-f]{64}',value['sha256']) is None):
        raise ValueError('Root-supplied complete original byte identity, no pending pin')
    return value


def validate_binding(binding,source_sha):
    required={'schema','source_manifest_sha256','execution_authorized','original_job','published_commit',
              'original_output','inputs','archives','receipts'}
    if type(binding) is not dict or set(binding)!=required or binding['schema']!=INPUT_SCHEMA:
        raise ValueError('Exact independent readonly binding')
    if (binding['source_manifest_sha256']!=source_sha or binding['execution_authorized'] is not True
        or binding['original_output']!=str(OUTPUT)
        or type(binding['original_job']) is not str
        or re.fullmatch('[A-Za-z0-9_-]{8,160}',binding['original_job']) is None
        or type(binding['published_commit']) is not str
        or re.fullmatch('[0-9a-f]{40}',binding['published_commit']) is None):
        raise ValueError('Actual normal job and publication, not placeholders')
    if set(binding['inputs'])!=set(NORMAL_INPUTS+LAUNCH_HISTORY_INPUTS) or set(binding['archives'])!= {'outer','science'} or set(binding['receipts'])!= {'outer','science'}:
        raise ValueError('All exact normal and archive input roles')
    for value in binding['inputs'].values():descriptor(value,1<<20)
    for kind,cap in (('outer',2<<30),('science',1<<30)):
        descriptor(binding['archives'][kind],cap);descriptor(binding['receipts'][kind],1<<20)


def admit(binding,out,check,gate):
    source=Path(__file__).resolve().parent
    def inp(name):
        value=read(ROOT/'inputs'/name,1<<20,binding['inputs'][name])
        write(out/'normal_and_authority'/name,value)
        return value
    # Preserve every actual/historical controller original before interpretation.
    originals={name:inp(name) for name in NORMAL_INPUTS+LAUNCH_HISTORY_INPUTS}
    request=json.loads(originals['NORMAL_REQUEST.json'])
    start=tool(originals['NORMAL_START.tool.json'])
    status=tool(originals['NORMAL_STATUS.tool.json'])
    logs=tool(originals['NORMAL_LOGS.tool.json'])
    job=binding['original_job'];commit=binding['published_commit']
    original_passed=status['state']=='succeeded' and status['exit_code']==0
    check('one actual completed original normal',start['job']['id']==status['job_id']==logs['job_id']==job
        and start['reused'] is False and start['launch']['ok'] is True
        and status['state'] in ('succeeded','failed')
        and ((status['state']=='succeeded' and status['exit_code']==0) or (status['state']=='failed' and type(status['exit_code']) is int and status['exit_code']!=0))
        and all(status[k] is True for k in ('output_complete','output_durable','terminal_publication_confirmed'))
        and all(status[k] is False for k in ('automatic_retry','cancelled','timed_out')))
    for k in ('args','cwd','executable','host','idempotency_key'):
        check('START exact request '+k,start['job'][k]==request[k])
    streams={}
    for name in ('stdout','stderr'):
        item=logs[name];value=bytes.fromhex(item['bytes_hex'])
        write(out/'normal_and_authority'/('NORMAL_'+name+'.original'),value)
        check('complete original normal '+name,item['offset']==0 and item['next_offset']==item['size']==len(value)
            and item['eof'] is True and value==item['text'].encode()
            and status['log_bytes'][name]=={'seen':len(value),'stored':len(value)}
            and status['log_synced'][name] is True and status['log_errors'][name] is None
            and status['log_truncated'][name] is False)
        streams[name]=value
    pubraw=originals['ROOT_ACTUAL_PUBLICATION.json'];publication=json.loads(pubraw)
    check('actual original publication bytes',pubraw==read(OUTPUT/'PUBLICATION.original.json',65536))
    expected=json.loads(read(source/'SCIENTIFIC_REQUEST.template.json',65536))
    replacements={'PENDING_ACTUAL_PUBLISHED_COMMIT':commit,
                  'PENDING_ACTUAL_PUBLICATION_SHA256':identity(pubraw)['sha256'],
                  'PENDING_ACTUAL_COHORT_BINDING_SHA256':publication['cohort_binding_sha256']}
    expected['args']=[replacements.get(v,v) for v in expected['args']]
    from tba_launch_history import audit as audit_launch_history
    launch_history=audit_launch_history(originals,request,start,expected,tool,out,check)
    expected['idempotency_key']=SCIENTIFIC_KEY+'-launch-recovery-1'
    check('exact recovered scientific request and original budgets',request==expected
        and request['host']=='rog')
    opts=dict(zip(request['args'][3::2],request['args'][4::2]))
    check('source output and commit request',request['args'][:3]==['-I','-B',str(ORIGINAL/'execution/execute_text_block.py')]
        and opts['--source']==str(ORIGINAL/'source') and opts['--executor']==str(ORIGINAL/'execution')
        and opts['--output']==str(OUTPUT) and opts['--source-manifest']==SOURCE_SHA
        and opts['--executor-manifest']==EXECUTOR_SHA and opts['--published-commit']==commit)
    check('actual published authority',publication['commit']==commit and publication['source_manifest_sha256']==SOURCE_SHA
        and publication['executor_manifest_sha256']==EXECUTOR_SHA and publication['authorize_once']=='first_t_block_q1'
        and publication['automatic_retry'] is False and publication['automatic_adoption'] is False)
    sf=manifest(OUTPUT/'source','SOURCE_MANIFEST.json',SOURCE_SHA)
    ef=manifest(OUTPUT/'execution','EXECUTOR_MANIFEST.json',EXECUTOR_SHA)
    check('all69 copied and original source identities',len(sf)==61 and len(ef)==6
        and sf==manifest(ORIGINAL/'source','SOURCE_MANIFEST.json',SOURCE_SHA)
        and ef==manifest(ORIGINAL/'execution','EXECUTOR_MANIFEST.json',EXECUTOR_SHA)
        and sf==json.loads(read(source/'ORIGINAL_SOURCE_MANIFEST.json',1<<20))['files']
        and ef==json.loads(read(source/'ORIGINAL_EXECUTOR_MANIFEST.json',1<<20))['files'])
    save(out/'ORIGINAL_SOURCE_IDENTITIES.json',{'source':sf,'execution':ef})
    rows={}
    def keep(name,cap=16<<20):
        value=read(OUTPUT/name,cap);write(out/'originals'/name,value)
        answer=json.loads(value)
        key=name.removeprefix('science/') if name.startswith('science/') else 'outer/'+name
        rows[key]=answer
        return answer
    outerraw=read(OUTPUT.with_name(OUTPUT.name+'.OUTER_RECEIPT.json'),1<<20,binding['receipts']['outer'])
    write(out/'originals/OUTER_RECEIPT.original.json',outerraw);outer=json.loads(outerraw)
    scienceraw=read(OUTPUT/'science.RECEIPT.json',1<<20,binding['receipts']['science'])
    write(out/'originals/science.RECEIPT.json',scienceraw);science=json.loads(scienceraw)
    summary=json.loads(streams['stdout'])
    check('actual stdout original outcome and outer identity',summary['passed'] is original_passed
        and summary['archive']==binding['archives']['outer'])
    archives={}
    for kind,base,path,receipt,cap in (
      ('outer',OUTPUT,OUTPUT.with_name(OUTPUT.name+'.original.zip'),outer,2<<30),
      ('science',SCIENCE,OUTPUT/'science.original.zip',science,1<<30)):
        gate();wanted=binding['archives'][kind]
        checked=verify_archive(base,path,wanted,cap)
        save(out/(kind.upper()+'_INDEPENDENT_FULL_ARCHIVE_REVIEW.json'),{
            'original_receipt':receipt,'independent_readonly_verification':checked,
            'original_normal_status':status['state'],'original_failure_relabelled':False})
        check(kind+' full original archive and member identity',receipt['archive']['archive_record']==wanted
            and checked['archive_record']==wanted and checked['full_member_sha_and_eof_crc_checked'] is True)
        archives[kind]={'path':str(path),**checked}
    # Retain available original failure/control data before demanding success.
    # A failed original is still failed even when its saved archive is readable.
    science_names=('PROCESS.json','FAILURE.json','RESULT.json','RESULT_RETURN_BEFORE_TIME_ASSERT.json',
        'COMPLETE_RETURN_READBACK.json','ALL_CAPTURE_IDENTITIES.json','COMPLETE_ORIGINAL_EVENTS.json',
        'ACTUAL_COUNTS.json','CAPTURE_LOCATORS.json','FINAL_RETURN_INDEX.original.json',
        'CLOSE_RETURN.original.json','CLOSE_PREFIX.original.json','RETENTION_TIMING.json','SOURCE_AFTER.json',
        'IMPORTED_SOURCES.json','ENVIRONMENT_BEFORE_RETURN.json','ENVIRONMENT_AFTER_RETURN_BEFORE_ASSERT.json',
        'DISCOVERY_FILES_RETURN_BEFORE_ASSERT.json','ENVIRONMENT_PREFLIGHT_RETURN.json','NATIVE_BINDING.original.json',
        'T_OWNER_IDENTITIES.json','READBACK_MEMORY_RELEASE.json','LIMITS_RETURN_BEFORE_ASSERT.json',
        'DISK_RETURN_BEFORE_ASSERT.json','FILE_MANIFEST.json')
    outer_names=('SOURCE_AFTER.json','CHILD_REQUEST.original.json','CHILD_START.original.json','CHILD_PROCESS.original.json',
        'OUTER_ADMISSION.json','OUTER_RESULT.json','FAILURE.json','NATIVE_ORIGIN_RETURN_BEFORE_ASSERT.json',
        'NATIVE_BINDING.json','COHORT_BINDING.original.json','OPERATOR_PREPARATION.original.json','FILE_MANIFEST.json')
    missing=[]
    for name in science_names:
        relative='science/'+name
        if (OUTPUT/relative).exists():keep(relative)
        else:missing.append(relative)
    for name in outer_names:
        if (OUTPUT/name).exists():keep(name)
        else:missing.append(name)
    for name in ('stdout','stderr'):
        if (OUTPUT/(name+'.original')).exists():
            value=read(OUTPUT/(name+'.original'),65536)
            write(out/'originals'/(name+'.original'),value)
    save(out/'ORIGINAL_TERMINAL_SCOPE.json',{'job':job,'normal_status':status['state'],'exit_code':status['exit_code'],
        'controls_not_present':missing,'original_scientific_failure_relabelled':False,'old_T2_failure':OLD_FAILED_SCIENCE})
    check('complete-success path requires original science success',original_passed)
    for kind,receipt in (('outer',outer),('science',science)):
        check(kind+' original successful closed receipt',receipt['passed'] is True and receipt['error'] is None
            and receipt['finalization_errors']==[] and receipt['automatic_retry'] is False
            and receipt['archive']['verification']=={k:archives[kind][k] for k in ('archive_record','manifest','members','full_member_sha_and_eof_crc_checked')}
            and receipt['archive']['errors']==[] and all(receipt['archive'][k] is True for k in
                ('preservation_passed','within_fixed_cap','full_member_sha_and_eof_crc_checked')))
    check('all success originals present and no failure file',set(missing)=={'science/FAILURE.json','FAILURE.json'})
    child=rows['outer/CHILD_PROCESS.original.json']
    check('single original child success without timeout',child['exit_code']==0 and child['timed_out'] is False
        and rows['outer/CHILD_REQUEST.original.json']['timeout_seconds']==240
        and rows['outer/CHILD_REQUEST.original.json']['command']==rows['outer/CHILD_START.original.json']['command'])
    for name in ('stdout','stderr'):
        check('child complete original '+name,record(OUTPUT/(name+'.original'),65536)==child[name])
    proc=rows['PROCESS.json'];setup={k:True for k in ('source','environment','native_copy_admitted','cohort_binding_received',
        'study_returned','owner_words_saved','group_closed','complete_readback')}
    check('actual successful science setup and fixed180s',proc['status']=='PASSED' and proc['error'] is None
        and proc['finalization_errors']==[] and proc['setup']==setup and proc['scientific_return_received'] is True
        and proc['complete_result_capture']==COMPLETE and proc['new_encoder_calls']==proc['new_compile_runs']==0
        and proc['automatic_retry'] is False and 0<=proc['work_wall_seconds']<180
        and rows['ACTUAL_COUNTS.json']['setup']==setup)
    check('all frozen post-source identities',rows['SOURCE_AFTER.json']=={'files':sf,'unchanged':True}
        and rows['outer/SOURCE_AFTER.json']=={'science':sf,'executor':ef,'unchanged':True})
    for name,entry in rows['IMPORTED_SOURCES.json'].items():
        check('actual imported source '+name,entry['relative'] in sf and {k:entry[k] for k in ('bytes','sha256')}==sf[entry['relative']])
    check('before after dependency originals',rows['ENVIRONMENT_BEFORE_RETURN.json']['discovery_files_unchanged'] is True
        and rows['ENVIRONMENT_AFTER_RETURN_BEFORE_ASSERT.json']['discovery_files_after']==rows['DISCOVERY_FILES_RETURN_BEFORE_ASSERT.json'])
    check('native copied binding exactly preserved',rows['NATIVE_BINDING.original.json']==rows['outer/NATIVE_BINDING.json'])
    check('actual cohort source authority',record(OUTPUT/'COHORT_BINDING.original.json',65536)['sha256']
        ==opts['--cohort-binding-sha256']==publication['cohort_binding_sha256'])
    check('exact original result before later time gate',read(SCIENCE/'RESULT.json',16<<20)
        ==read(SCIENCE/'RESULT_RETURN_BEFORE_TIME_ASSERT.json',16<<20))
    save(out/'ADMISSION_RESULT.json',{'passed':True,'original_science_status':'PASSED','original_job':job,
        'source':sf,'executor':ef,'archives':archives,'old_T2_failure_preserved':OLD_FAILED_SCIENCE,
        'launch_history':launch_history,
        'new_target_source_reads':0,'new_scientific_calls':0})
    return {'rows':rows,'archives':archives,'source_files':sf,'executor_files':ef,
            'original_job':job,'original_status':'PASSED','published_commit':commit,
            'original_normal_state':status['state'],'launch_history':launch_history}
