"""Publication saved-byte/identity checks; no candidate imports/scientific calls."""
from pathlib import Path
import base64,gzip,hashlib,json,zipfile,io
O=Path(__file__).resolve().parent
CP='root_checkpoints/03_preference_and_execution/'
P=O/'originals'/CP
phase=json.loads((O/'SNAPSHOT_ROWS_PHASE1.json').read_bytes())
qp=json.loads((O/'QP_TERMINAL_SNAPSHOT.json').read_bytes())
ft=json.loads((O/'F_TERMINAL_SNAPSHOT.json').read_bytes())
old=json.loads((O.parent/'v51_checkpoint02_candidate_v1/FINAL_CANDIDATE_ROWS.json').read_bytes())['files']
old_paths={x['publication_path']:x for x in old}
refs={x['requested_relative_path']:x for x in phase['already_published_references']}
checks=[];used={};normals={};claims={}
def enc(x):return (json.dumps(x,ensure_ascii=False,sort_keys=True,indent=2)+'\n').encode()
def pin(x):return {'bytes':len(x),'sha256':hashlib.sha256(x).hexdigest(),'git_sha':hashlib.sha1(b'blob '+str(len(x)).encode()+b'\0'+x).hexdigest()}
def need(ok,label):
 if not ok:raise AssertionError(label)
 checks.append(label)
def raw(rel):
 p=P/rel
 if not p.exists():
  row=old_paths[refs[CP+rel]['already_published_path']];p=Path(row['original_snapshot'])
  value=p.read_bytes();need(pin(value)==row['original'],'reference_original:'+rel)
 else:value=p.read_bytes()
 used[rel]=pin(value);return value
def load(rel):return json.loads(raw(rel))
def unwrap(x):
 if isinstance(x,dict) and x.get('status')=='fulfilled' and 'value'in x:return unwrap(x['value'])
 if isinstance(x,dict) and 'content'in x:
  need(x.get('isError') is not True,'normal_tool_not_error')
  t=[a['text'] for a in x['content'] if a.get('type')=='text'];need(len(t)==1,'one_original_tool_text')
  return json.loads(t[0])
 return x
def normal(key,g,request,start,status,logs,state,code,stdout_original=None):
 rq=load(g+'/'+request);st=unwrap(load(g+'/'+start));ss=unwrap(load(g+'/'+status));job=st['job']
 for k in ('host','executable','args','cwd','idempotency_key'):need(job[k]==rq[k],key+'.request.'+k)
 need(ss['job_id']==job['id'] and ss['state']==state and ss.get('exit_code')==code,key+'.state')
 pieces={'stdout':[],'stderr':[]};summary={}
 for n in logs:
  l=unwrap(load(g+'/'+n));need(l['job_id']==job['id'],key+'.log_job')
  for stream in pieces:
   v=l[stream];b=bytes.fromhex(v['bytes_hex'])
   need(b.decode()==v['text'] and len(b)==v['next_offset']-v['offset'],key+'.'+stream+'.original_words')
   pieces[stream].append((v['offset'],v['next_offset'],v['size'],v['eof'],b))
 for stream,parts in pieces.items():
  end=max((v[1]for v in parts),default=0);out=bytearray(end);covered=bytearray(end)
  for a,z,size,eof,b in parts:
   need(all(not covered[i] or out[i]==word for i,word in enumerate(b,a)),key+'.'+stream+'.overlap')
   out[a:z]=b;covered[a:z]=b'\1'*len(b)
  complete=all(covered) and any(v[1]==v[2]==end and v[3]for v in parts)
  if state!='running':
   need(complete,key+'.'+stream+'.full_EOF')
   need(ss['log_bytes'][stream]=={'seen':end,'stored':end},key+'.'+stream+'.status_bytes')
  if stream=='stdout' and stdout_original is not None:need(bytes(out)==raw(g+'/'+stdout_original),key+'.stdout_original_exact')
  summary[stream]={'bytes':end,'complete_at_observation':complete,'sha256':hashlib.sha256(out).hexdigest()}
 if state!='running':
  need(ss['output_complete'] is True and ss['output_durable'] is True,key+'.normal_complete_durable')
  need(ss['timed_out'] is False and ss['cancelled'] is False,key+'.normal_not_timeout_or_cancel')
  need(all(v is False for v in ss['log_truncated'].values()) and all(v is None for v in ss['log_errors'].values()),key+'.logs_full')
 normals[key]={'job_id':job['id'],'state':state,'exit_code':code,'request':used[g+'/'+request],
               'stdout':summary['stdout'],'stderr':summary['stderr'],'later_terminal_inferred':False}

