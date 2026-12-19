"""ROOT text/hash/JSON/integer coverage inspection of two frozen recovery requests."""
import base64,hashlib,json,re
from pathlib import Path
R=Path('/tmp/hepta-ndu-root-20261218-recovered');p=json.loads((R/'recoveries_source_packet.json').read_text());originals=json.loads((R/'recoveries_original_packet.json').read_text());checks=[]
def check(n,v):checks.append({'name':n,'ok':bool(v)})
def ident(b):return {'bytes':len(b),'sha256':hashlib.sha256(b).hexdigest(),'git_blob':hashlib.sha1(b'blob '+str(len(b)).encode()+b'\0'+b).hexdigest()}
check('original_plan_git',ident(p['plan'].encode())['git_blob']=='8e79b282d38ca272c06632b23b1fc5e020213cd4')
check('successful_base_source_git',ident(p['base_source'].encode())['git_blob']=='12935499b94fdf83827c6196e7e2815d94253340')
plan=json.loads(p['plan']);canonical={x['id']:x for x in plan['extents']}
def func(s,name):
 lines=s.splitlines(keepends=True);start=next(i for i,l in enumerate(lines) if l.startswith('def '+name+'('));end=start+1
 while end<len(lines) and (not lines[end].strip() or lines[end][0].isspace()):end+=1
 while end>start and not lines[end-1].strip():end-=1
 return ''.join(lines[start:end])
