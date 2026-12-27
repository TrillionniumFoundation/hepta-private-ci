"""Independently read source, controls and normal evidence; no candidate import."""
from pathlib import Path
import hashlib,json
W=Path('/workspace/scratch/29c21622cfa1');R=Path(__file__).resolve().parent
P=R/'preparation';S=W/'repo_audit_range_generate_group_v3/source'
A=W/'repo_audit_generation_v3_preexecution_review_v1'
checks=[]
def read(p):return json.loads(p.read_bytes())
def unwrap(p):
 x=read(p);assert not x.get('isError',False),p
 return x.get('structuredContent') or json.loads('\n'.join(z['text'] for z in x['content'] if z['type']=='text'))
def pin(b):return {'bytes':len(b),'sha256':hashlib.sha256(b).hexdigest()}
def check(n,c):
 checks.append({'name':n,'passed':bool(c)})
 if not c:raise AssertionError(n)
h=read(A/'READY_HANDOFF.json');src={p.name:pin(p.read_bytes()) for p in S.iterdir() if p.is_file()}
seen={}
for path in sorted(P.glob('source_*.tool-result.json')):
 for item in unwrap(path)['files']:
  name=Path(item['path']).name;check('unique_remote_source:'+name,name not in seen)
  check('exact_remote_source:'+name,item['text'].encode()==(S/name).read_bytes())
  seen[name]=pin(item['text'].encode())
check('all55_remote_published_sources',seen==src and len(seen)==55)
for x in h['records']:
 check('handoff_original:'+str(Path(x['path']).relative_to(A)),pin(Path(x['path']).read_bytes())=={k:x[k] for k in ('bytes','sha256')})
controls={Path(x['path']).name:x['text'].encode() for x in unwrap(P/'controls.tool-result.json')['files']}
for name in ('SOURCE_BEFORE_AFTER.json','STATIC_PROCESS.original.json','STATIC_RECEIPT.json','STATIC_RESULT.json'):
 check('direct_original_control:'+name,controls[name]==(A/'static_originals'/name).read_bytes())
check('original_normal_request',controls['NORMAL_REQUEST.original.json']==(A/'normal/REQUEST.original.json').read_bytes())
check('original_request_before_static',controls['ndu-natural400-range-generate-score-29c21622-20261226-v3.STATIC_REQUEST.original.json']==controls['NORMAL_REQUEST.original.json'])
before_after=json.loads(controls['SOURCE_BEFORE_AFTER.json'])
check('all55_before_and_after',before_after['equal'] is True and before_after['before']==before_after['after']==src)
process=json.loads(controls['STATIC_PROCESS.original.json']);result=json.loads(controls['STATIC_RESULT.json']);receipt=json.loads(controls['STATIC_RECEIPT.json'])
check('original_process_passed',process==h['actual_process'] and process['status']=='PASSED' and process['errors']==[])
check('ast_only_37',process['python_ast_compile_count']==37 and process['completed_source_members']==55)
check('zero_candidate_model_target_network',all(process[k]==0 for k in ('candidate_calls','candidate_imports','model_calls','target_reads','network_calls')))
check('result_and_receipt_complete',result['passed'] is True and receipt['passed'] is True and receipt['errors']==[] and receipt['source_only'] is True)
status=unwrap(P/'normal_status.tool-result.json');logs=unwrap(P/'normal_logs.tool-result.json')
check('correct_normal_job',status['job_id']==logs['job_id']==h['job_id']==process['job_before']==process['job_after'])
check('normal_successful_complete_durable',status['state']=='succeeded' and status['exit_code']==0 and status['output_complete'] and status['output_durable'] and not status['timed_out'] and not status['cancelled'] and not status['automatic_retry'])
for stream,size in [('stdout',563),('stderr',0)]:
 x=logs[stream];b=bytes.fromhex(x['bytes_hex'])
 check('complete_normal_stream:'+stream,x['eof'] is True and x['offset']==0 and x['next_offset']==x['size']==len(b)==size and x['text'].encode()==b)
 check('original_normal_stream:'+stream,b==(A/'normal'/(stream+'.original.bin')).read_bytes())
 check('durable_stream:'+stream,status['log_synced'][stream] and not status['log_truncated'][stream] and status['log_errors'][stream] is None)
info=unwrap(P/'archive_info.tool-result.json')
check('root_whole_archive_SHA',info['size']==h['archive']['bytes']==1707820 and info['sha256']==h['archive']['sha256']==receipt['archive']['sha256'])
check('producer_full_original_archive_check',receipt['archive']['crc_and_member_bytes_verified'] is True and receipt['archive']['members']==63)
(R/'ROOT_PREPARATION_CHECKS.json').write_text(json.dumps(checks,indent=2)+'\n')
summary={'schema':'natural400.generation-v3.root-preparation-review.v1','status':'ACCEPTED_FOR_ONE_FROZEN_GENERATION',
 'normal_job':h['job_id'],'source_commit':h['source_commit'],'source_manifest_sha256':h['source_manifest_sha256'],
 'root_checks':len(checks),'all_checks_passed':all(x['passed'] for x in checks),'all55_remote_source_bytes_independently_read':True,
 'full_normal_streams':[563,0],'actual_ast_only_count':37,'producer_all63_archive_CRC_and_bytes_accepted':True,
 'root_independent_whole_archive_SHA':{k:info[k] for k in ('size','sha256')},
 'root_full_archive_member_download_repeated':False,'new_scientific_or_candidate_module_calls':0}
(R/'ROOT_PREPARATION_REVIEW.json').write_text(json.dumps(summary,indent=2)+'\n')
print(json.dumps(summary))