for row in phase['files']+qp['files']+ft['files']:
 r=Path(row['original_snapshot']).read_bytes();s=Path(row['local_path']).read_bytes()
 need(pin(r)==row['original'] and pin(s)==row['stored'],'publication_pins:'+row['candidate_relative_path'])
 need((gzip.decompress(s)if row['compression']else s)==r,'publication_roundtrip:'+row['candidate_relative_path'])

g='01_preference/actual'
normal('preference_producer',g,'ACTUAL_NORMAL_REQUEST.original.json','ACTUAL_START.original.json','ACTUAL_STATUS02.original.json',['ACTUAL_LOGS01.original.json'],'succeeded',0,'terminal_decoded/RECEIPT.json')
normal('preference_saved_reader',g,'SAVED_NORMAL_REQUEST.actual.json','SAVED_START.original.json','SAVED_STATUS01.original.json',['SAVED_LOGS01.original.json'],'succeeded',0,'SAVED_RESULT.original.json')
result=load(g+'/terminal_decoded/RESULT.json');receipt=load(g+'/terminal_decoded/RECEIPT.json');process=load(g+'/terminal_decoded/PROCESS.json');saved=load(g+'/SAVED_RESULT.original.json')
need(result['new_strict_evaluator_calls']==2 and result['old_evaluations_repeated']==0 and result['new_model_native_codec_target_calls']==0,'preference.actual_scope')
need(saved['passed'] is True and saved['error'] is None and saved['result']['full_CRC_EOF_SHA'] is True,'preference.saved_pass')
need(saved['result']['members']==310 and saved['result']['original_records']==[136,136] and saved['result']['new_strict_evaluations']==0,'preference.saved_counts')
need(receipt['passed'] is True and process['error'] is None and not process['closing_errors'],'preference.normal_closure')
claims['preference']={'status':'ACTUAL_PRODUCER_AND_SAVED_READER_PASS','source':result['source_manifest_sha256'],
 'new_strict_evaluations_in_original_run':2,'old_corners_repeated':0,'model_native_codec_target_calls':0,
 'archive_reported_verified_by_actual_saved_reader':saved['result']['archive'],'archive_members':310,'ordered_records':272,
 'this_publication_task_reopened_actual_archive':False,'saved_display':load('01_preference/actual_interpretation/RATIONAL_DISPLAY.json'),
 'work_seconds':process['work_wall_seconds'],'user_CPU_seconds':process['user_CPU_seconds'],'system_CPU_seconds':process['system_CPU_seconds'],
 'new_adoption_or_old_acceptance_changed':False,'frozen_exogenous_preference_is_future_profile_only':True}

