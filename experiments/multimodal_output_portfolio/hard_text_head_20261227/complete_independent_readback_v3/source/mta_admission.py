"""Independent original normal, source and full-archive read-only gates."""
import json
from pathlib import Path
from actor72_io import read,write,save,record,identity,manifest,verify_archive
from mta_contract import *

def tool(raw):
    x=json.loads(raw)
    if x.get('isError') is not False or len(x['content'])!=1 or x['content'][0]['type']!='text':raise ValueError('Complete original tool object')
    return json.loads(x['content'][0]['text'])

def admit(binding,out,check,gate):
    def input_raw(name):
        raw=read(ROOT/'inputs'/name,1<<20,binding['inputs'][name]);write(out/'normal_and_authority'/name,raw);return raw
    # The first independent audit failed; the scientific job did not change.
    v1root=Path('/home/qian-qi/work/ndu-missing-text-readonly-29c21622-20261227-v1')
    v1out=v1root/'first_readback_v1'
    v1start=tool(input_raw('V1_ACTUAL_START.tool.json'))
    v1status=tool(input_raw('V1_ACTUAL_STATUS_01.tool.json'))
    v1logs=tool(input_raw('V1_ACTUAL_LOGS_01.tool.json'))
    check('prior read-only failure remains failed',v1start['job']['id']==v1status['job_id']==v1logs['job_id']=='1a2b5db79b1-d253-39c12' and v1status['state']=='failed' and v1status['exit_code']==1 and v1status['output_complete'] is True and v1status['output_durable'] is True and v1status['timed_out'] is False and v1status['automatic_retry'] is False and v1start['reused'] is False)
    for stream,n in (('stdout',5031),('stderr',0)):
        v=v1logs[stream];b=bytes.fromhex(v['bytes_hex'])
        check('prior read-only full stream:'+stream,v['offset']==0 and v['next_offset']==v['size']==len(b)==n and v['eof'] is True and v['text'].encode()==b and v1status['log_bytes'][stream]=={'seen':n,'stored':n} and v1status['log_synced'][stream] is True)
    oldreceipt=json.loads(v1logs['stdout']['text'])
    oldpin={'bytes':2964321,'sha256':'6377196328729be7c2455f20e6164a863a0e76566ff297edb92c2e0bbee73344'}
    oldverified=verify_archive(v1out,v1out.with_name(v1out.name+'.original.zip'),oldpin,LIMITS['file_cap'])
    check('complete first audit failed archive',oldverified['members']==52 and oldreceipt['passed'] is False and oldreceipt['finalization_errors']==[] and oldreceipt['new_scientific_calls']==0 and oldreceipt['error']['type']=='ValueError' and oldreceipt['error']['message']=='Finite retained graph bound' and oldreceipt['archive']['verification']==oldverified)
    for name in ('PROCESS.json','FAILURE.json','FILE_MANIFEST.json'):
        check('exact prior audit original:'+name,input_raw('V1_'+name)==read(v1out/name,1<<20))
    oldchecks=json.loads(read(v1out/'CHECKS.json',1<<20))
    check('first audit exact completed frontier',oldchecks['passed'] is False and len(oldchecks['checks'])==3661 and all(x['passed'] is True for x in oldchecks['checks']) and oldchecks['checks'][-1]['check']=='returned and durable indexed:call_000486_return')
    check('prior reader and source retained',manifest(v1root/'source','SOURCE_MANIFEST.json','1286b528417817025e9ae9ce8ba1689a02b93ab15d315cb0f45e8ae47117da77')==json.loads(read(v1out/'SOURCE_AFTER.json',65536))['files'])
    save(out/'PRIOR_READONLY_FAILURE_REVIEW.json',{'prior_failed_job_id':v1status['job_id'],'original_failed_archive':oldverified,'completed_checks':3661,'next_saved_request':'call_000507_request','next_capture_sequence':963,'next_manifest_sha256':'cf42debcfadae38db95406feb74dde59870b95ae0f8a58cf5c3a617a1e0eef02','new_scientific_calls':0,'original_failure_relabelled':False})
    # Preserve the failed V2 that completed all2353 graphs; no relabeling.
    v2root=Path('/home/qian-qi/work/ndu-missing-text-readonly-29c21622-20261227-v2');v2out=v2root/'first_readback_v2'
    s2=tool(input_raw('V2_ACTUAL_START.tool.json'));t2=tool(input_raw('V2_ACTUAL_STATUS_01.tool.json'));l2=tool(input_raw('V2_ACTUAL_LOGS_01.tool.json'))
    check('second read-only failure remains failed',s2['job']['id']==t2['job_id']==l2['job_id']=='1a2b5e22d16-d253-39da7' and s2['reused'] is False and t2['state']=='failed' and t2['exit_code']==1 and t2['output_complete'] is True and t2['output_durable'] is True and t2['timed_out'] is False and t2['automatic_retry'] is False)
    for stream,n in (('stdout',2677),('stderr',0)):
        v=l2[stream];b=bytes.fromhex(v['bytes_hex'])
        check('second read-only full stream:'+stream,v['offset']==0 and v['next_offset']==v['size']==len(b)==n and v['eof'] is True and v['text'].encode()==b and t2['log_bytes'][stream]=={'seen':n,'stored':n} and t2['log_synced'][stream] is True)
    r2=json.loads(l2['stdout']['text']);p2={'bytes':7833272,'sha256':'d4ba82fc5fd00d5f5b3fed75b06211e7ea5232f116bb4dae94ad00975663f29c'}
    a2=verify_archive(v2out,v2out.with_name(v2out.name+'.original.zip'),p2,LIMITS['file_cap'])
    check('complete second failed audit archive',a2['members']==64 and r2['passed'] is False and r2['finalization_errors']==[] and r2['new_scientific_calls']==0 and r2['error']['type']=='ValueError' and r2['error']['message']=='Read-only check failed: original reference domain' and r2['archive']['verification']==a2)
    for name in ('PROCESS.json','FAILURE.json','FILE_MANIFEST.json'):
        check('exact second audit original:'+name,input_raw('V2_'+name)==read(v2out/name,1<<20))
    c2=json.loads(read(v2out/'CHECKS.json',1<<20))
    check('second audit complete typed frontier',c2['passed'] is False and len(c2['checks'])==8712 and all(x['passed'] is True for x in c2['checks'][:-1]) and c2['checks'][-1]=={'check':'original reference domain','passed':False})
    g2=json.loads(read(v2out/'COMPLETE_GRAPH_VISITS.json',1<<20))
    check('second audit complete graph counts',g2['all2353_complete_graphs_decoded'] is True and len(g2['graphs'])==2353 and g2['fixed_visit_cap']==4_000_000 and g2['fixed_depth_cap']==256 and g2['max_actual_visits']<=4_000_000)
    check('second reader/source unchanged',manifest(v2root/'source','SOURCE_MANIFEST.json','ee46505bbc1f8d5ea0bc831182af0b083ba8f7489406bd85592cd3176a80ecb9')==json.loads(read(v2out/'SOURCE_AFTER.json',65536))['files'])
    save(out/'SECOND_READONLY_FAILURE_REVIEW.json',{'failed_job_id':t2['job_id'],'archive':a2,'completed_checks':8711,'failed_check':'original reference domain','complete_graphs':2353,'max_actual_visits':g2['max_actual_visits'],'failure_relabelled':False,'new_scientific_calls':0})
    req=json.loads(input_raw('NORMAL_REQUEST.original.json'))
    start=tool(input_raw('START_TOOL.original.json'));status=tool(input_raw('STATUS_TOOL.original.json'));logs=tool(input_raw('LOGS_TOOL.original.json'))
    check('exact original normal job',start['job']['id']==status['job_id']==logs['job_id']==JOB and start['reused'] is False and start['launch']['ok'] is True and start['job']['launch_error'] is None)
    check('successful complete normal',status['state']=='succeeded' and status['exit_code']==0 and all(status[k] is True for k in ('output_complete','output_durable','terminal_publication_confirmed')) and all(status[k] is False for k in ('automatic_retry','cancelled','timed_out')))
    check('fixed original normal resources',req['host']=='rog' and req['executable']=='/usr/bin/python3.14' and req['cwd']==str(ORIGINAL) and req['timeout_seconds']==300 and req['memory_max_bytes']==2<<30 and req['cpu_quota_percent']==100 and req['nice']==15 and req['idempotency_key']=='ndu-missing-text-hard-head-first-q1-29c21622-20261226-v2')
    for k in ('args','cwd','executable','host','idempotency_key'):check('START exact request:'+k,start['job'][k]==req[k])
    check('normal environment names',sorted(req['env'])==start['job']['env_keys'])
    argv=req['args'];opts=dict(zip(argv[3::2],argv[4::2]))
    check('exact original isolated entry',argv[:3]==['-I','-B',str(ORIGINAL/'execution/execute_missing_text.py')] and opts['--source']==str(ORIGINAL/'source') and opts['--executor']==str(ORIGINAL/'execution') and opts['--output']==str(SCIENCE_OUTPUT) and opts['--source-manifest']==SOURCE_SHA and opts['--executor-manifest']==EXECUTOR_SHA and opts['--published-commit']==COMMIT)
    streams={}
    for name,n in (('stdout',168),('stderr',0)):
        d=logs[name];b=bytes.fromhex(d['bytes_hex']);streams[name]=b
        check('normal full stream:'+name,d['offset']==0 and d['eof'] is True and d['next_offset']==d['size']==len(b)==n and d['text'].encode()==b and status['log_bytes'][name]=={'seen':n,'stored':n} and status['log_synced'][name] is True and status['log_errors'][name] is None and status['log_truncated'][name] is False)
        write(out/'normal_and_authority'/('NORMAL_'+name.upper()+'.original'),b)
    pubraw=input_raw('ROOT_ACTUAL_PUBLICATION.json');pub=json.loads(pubraw)
    check('actual original publication',pubraw==read(SCIENCE_OUTPUT/'PUBLICATION.original.json',65536) and identity(pubraw)['sha256']==opts['--publication-sha256'] and pub['commit']==COMMIT and pub['source_manifest_sha256']==SOURCE_SHA and pub['executor_manifest_sha256']==EXECUTOR_SHA and pub['authorize_once']=='first_hard_text_q1' and pub['original_failed_G_preserved'] is True and pub['automatic_adoption'] is False and pub['automatic_retry'] is False)
    sf=manifest(SCIENCE_OUTPUT/'source','SOURCE_MANIFEST.json',SOURCE_SHA);ef=manifest(SCIENCE_OUTPUT/'execution','EXECUTOR_MANIFEST.json',EXECUTOR_SHA)
    check('complete source membership',len(sf)==91 and len(ef)==4 and manifest(ORIGINAL/'source','SOURCE_MANIFEST.json',SOURCE_SHA)==sf and manifest(ORIGINAL/'execution','EXECUTOR_MANIFEST.json',EXECUTOR_SHA)==ef)
    for group,files in (('source',sf),('execution',ef)):
        for n,p in files.items():check('source exact bytes:'+group+'/'+n,record(SCIENCE_OUTPUT/group/n,1<<20)==p)
    def keep(name):
        raw=read(SCIENCE_OUTPUT/name,LIMITS['file_cap']);write(out/'originals'/name,raw);return json.loads(raw)
    raw=read(SCIENCE_OUTPUT.with_name(SCIENCE_OUTPUT.name+'.OUTER_RECEIPT.json'),65536)
    write(out/'originals/OUTER_RECEIPT.original.json',raw);outer=json.loads(raw);science=keep('science.RECEIPT.json')
    normal_summary=json.loads(streams['stdout'])
    check('normal complete archive summary',normal_summary['passed'] is True and normal_summary['archive']==OUTER)
    archives={}
    for label,root,path,pin,n,r in [('outer',SCIENCE_OUTPUT,SCIENCE_OUTPUT.with_name(SCIENCE_OUTPUT.name+'.original.zip'),OUTER,177,outer),('science',SCIENCE_OUTPUT/'science',SCIENCE_OUTPUT/'science.original.zip',SCIENCE,64,science)]:
        gate();v=verify_archive(root,path,pin,LIMITS['file_cap'])
        check(label+' whole SHA and all live/member CRC bytes',v['members']==n and r['archive']['verification']==v and r['archive']['archive_record']==pin and r['archive']['errors']==[] and all(r['archive'][k] is True for k in ('preservation_passed','within_fixed_cap','full_member_sha_and_eof_crc_checked')))
        check(label+' complete successful receipt',r['passed'] is True and r['error'] is None and r['finalization_errors']==[] and r['automatic_retry'] is False and r['automatic_adoption'] is False)
        archives[label]={'path':str(path),**v}
    keep('FILE_MANIFEST.json')
    names=('RESULT.json','RESULT_RETURN_BEFORE_TIME_ASSERT.json','PROCESS.json','ACTUAL_COUNTS.json','CAPTURE_LOCATORS.json','ALL_CAPTURE_IDENTITIES.json','COMPLETE_RETURN_READBACK.json','FINAL_RETURN_INDEX.original.json','COMPLETE_ORIGINAL_EVENTS.json','CLOSE_RETURN.original.json','CLOSE_PREFIX.original.json','RETENTION_TIMING.json','SOURCE_AFTER.json','IMPORTED_SOURCES.json','ENVIRONMENT_BEFORE_RETURN.json','ENVIRONMENT_AFTER_RETURN_BEFORE_ASSERT.json','DISCOVERY_FILES_RETURN_BEFORE_ASSERT.json','ENVIRONMENT_PREFLIGHT_RETURN.json','NATIVE_BINDING.original.json','OWNER_ARCHIVE_IDENTITIES.json','FILE_MANIFEST.json')
    rows={n:keep('science/'+n) for n in names}
    for n in ('SOURCE_AFTER.json','CHILD_REQUEST.original.json','CHILD_START.original.json','CHILD_PROCESS.original.json','OUTER_ADMISSION.json','OUTER_RESULT.json','SUCCESS_RETURN_BEFORE_ASSERT.json','NATIVE_ORIGIN_RETURN_BEFORE_ASSERT.json','NATIVE_BINDING.json'):rows['outer/'+n]=keep(n)
    child=rows['outer/CHILD_PROCESS.original.json']
    check('original single child successful',child['exit_code']==0 and child['timed_out'] is False and rows['outer/CHILD_REQUEST.original.json']['timeout_seconds']==240 and rows['outer/CHILD_REQUEST.original.json']['command']==rows['outer/CHILD_START.original.json']['command'])
    for n in ('stdout','stderr'):
        raw=read(SCIENCE_OUTPUT/(n+'.original'),65536);write(out/'originals'/(n+'.original'),raw);check('complete child stream:'+n,identity(raw)==child[n])
    child_summary=json.loads(read(SCIENCE_OUTPUT/'stdout.original',65536));check('child actual archive summary',child_summary['passed'] is True and child_summary['archive']==SCIENCE)
    result=rows['RESULT.json'];process=rows['PROCESS.json']
    check('exact original result pin',record(SCIENCE_OUTPUT/'science/RESULT.json',1<<20)=={'bytes':290444,'sha256':RESULT_SHA} and result==rows['RESULT_RETURN_BEFORE_TIME_ASSERT.json'])
    check('original successful scientific return',result['schema']=='ndu.missing-text.actual.v1' and result['passed'] is True and result['published_commit']==COMMIT and result['source_manifest_sha256']==SOURCE_SHA and result['executor_manifest_sha256']==EXECUTOR_SHA and result['original_G_status']=='FAILED' and result['original_G_job']=='1a2b565350d-d253-387ab' and result['successful_readonly_job']=='1a2b574323e-d253-38b30' and result['automatic_adoption'] is False and result['training_rows_only']==[8,9] and result['new_target_source_reads']==result['new_QVI_encoder_VJP_FD_compile']==0)
    check('process full success',process['status']=='PASSED' and process['error'] is None and process['finalization_errors']==[] and process['scientific_return_received'] is True and all(v is True for v in process['setup'].values()) and 0<=process['work_wall_seconds']<180 and process['work_wall_seconds']==result['work_wall_seconds'])
    check('all source after words',rows['SOURCE_AFTER.json']=={'files':sf,'unchanged':True} and rows['outer/SOURCE_AFTER.json']=={'science':sf,'executor':ef,'unchanged':True})
    for n,p in rows['IMPORTED_SOURCES.json'].items():check('actual source import:'+n,p['relative'] in sf and {k:p[k] for k in ('bytes','sha256')}==sf[p['relative']])
    check('original dependency before-after identity',rows['ENVIRONMENT_BEFORE_RETURN.json']['discovery_files_unchanged'] is True and rows['ENVIRONMENT_AFTER_RETURN_BEFORE_ASSERT.json']['discovery_files_after']==rows['DISCOVERY_FILES_RETURN_BEFORE_ASSERT.json'])
    check('same native copied binding',rows['NATIVE_BINDING.original.json']==rows['outer/NATIVE_BINDING.json'])
    save(out/'ADMISSION_RESULT.json',{'passed':True,'source_files':sf,'executor_files':ef,'archives':archives,'original_job_id':JOB,'original_G_status':'FAILED','new_scientific_calls':0})
    return {'rows':rows,'result':result,'archives':archives,'source_files':sf,'executor_files':ef}