summaries=[]
for s in p['stages']:
 n=s['phase'];tag=str(n)+':';d=s['delivery'];files=s['files'];source=files[f'recover_epic{n}.py'];delta=json.loads(files['EXACT_DELTA.json']);binding=json.loads(files['BINDING.json']);request=json.loads(files['PROCESS.json']);create=json.loads(files['CREATE_SOURCE.json']);sub=json.loads(files['SUBRANGE_PLAN.json'])
 for row in d['files']:
  got=ident(files[row['path']].encode())
  for k in ('bytes','sha256','git_blob'):check(tag+row['path']+':'+k,got[k]==row[k])
  if 'lines' in row:check(tag+row['path']+':lines',len(files[row['path']].splitlines())==row['lines'])
 forward=p['base_source']
 for i,x in enumerate(delta['replacements']):
  check(tag+'forward_unique:'+str(i),forward.count(x['before'])==1);forward=forward.replace(x['before'],x['after'],1)
 check(tag+'exact_forward',forward==source);inverse=source
 for i,x in enumerate(reversed(delta['replacements'])):
  check(tag+'inverse_unique:'+str(i),inverse.count(x['after'])==1);inverse=inverse.replace(x['after'],x['before'],1)
 check(tag+'exact_inverse',inverse==p['base_source'])
 check(tag+'replacement_count',len(delta['replacements'])==(19 if n==11 else 27))
 for name in delta['unchanged_functions']:check(tag+'unchanged_function:'+name,func(source,name)==func(p['base_source'],name))
 check(tag+'create_decodes_exact_source',base64.b64decode(create['data_base64'])==source.encode() and create['expected_version']=='absent')
 source_path=f'/home/qian-qi/HeptaRuntimeTasks/ndu-fixed-input-epic{n}-subranges-20261218-v1.py'
 check(tag+'create_scope',create['host']=='desktop' and create['path']==source_path)
 check(tag+'bound_argv',request['args']==['-I','-S','-B','-u',source_path,ident(source.encode())['sha256'],ident(files['BINDING.json'].encode())['sha256']])
 check(tag+'exact_stdin',request['stdin']==files['BINDING.json'])
 check(tag+'runtime_resources',request['host']=='desktop' and request['executable']=='/home/qian-qi/HeptaRuntimeTasks/ndu-natural36-desktop-20261217-v1/venv/bin/python' and request['cwd']=='/home/qian-qi/HeptaRuntimeTasks' and request['env']=={'PYTHONUNBUFFERED':'1','PYTHONDONTWRITEBYTECODE':'1'} and request['timeout_seconds']==900 and request['memory_max_bytes']==1073741824 and request['cpu_quota_percent']==100 and request['nice']==5)
 check(tag+'bound_plan',binding['subrange_plan']==sub)
 status_raw=binding['failed_status_original'];status=json.loads(status_raw);a=d['actual_failed_attempt']
 check(tag+'actual_normal_H_status',ident(status_raw.encode())['git_blob']==a['status_git'] and status['job_id']==a['job_id'] and status['state']=='failed' and status['exit_code']==2 and status['output_complete'] and status['output_durable'] and status['terminal_publication_confirmed'] and not status['timed_out'] and not status['cancelled'])
 raw=originals['receipts'][str(n)].encode();receipt=json.loads(raw)
 check(tag+'actual_original_receipt',ident(raw)==binding['failed_receipt'] and ident(raw)['git_blob']==a['receipt_git'])
 failed=[x for x in receipt['transfers'] if not x['complete']];ids=[x['id'] for x in failed]
 check(tag+'exact_failed_selection',ids==sub['failed_extent_ids']==(['e150','e151','e155','e160','e164'] if n==11 else ['e168','e171','e176','e178']))
 check(tag+'old_failure_preserved',not receipt['complete'] and receipt['exit_code']==2 and len(receipt['transfers'])==16 and sum(x['complete'] for x in receipt['transfers'])==a['complete_canonical'])
 check(tag+'old_partial_bytes',sum(x['written_bytes'] for x in failed)==(27262976 if n==11 else 21855966) and all(x['partial_identity_verified'] is False for x in failed))
 for record in [x for x in originals['records'] if x['phase']==n]:
  rr=next(x for x in failed if x['id']==record['id']);trim={k:v for k,v in rr.items() if k!='record_original_identity'}
  check(tag+'actual_failed_record:'+record['id'],ident(record['raw'].encode())==rr['record_original_identity'] and json.loads(record['raw'])==trim)
 expected=[]
 for key in ids:
  e=canonical[key];check(tag+'canonical_'+key,e['bytes']==8388608 and e['last']+1-e['first']==8388608 and all(next(x for x in failed if x['id']==key)[k]==v for k,v in e.items()))
  for i in range(4):
   first=e['first']+i*2097152;row={k:e[k] for k in ('url','etag','last_modified','object_id','object_index','total_bytes')};row.update(id=key+'_p'+str(i),parent_extent_id=key,part_index=i,first=first,last=first+2097151,bytes=2097152);expected.append(row)
 check(tag+'all_derived_ranges',sub['parts']==expected)
 for row in sub['parts']:check(tag+'range_'+row['id'],0<=row['first']<=row['last']<row['total_bytes'] and row['last']+1-row['first']==2097152)
 check(tag+'network_and_storage_totals',len(expected)==sub['total_get_requests']==4*len(ids) and sub['total_http_body_bytes']==2097152*len(expected) and sub['new_payload_storage_bytes']==2*sub['total_http_body_bytes'])
 check(tag+'no_replay_or_new_boundary',sub['network_retries']==0 and sub['automatic_next_task'] is False and sub['old_partials_reused'] is False and sub['max_concurrent_http_requests']==2 and sub['checkpoint_seconds']==840 and sub['memory_bytes']==1073741824)
 if n==11:check(tag+'unknown_predecessor_retained',receipt['original_historical_execution_outcome']=='unknown' and receipt['original_cost'] is None and receipt['current_process_quiescence_verified'] is False and receipt['future_original_launch_fenced'] is True)
 summaries.append({'phase':n,'source':ident(source.encode()),'canonical_count':len(ids),'new_GETs':len(expected),'new_body_bytes':sub['total_http_body_bytes'],'old_partial_bytes_not_read':sum(x['written_bytes'] for x in failed),'failed_records_independently_read_by_ROOT':len([x for x in originals['records'] if x['phase']==n]),'all_old_records_required_before_network_by_source':True})
report={'schema':'hepta.root.epic11-12-recovery-source-reception.v1','checks':checks,'check_count':len(checks),'failed_checks':[x for x in checks if not x['ok']],'stages':summaries,'root_full_semantic_read':{'phase11_source':372,'phase11_protocol':60,'phase11_peer':41,'phase12_source':363,'phase12_protocol':58,'phase12_peer':33},'normal_failed_H_status_bound':True,'phase12_two_failed_metadata_records_not_independently_received':True,'phase12_source_requires_all_four_before_GET':True,'old_partial_payloads_read':False,'candidate_execution_AST_or_import':False,'dispatch_performed_by_this_inspector':False,'full_video_checks_still_required':True}
(R/'recoveries_source_ROOT_RECEPTION.json').write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n')
print(json.dumps({'check_count':len(checks),'failed_checks':report['failed_checks'],'stages':summaries}))
if report['failed_checks']:raise SystemExit(1)