g='02_F_placement/actual'
normal('F_placement_install',g,'INSTALL_NORMAL_REQUEST.original.json','INSTALL_START.original.json','INSTALL_STATUS01.original.json',['INSTALL_LOGS01.original.json'],'succeeded',0)
normal('F_placement_observer',g,'OBSERVE_NORMAL_REQUEST.actual.json','OBSERVE_START.original.json','OBSERVE_STATUS01.original.json',['OBSERVE_LOGS01.original.json'],'succeeded',0)
normal('F_placement_running_snapshot',g,'ACTUAL_NORMAL_REQUEST.original.json','ACTUAL_START.original.json','ACTUAL_STATUS03.original.json',['ACTUAL_LOGS01.original.json'],'running',None)
install=load(g+'/INSTALL_RESULT.original.json');selection=load(g+'/PLACEMENT_SELECTION.actual.json')
need(install['passed'] is True and len(install['completed'])==87 and install['candidate_calls']==0,'F_placement.install87')
claims['F_placement']={'status':'RUNNING_SNAPSHOT_THEN_AUTHORIZED_TERMINAL_ADDITION','source':install['source_manifest'],
 'placement_selection_original':selection,'work_and_close_seconds':[1200,180],'CPU_or_data_causation_proved':False}

g='03_iterative_J/current_and_start'
normal('J_environment_R2',g,'ENVIRONMENT_R2_NORMAL_REQUEST.json','ENVIRONMENT_R2_START.original.json','ENVIRONMENT_R2_STATUS03.original.json',
 ['ENVIRONMENT_R2_LOGS_%02d.original.json'%i for i in range(1,7)]+['ENVIRONMENT_R2_LOGS07.original.json'],'failed',1)
normal('J_resources',g,'RESOURCE_NORMAL_REQUEST.json','RESOURCE_START.original.json','RESOURCE_STATUS01.original.json',['RESOURCE_LOGS01.original.json'],'succeeded',0,'CURRENT_RESOURCES.actual.json')
normal('J_metadata',g,'METADATA_NORMAL_REQUEST.json','METADATA_START.original.json','METADATA_STATUS01.original.json',['METADATA_LOGS01.original.json'],'succeeded',0)
normal('J_running',g,'ACTUAL_NORMAL_REQUEST.original.json','ACTUAL_START.original.json','ACTUAL_STATUS01.original.json',[],'running',None)
env=load(g+'/ENVIRONMENT_R2_RESULT.original.json');scope=load(g+'/ROOT_CONTINUATION_SCOPE.actual.json')
need(env['passed'] is False and env['error']['type']=='TimeoutError','J.env_whole_fail')
need(env['combined_environment'] is not None and len(env['metadata_records'])==14,'J.first_full_return_and_14_records')
for i,d in enumerate(env['metadata_records'],1):
 b=raw(g+'/environment_r2_records/%04d.json'%i)
 need(d['sequence']==i and {k:pin(b)[k] for k in ('bytes','sha256')}=={k:d[k] for k in ('bytes','sha256')},'J.env_record_'+str(i))
need(scope['preflight_whole_passed'] is False and scope['repeated_preflight_after_scan_completed'] is False,'J.scope_not_whole_pass')
need(scope['producer_environment_before_and_after_full_byte_checks_unchanged'] is True,'J.producer_checks_unchanged')
need(all(env[k]==0 for k in ('candidate_calls','model_forward_calls','native_calls','projection_calls','target_reads')),'J.observer_no_science')
rq=load(g+'/ACTUAL_NORMAL_REQUEST.original.json');wrapper=[x for x in rq['args'] if len(x.encode())==508]
need(len(wrapper)==1 and hashlib.sha256(wrapper[0].encode()).hexdigest()=='c7f9bbf4a84bb1eab6c2dd856b5eb3457a4c639696cb0549a7af4dc15f7e9c67','J.exact_CPU23_preexec')
need(rq['timeout_seconds']==20100 and rq['memory_max_bytes']==16<<30,'J.original_normal_resources')
claims['iterative_J']={'status':'RUNNING_CPU23_SNAPSHOT','preflight_R2_whole_passed':False,
 'preflight_elapsed_seconds':env['elapsed_seconds'],'phases':env['inventory_timing_profile']['phases'],
 'first_returned_environment':env['combined_environment'],'records':14,'root_continuation_scope_original':scope,
 'CPU23_wrapper':pin(wrapper[0].encode()),'normal_seconds':20100,'work_seconds':18000,
 'new_weight_or_endpoint_result_in_this_snapshot':None,'resource_observation':load(g+'/CURRENT_RESOURCES.actual.json')}

