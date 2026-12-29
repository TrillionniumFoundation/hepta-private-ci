"""Exact FAILED scientific source plus independently completed readonly audit.

Only already-saved output/source/archives are opened. Private source inputs are
never reopened; scientific target words can only come from original captures.
"""
import json
from pathlib import Path
from actor72_io import read,write,save,record,identity,manifest,verify_archive
from tba_contract import *

def tool(raw):
    x=json.loads(raw)
    if x.get('isError') is not False or len(x['content'])!=1 or x['content'][0]['type']!='text':raise ValueError('Exact original normal tool object')
    return json.loads(x['content'][0]['text'])

def admit(binding,out,check,gate):
    def inp(name):
        raw=read(ROOT/'inputs'/name,1<<20,binding['inputs'][name]);write(out/'normal_and_authority'/name,raw);return raw
    oldroot=Path('/home/qian-qi/work/ndu-text-block-readonly-29c21622-20261227-v1');oldout=oldroot/'first_readback_v1'
    oldstart=tool(inp('V1_ACTUAL_START.tool.json'));oldstatus=tool(inp('V1_ACTUAL_STATUS.tool.json'));oldlogs=tool(inp('V1_ACTUAL_LOGS.tool.json'))
    check('previous readonly audit remains failed',oldstart['job']['id']==oldstatus['job_id']==oldlogs['job_id']=='1a2b626814d-d253-3ac21' and oldstart['reused'] is False and oldstatus['state']=='failed' and oldstatus['exit_code']==1 and oldstatus['output_complete'] is True and oldstatus['output_durable'] is True and oldstatus['timed_out'] is False)
    for stream,size in (('stdout',1606),('stderr',0)):
        v=oldlogs[stream];data=bytes.fromhex(v['bytes_hex']);check('previous full readonly stream '+stream,v['offset']==0 and v['size']==v['next_offset']==len(data)==size and v['eof'] is True and v['text'].encode()==data and oldstatus['log_bytes'][stream]=={'seen':size,'stored':size})
    prior=verify_archive(oldout,oldout.with_name(oldout.name+'.original.zip'),{'bytes':34537,'sha256':'66fadecf757d06fecf456e8547a9ccc4dbea0f77a36bd999dc4ed5d7625bab2a'},64<<20)
    prior_checks=json.loads(read(oldout/'CHECKS.json',1<<20));prior_result=json.loads(oldlogs['stdout']['text'])
    check('previous exact admission assertion',len(prior_checks['checks'])==84 and all(r['passed'] is True for r in prior_checks['checks'][:-1]) and prior_checks['checks'][-1]=={'check':'science complete archive/live/member/CRC','passed':False} and prior_result['passed'] is False and prior_result['error']['message']=='Read-only check failed: science complete archive/live/member/CRC')
    check('previous audit source kept',manifest(oldroot/'source','SOURCE_MANIFEST.json','567c0a0b59eb9615b7f3f2290dea9aa1c484feb6a9ea6a4ec46e7f1380eb729e')==json.loads(read(oldout/'SOURCE_AFTER.json',65536))['files'])
    save(out/'PREVIOUS_READONLY_FAILURE.json',{'job':oldstatus['job_id'],'archive':prior,'original_scientific_calls':0,'relabelled':False,'specific_fix':'Require exact original archive_verify MemoryError and new independent full archive verification, not false original success flags.'})
    request=json.loads(inp('NORMAL_REQUEST.json'));start=tool(inp('NORMAL_START.tool.json'))
    status=tool(inp('NORMAL_STATUS.tool.json'));logs=tool(inp('NORMAL_LOGS.tool.json'))
    check('actual original failed normal',start['job']['id']==status['job_id']==logs['job_id']==JOB and start['reused'] is False and start['launch']['ok'] is True and status['state']=='failed' and status['exit_code']==1 and all(status[k] is True for k in ('output_complete','output_durable','terminal_publication_confirmed')) and all(status[k] is False for k in ('automatic_retry','cancelled','timed_out')))
    check('original fixed resources',request['host']=='rog' and request['executable']=='/usr/bin/python3.14' and request['cwd']==str(ORIGINAL) and request['timeout_seconds']==300 and request['memory_max_bytes']==2<<30 and request['cpu_quota_percent']==100 and request['nice']==15 and request['idempotency_key']=='ndu-text-block-development-n2-first-q1-29c21622-20261226-v2')
    for k in ('args','cwd','executable','host','idempotency_key'):check('START exact request '+k,start['job'][k]==request[k])
    argv=request['args'];check('original isolated entry',argv[:4]==['-I','-S','-B',str(ORIGINAL/'execution/execute_text_block.py')])
    opts=dict(zip(argv[4::2],argv[5::2]))
    check('original source and output',opts['--source']==str(ORIGINAL/'source') and opts['--executor']==str(ORIGINAL/'execution') and opts['--output']==str(OUTPUT) and opts['--source-manifest']==SOURCE_SHA and opts['--executor-manifest']==EXECUTOR_SHA and opts['--published-commit']==COMMIT)
    streams={}
    for n,size in (('stdout',171),('stderr',423)):
        v=logs[n];raw=bytes.fromhex(v['bytes_hex']);streams[n]=raw
        check('complete original normal '+n,v['offset']==0 and v['next_offset']==v['size']==len(raw)==size and v['eof'] is True and raw==v['text'].encode() and status['log_bytes'][n]=={'seen':size,'stored':size} and status['log_synced'][n] is True and status['log_errors'][n] is None and status['log_truncated'][n] is False)
        write(out/'normal_and_authority'/('NORMAL_'+n+'.original'),raw)
    pub=inp('ROOT_ACTUAL_PUBLICATION.json')
    check('actual original publication bytes',pub==read(OUTPUT/'PUBLICATION.original.json',65536) and identity(pub)['sha256']==opts['--publication-sha256'])
    p=json.loads(pub);check('published scientific authority',p['commit']==COMMIT and p['source_manifest_sha256']==SOURCE_SHA and p['executor_manifest_sha256']==EXECUTOR_SHA and p['authorize_once']=='first_t_block_q1' and p['automatic_retry'] is False and p['automatic_adoption'] is False)
    sf=manifest(OUTPUT/'source','SOURCE_MANIFEST.json',SOURCE_SHA);ef=manifest(OUTPUT/'execution','EXECUTOR_MANIFEST.json',EXECUTOR_SHA)
    check('whole source membership',len(sf)==60 and len(ef)==6 and sf==manifest(ORIGINAL/'source','SOURCE_MANIFEST.json',SOURCE_SHA) and ef==manifest(ORIGINAL/'execution','EXECUTOR_MANIFEST.json',EXECUTOR_SHA))
    for group,files in (('source',sf),('execution',ef)):
        for n,pin in files.items():check('frozen source '+group+'/'+n,record(OUTPUT/group/n,2<<20)==pin)
    def keep(n,cap=16<<20):
        raw=read(OUTPUT/n,cap);write(out/'originals'/n,raw);return json.loads(raw)
    raw=read(OUTPUT.with_name(OUTPUT.name+'.OUTER_RECEIPT.json'),1<<20);write(out/'originals/OUTER_RECEIPT.original.json',raw);outer=json.loads(raw)
    science=keep('science.RECEIPT.json');summary=json.loads(streams['stdout'])
    check('failed normal complete archive identity',summary['passed'] is False and summary['archive']==OUTER)
    archives={}
    for label,base,path,receipt,pin,cap in (
      ('outer',OUTPUT,OUTPUT.with_name(OUTPUT.name+'.original.zip'),outer,OUTER,2<<30),
      ('science',SCIENCE,OUTPUT/'science.original.zip',science,science['archive']['archive_record'],1<<30)):
        gate();v=verify_archive(base,path,pin,cap)
        if label=='outer':
            check('outer complete archive/live/member/CRC',v==receipt['archive']['verification'] and receipt['archive']['archive_record']==pin and receipt['archive']['errors']==[] and all(receipt['archive'][k] is True for k in ('preservation_passed','within_fixed_cap','full_member_sha_and_eof_crc_checked')))
        else:
            check('exact original science archive_verify MemoryError',record(OUTPUT/'science.RECEIPT.json',65536)=={'bytes':4554,'sha256':'455f3af9a43f7622c0a32e26ec18abef25ad16ebc5ef5e08ae8dad3272d5db5e'} and pin=={'bytes':85769439,'sha256':'bca4a8e7f4fe1a666ae916da5593e1ccfa2824bd7ae34ed214c2879c515bbe42'} and receipt['archive']['verification'] is None and receipt['archive']['errors']==[{'message':'','stage':'archive_verify','type':'MemoryError'}] and receipt['archive']['preservation_passed'] is False and receipt['archive']['full_member_sha_and_eof_crc_checked'] is False and receipt['archive']['within_fixed_cap'] is True and receipt['archive']['partial_originals_preserved'] is True)
            check('independent science complete full archive verification',v['archive_record']==pin and v['full_member_sha_and_eof_crc_checked'] is True and v['members']==27)
        save(out/(label.upper()+'_INDEPENDENT_FULL_ARCHIVE_REVIEW.json'),{'original_receipt_flags_preserved':receipt['archive'],'independent_readonly_verification':v,'original_science_status':'FAILED'})
        check(label+' original failed receipt preserved',receipt['passed'] is False and receipt['error'] is not None and receipt['finalization_errors']==[] and receipt['automatic_retry'] is False)
        archives[label]={'path':str(path),**v}
    names=('PROCESS.json','FAILURE.json','ACTUAL_COUNTS.json','CAPTURE_LOCATORS.json','FINAL_RETURN_INDEX.original.json','CLOSE_RETURN.original.json','CLOSE_PREFIX.original.json','RETENTION_TIMING.json','SOURCE_AFTER.json','IMPORTED_SOURCES.json','ENVIRONMENT_BEFORE_RETURN.json','ENVIRONMENT_AFTER_RETURN_BEFORE_ASSERT.json','DISCOVERY_FILES_RETURN_BEFORE_ASSERT.json','ENVIRONMENT_PREFLIGHT_RETURN.json','NATIVE_BINDING.original.json','T_OWNER_IDENTITIES.json','FILE_MANIFEST.json')
    rows={n:keep('science/'+n) for n in names}
    for n in ('SOURCE_AFTER.json','CHILD_REQUEST.original.json','CHILD_START.original.json','CHILD_PROCESS.original.json','OUTER_ADMISSION.json','OUTER_RESULT.json','FAILURE.json','NATIVE_ORIGIN_RETURN_BEFORE_ASSERT.json','NATIVE_BINDING.json','COHORT_BINDING.original.json','OPERATOR_PREPARATION.original.json','FILE_MANIFEST.json'):rows['outer/'+n]=keep(n)
    child=rows['outer/CHILD_PROCESS.original.json']
    check('single child failed without timeout',child['exit_code']==1 and child['timed_out'] is False and rows['outer/CHILD_REQUEST.original.json']['timeout_seconds']==240 and rows['outer/CHILD_REQUEST.original.json']['command']==rows['outer/CHILD_START.original.json']['command'])
    for n in ('stdout','stderr'):
        raw=read(OUTPUT/(n+'.original'),65536);write(out/'originals'/(n+'.original'),raw);check('original child '+n,identity(raw)==child[n])
    f=rows['FAILURE.json'];proc=rows['PROCESS.json']
    check('exact historical post-return MemoryError',f['type']=='MemoryError' and f['message']=='Unable to allocate 2.01 MiB for an array with shape (263168,) and data type float64' and 'readback=readback_all' in f['traceback'] and 'tb2_artifacts.py' in f['traceback'] and 'decode_capture' in f['traceback'] and proc['error']==f)
    expected_setup=dict(source=True,environment=True,native_copy_admitted=True,cohort_binding_received=True,study_returned=True,owner_words_saved=True,group_closed=True,complete_readback=False)
    check('returned science is not original success',proc['status']=='FAILED' and proc['setup']==expected_setup and f['setup']==expected_setup and proc['finalization_errors']==[] and proc['scientific_return_received'] is True and proc['complete_result_capture']==COMPLETE and proc['new_encoder_calls']==proc['new_compile_runs']==0 and not (SCIENCE/'RESULT.json').exists())
    check('all frozen post-source identities',rows['SOURCE_AFTER.json']=={'files':sf,'unchanged':True} and rows['outer/SOURCE_AFTER.json']=={'science':sf,'executor':ef,'unchanged':True})
    for n,pin in rows['IMPORTED_SOURCES.json'].items():check('actual import source '+n,pin['relative'] in sf and {k:pin[k] for k in ('bytes','sha256')}==sf[pin['relative']])
    check('dependency before after',rows['ENVIRONMENT_BEFORE_RETURN.json']['discovery_files_unchanged'] is True and rows['ENVIRONMENT_AFTER_RETURN_BEFORE_ASSERT.json']['discovery_files_after']==rows['DISCOVERY_FILES_RETURN_BEFORE_ASSERT.json'])
    check('native copied binding',rows['NATIVE_BINDING.original.json']==rows['outer/NATIVE_BINDING.json'])
    check('cohort binding exact source authority',record(OUTPUT/'COHORT_BINDING.original.json',65536)['sha256']==opts['--cohort-binding-sha256']==p['cohort_binding_sha256'])
    save(out/'ADMISSION_RESULT.json',{'passed':True,'original_science_status':'FAILED','original_job':JOB,'source':sf,'executor':ef,'archives':archives,'exact_failure':f,'science_return_received':True,'no_scientific_replay':True})
    return {'rows':rows,'archives':archives,'source_files':sf,'executor_files':ef}