g='03_iterative_J/saved_reader_install'
normal('J_reader_install',g,'INSTALL_NORMAL_REQUEST.original.json','INSTALL_START.original.json','INSTALL_STATUS02.original.json',['INSTALL_LOGS01.original.json'],'succeeded',0)
install=load(g+'/INSTALL_RESULT.original.json');r=install['complete_result']
need(install['passed'] is True and install['reader_or_model_executions']==0 and len(r['files'])==93 and len(r['AST'])==60,'J_reader.install93_AST60')
claims['J_saved_reader']={'status':'SOURCE_INSTALLED_NOT_EXECUTED','manifest':r['source_manifest'],
 'files':93,'AST':60,'elapsed_seconds':install['elapsed_seconds'],'reader_actual_result':None}

g='04_original_FULL94'
normal('original_FULL94',g,'finalized_originals/NORMAL_REQUEST.json','SCIENCE_START.original.json','ORIGINAL_FULL94_STATUS13.original.json',['ORIGINAL_FULL94_LOGS01.original.json'],'failed',124)
process=load(g+'/terminal_decoded/PROCESS.json');failure=load(g+'/terminal_decoded/FAILED_PREFIX.json')
info=load(g+'/TERMINAL_FILES_INFO01.original.json')
need(len(info)==4,'FULL94.four_exact_path_observations')
for i,n in ((0,'RECEIPT.json'),(3,'RESULT.json')):
 v=info[i]['value'];need(v['isError'] is True and any('FileNotFoundError' in c.get('text','') and n in c.get('text','') for c in v['content']),'FULL94.missing_'+n)
for i,n in ((1,'PROCESS.json'),(2,'FAILED_PREFIX.json')):
 d=unwrap(info[i]);b=raw(g+'/terminal_decoded/'+n)
 need(d['size']==len(b) and d['sha256']==hashlib.sha256(b).hexdigest(),'FULL94.full_original_'+n)
need(process['passed_before_archive'] is False and process['work_expired'] is True and process['all72_lanes_complete'] is False,'FULL94.work_failure')
need(process['error']['message']==failure['message'],'FULL94.failure_message')
claims['original_FULL94']={'status':'FAILED_EXIT124','source':process['source_manifest_sha256'],
 'work_wall_seconds':process['math_wall_seconds'],'user_CPU_seconds':process['math_user_cpu_seconds'],
 'system_CPU_seconds':process['math_system_cpu_seconds'],'failure':failure,
 'RESULT_and_RECEIPT_file_queries':'Both exact path FileNotFoundError originals retained.',
 'complete_archive_or_scientific_decision_available':False,'native_complete':process['native_complete'],
 'native_commands_partial':process['native_commands'],'native_contexts_partial':process['native_contexts'],
 'all72_lanes_complete':False,'cached_successor_result_inferred':False}

g='05_exact_allocation/actual'
normal('QP_install',g,'INSTALL_NORMAL_REQUEST.original.json','INSTALL_START.original.json','INSTALL_STATUS01.original.json',['INSTALL_LOGS01.original.json'],'succeeded',0)
normal('QP_actual',g,'ACTUAL_NORMAL_REQUEST.original.json','ACTUAL_START.original.json','ACTUAL_STATUS01.original.json',['ACTUAL_LOGS01.original.json'],'succeeded',0,'terminal_decoded/RECEIPT.json')
review=load(g+'/ROOT_READBACK_REVIEW.json');result=load(g+'/terminal_decoded/RESULT.json');receipt=load(g+'/terminal_decoded/RECEIPT.json');report=load(g+'/terminal_decoded/ARCHIVE_REPORT.json')
need(review['passed'] is True and receipt['passed'] is True and result['passed'] is True,'QP.actual_and_saved_review_pass')
need(result['counts']==review['actual_counts'],'QP.result_actual_counts_same')
need(review['complete_members']==42 and review['nested_source_members']==42 and review['complete_records']==34,'QP.complete_saved_counts')
need(review['saved_reader_source_imports_or_solver_calls']==0 and review['original_same_run_independent_KKT_checks_not_reexecuted'] is True,'QP.saved_review_no_solver_replay')
need({k:qp['full_archive'][k] for k in ('bytes','sha256')}==review['archive'],'QP.whole_archive_pin')
need(report['member_count']==42 and report['passed'] is True,'QP.report42')
for r in qp['members']:
 need(report['members'][r['name']]=={k:r[k] for k in ('bytes','sha256')},'QP.complete_member:'+r['name'])
claims['exact_allocation']={'status':'ACTUAL_SIX_CASE_QUALIFICATION_AND_SAVED_ORIGINAL_REVIEW_PASS',
 'source':review['source_manifest_sha256'],'job_id':review['job_id'],'counts':review['actual_counts'],
 'actual_cases':review['actual_cases'],'actual_negative_controls':review['actual_negative_controls'],
 'work_seconds':review['work_seconds'],'whole_seconds':review['elapsed_seconds_at_receipt'],
 'user_CPU_seconds':review['user_cpu_seconds'],'system_CPU_seconds':review['system_cpu_seconds'],
 'max_rss_kib':review['max_rss_kib'],'archive':review['archive'],'archive_members':42,
 'J1_implemented_or_model_quality_claimed':False,'root_saved_verification_script_not_reexecuted_here':True}

g='02_F_placement/actual'
normal('F_placement_terminal',g,'ACTUAL_NORMAL_REQUEST.original.json','ACTUAL_START.original.json','ACTUAL_STATUS05.original.json',['ACTUAL_LOGS01.original.json','ACTUAL_LOGS02.original.json'],'failed',1)
log=unwrap(load(g+'/ACTUAL_LOGS02.original.json'));receipt=load(g+'/terminal_decoded/forward_once_v1.RECEIPT.json')
need(bytes.fromhex(log['stdout']['bytes_hex'])==raw(g+'/terminal_decoded/forward_once_v1.RECEIPT.json')+b'\n','F.receipt_stdout_exact_plus_single_LF')
result=load(g+'/terminal_decoded/RESULT.json');index=load(g+'/terminal_decoded/INDEX.json')
need(receipt['passed'] is False and receipt['exit_code']==1 and result['passed'] is False,'F.terminal_failure')
need(result['error']['type']=='WorkExpired' and 'audio_tower' in result['error']['traceback'] and 'F.softplus' in result['error']['traceback'],'F.original_failure_stage')
need(len(index['events'])==len(index['attempts'])==21,'F.complete_21_observation_count')
samples=[]
for i,(e,a) in enumerate(zip(index['events'],index['attempts'])):
 b=raw(g+'/performance_decoded/'+e['name']);sample=json.loads(b)
 need({k:pin(b)[k]for k in ('bytes','sha256')}=={k:e[k]for k in ('bytes','sha256')}==a['intended'] and a['complete'] is True,'F.sample_pin_'+str(i))
 need(sample['sequence']==i and sample['affinity']==[3],'F.sample_sequence_CPU_'+str(i))
 for key in ('cpu_stat','proc_io','main_thread_schedstat'):
  d=sample[key];r=d['original_utf8'].encode()
  need(len(r)==d['bytes'] and hashlib.sha256(r).hexdigest()==d['sha256'],'F.original_proc_'+str(i)+'.'+key)
 samples.append(sample)
need(result['execution_observation']['index']['sha256']==pin(raw(g+'/terminal_decoded/INDEX.json'))['sha256'],'F.index_result_identity')
need(samples[3]['stage']=='model_environment_open_complete_four_mode_forward_begin' and samples[3]['original_call_checkpoint']['requested']==0,'F.model_open_checkpoint')
need(samples[-1]['original_call_checkpoint']['last_call']=={'attempted':True,'durable':False,'id':8,'returned':False,'role':'model_forward'},'F.incomplete_call8')
need(receipt['artifact']['bytes']==13717897 and receipt['artifact']['members']==119 and receipt['artifact']['sha256']=='8bbf19742e7f269d3ab8477945a847b85bd21b71591509e7eb170ebdb72c3e9e','F.reported_failure_archive')
claims['F_placement'].update({'status':'FAILED_EXIT1_WORK_DEADLINE','original_running_snapshots_retained':True,
 'failure_type':result['error']['type'],'failure_path':'audio_tower self_attn F.softplus',
 'receipt_wall_seconds':receipt['wall_seconds'],'observation_after_archive':receipt['execution_observation_after_archive'],
 'model_environment_open_complete_seconds':samples[3]['elapsed_since_entry_seconds'],
 'complete_performance_samples':21,'incomplete_call':samples[-1]['original_call_checkpoint'],
 'reported_archive':receipt['artifact'],'archive_downloaded_here':False,
 'wall_minus_CPU_is_not_IO_measurement':True,'complete_four_mode_forward_succeeded':False})

def github_original(path):
 outer=json.loads(path.read_bytes());need(outer.get('isError') is not True,'github_read_not_error:'+path.name)
 d=outer['structuredContent'];text=d['content']
 need(all(c in 'ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789+/=\r\n\t 'for c in text),'github_base64_charset:'+path.name)
 raw_bytes=base64.b64decode(''.join(text.split()),validate=True)
 need(d['encoding']=='base64' and d['size']==len(raw_bytes) and d['sha']==pin(raw_bytes)['git_sha'],'github_exact_blob:'+path.name)
 return raw_bytes,d
pre,pre_meta=github_original(O/'ROOT_README_PREIMAGE_TOOL.original.json')
need(pin(pre)=={'bytes':1980,'sha256':'3c915990d467fea157500c5e00c71ce77f703fa96d0753a015048cba1157a389','git_sha':'27b74d11c83ec90528406359424bfbd14e3dd63e'},'root_README_exact_preimage')
core=[]
for row in old:
 if '/core_controls/' not in row['publication_path']:continue
 name=Path(row['publication_path']).name
 b,d=github_original(O/'baseline_originals'/(name+'.TOOL.original.json'))
 need(pin(b)==row['stored'],'unchanged_core_control:'+name)
 r=gzip.decompress(b)if row['compression']else b
 need(pin(r)==row['original'],'unchanged_core_control_original:'+name)
 core.append({'publication_path':row['publication_path'],'stored':row['stored'],'original':row['original'],
 'compression':row['compression'],'api_original':pin((O/'baseline_originals'/(name+'.TOOL.original.json')).read_bytes()),'update_required':False})
need(len(core)==10,'ten_original_core_controls_synchronized')
out={'schema':'repo_audit.v51.checkpoint03.saved-metadata-review.v1','passed':True,
 'base_head':phase['base_head'],'checks':checks,'check_count':len(checks),'normal_groups':normals,
 'claims':claims,'used_originals':used,'core_controls':core,'root_README_preimage':pin(pre),
 'source_archive_checks':phase['source_archives'],'new_H_calls':0,'new_scientific_calls':0,
 'candidate_modules_imported':0,'Git_ref_tree_commit_writes':0,
 'scope':'Only saved bytes, JSON identity/state, hashes, original trace text, and source AST; root scientific runs are cited, never replayed.'}
out_raw=enc(out)
q=O/'SAVED_METADATA_REVIEW.json'
if q.exists():need(q.read_bytes()==out_raw,'existing_saved_review_exact')
else:q.write_bytes(out_raw)
print(json.dumps({'passed':True,'checks':len(checks),'normals':len(normals),'core_controls':len(core),'bytes':len(out_raw)},sort_keys=True))
