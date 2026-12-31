from pathlib import Path
import ast,copy,hashlib,json,sys,traceback,types
D=Path('/home/qq/hepta-razr-daf91a-20261231/release022')
C=D/'controller568766022-r1/controller'
O=D/'failure-cleanup-candidate-r1'
SRC=Path('/home/qq/hepta-razr-daf91a-20261231/release022/controller568766023-r1/controller/source/ordinary_task_driver.py')
F=json.loads((O/'PRIVATE-REPLAY-FIXTURE.json').read_bytes())
STATE=F['state']; BASE=F['observation']['general']
TASK=BASE['task_id'];RID=BASE['recovery_ids'][0]
ROOT='files/general-app-v1/'+TASK+'/'
RECOVERY=ROOT+'recovery-'+RID+'/'
START=ROOT+'GENERAL-PERMISSION-START.json';END=ROOT+'GENERAL-PERMISSION-RESULT.json'
TERM=ROOT+'RESULT.json';RESOURCE=ROOT+'RESOURCE-RESULT.json'
ORIGIN=RECOVERY+'retired-owner-origin.json';PROOF=RECOVERY+'absence-proof.json'
RECEIPT=RECOVERY+'RESULT.json';JOURNAL=RECOVERY+'original-journal.json'
def sha(b):return hashlib.sha256(b).hexdigest()
def ref(p):
 b=p.read_bytes();return {'path':str(p),'bytes':len(b),'sha256':sha(b)}
def write(p,v):p.write_text(json.dumps(v,ensure_ascii=False,indent=2)+'\n')
def encoded(v):return (json.dumps(v,ensure_ascii=False,indent=2)+'\n').encode()
def load(label):
 source=((O/'PARENT-ordinary_task_driver.py') if label=='parent' else SRC).read_bytes()
 ns={'__name__':'offline_retired_failure_'+label,'__file__':str(SRC)}
 exec(compile(source,str(SRC),'exec'),ns)
 return types.SimpleNamespace(**ns)
def rehash(data,path):
 r=data['files'][path];raw=encoded(r['value']);r.update(bytes=len(raw),sha256=sha(raw),original_utf8=raw.decode())
def linked_rehash(data):
 for p in list(data['files']):rehash(data,p)
 origin=data['files'][ORIGIN]['value']
 for leaf in ('RESULT.json','RESOURCE-RESULT.json','GENERAL-PERMISSION-START.json','GENERAL-PERMISSION-RESULT.json'):
  r=data['files'][ROOT+leaf];origin['original_files'][leaf]={'bytes':r['bytes'],'sha256':r['sha256']}
 j=data['files'][JOURNAL]['sha256'];origin['journal_sha256']=j;rehash(data,ORIGIN)
 for p in (PROOF,RECEIPT):
  data['files'][p]['value']['journal_sha256']=j
  data['files'][p]['value']['retired_owner_origin_sha256']=data['files'][ORIGIN]['sha256']
  rehash(data,p)
def run(m,data,state,validate_runtime=False):
 return m.general_reconcile({'general':data},state,validate_runtime=validate_runtime)
def rejected_control(v):
 return (v.get('cleanup_known') is not True and v.get('recovered_current_absence') is not True
         and v.get('goal_verified') is not True and v.get('tool_workflow_complete') is not True)
def pointer(data,path,keys,value):
 d=data['files'][path]['value']
 for k in keys[:-1]:d=d[k]
 d[keys[-1]]=value
def main():
 label=sys.argv[1];m=load(label)
 out={'schema':'hepta.retired-pre-handoff-failure-qualification.v1','label':label,'phone_operations':0,
      'input_mutations':0,'original_phone_records_modified':False,
      'scope':'HOST-only saved-byte regression, never fresh phone authority',
      'source':ref((O/'PARENT-ordinary_task_driver.py') if label=='parent' else SRC)}
 try:v=run(m,copy.deepcopy(BASE),copy.deepcopy(STATE))
 except Exception as e:
  out['actual_fixture']={'accepted':False,'error':str(e),'traceback':traceback.format_exc()}
  if label=='candidate':write(Path('/home/qq/hepta-razr-daf91a-20261231/release022/ctrip-preparation-budget-candidate-r1/consumer-next-r1/actual023-controller-qualified-r1/122-QUALIFICATION.json'),out);print(json.dumps(out,ensure_ascii=False));return 1
 else:out['actual_fixture']={'accepted':True,'control':v}
 if label=='parent':
  out['passed']=out['actual_fixture'].get('accepted') is False and out['actual_fixture'].get('error')=='GeneralApp retired handoff flag differs: runtime_handoff_observed'
  write(Path('/home/qq/hepta-razr-daf91a-20261231/release022/ctrip-preparation-budget-candidate-r1/consumer-next-r1/actual023-controller-qualified-r1/122-PARENT-REPLAY-NOT-EXECUTED.json'),out);print(json.dumps({'passed':out['passed'],'parent_error':out['actual_fixture'].get('error'),'result':ref(Path('/home/qq/hepta-razr-daf91a-20261231/release022/ctrip-preparation-budget-candidate-r1/consumer-next-r1/actual023-controller-qualified-r1/122-PARENT-REPLAY-NOT-EXECUTED.json'))},ensure_ascii=False));return 0 if out['passed'] else 1
 assert v['cleanup_known'] is True and v['active'] is False and v['recovered_current_absence'] is True
 assert v['goal_verified'] is False and v['model_reported_complete'] is False and v['tool_workflow_complete'] is False
 assert v['error']=='后台响应提前结束' and v['task_id']==TASK and v['owner_sha256']==STATE['instruction_sha256']
 out['actual_fixture']['failure_retained']=True
 out['actual_fixture']['business_qualified']=False
 # The exact runtime validation remains enabled and independent of cleanup.
 rv=run(m,copy.deepcopy(BASE),copy.deepcopy(STATE),True)
 assert rv['runtime_verified'] is True and rv['target_verified'] is True and rv['cleanup_known'] is True
 assert rv['goal_verified'] is False and rv['model_reported_complete'] is False and rv['tool_workflow_complete'] is False
 out['runtime_enabled_replay']={k:rv[k] for k in ('runtime_verified','target_verified','cleanup_known','goal_verified','model_reported_complete','tool_workflow_complete','phase','error')}
 cases=[]
 def add(name,path,keys,value):
  cases.append((name,lambda d,s,p=path,k=keys,v=value:pointer(d,p,k,v)))
 for key,val in [('runtime_handoff_observed',True),('runtime_handoff_observed',None),('runtime_handoff_observed',0),
                 ('runtime_handoff_initial',{}),('runtime_handoff_latest',{}),('preparation_completed',True),
                 ('worker_admitted',True),('worker',{}),('worker_drained',False),('retired',False),
                 ('business_model_used',True),('business_success_claimed',True),('grants_action_authority',True),
                 ('permission_grant_supported',True),('serialized_evidence_is_authority',True),
                 ('error',''),('error',None),('error','different failure'),('finished_elapsed_ms',803404887)]:
  add('permission_'+key+'_'+repr(val),END,[key],val)
 for key,val in [('runtime_handoff_observed',True),('root_handoff_is_pending',False),
                 ('automatic_retry',True),('controller_locator_is_authority',True),('business_model_used',True),
                 ('permission_grant_supported',True),('serialized_evidence_is_authority',True),
                 ('start_attempt_id','0'*32),('start_attempt_request_sha256','0'*64),
                 ('owner_sha256','0'*64),('generation','00000000-0000-0000-0000-000000000000'),
                 ('controller_ui_locator','invalid')]:
  add('start_'+key,START,[key],val)
 for key,val in [('goal_verified',True),('model_reported_complete',True),('tool_workflow_complete',True),
                 ('model_rounds',1),('routing_model_requests',1),('action_attempts',1),('physical_input_count',1),
                 ('model_rounds',False),('steps',[{}]),('grounding_rejections',[{}]),('result_proof',{}),
                 ('hcsn_flight_preparation',{}),('hcsn_jd_query_workflow',{}),('cleanup_known',True),
                 ('error','other failure'),('external_model_used',True),('cancellation_worker_drained',False),
                 ('visual_capture_drained',False)]:
  add('task_'+key+'_'+repr(val),TERM,[key],val)
 for key,val in [('business_goal_verified',True),('action_attempts',1),('physical_input_count',1),
                 ('cleanup_known',True),('original_task_error','different failure'),('error','different failure'),
                 ('cancellation_worker_drained',False)]:
  add('resource_'+key,RESOURCE,[key],val)
 for key,val in [('owner_cleanup_requested',False),('operation_retired',False),('action_claim_drained',False),
                 ('permission_worker_drained',False),('model_task_cleanup_known',False),
                 ('provides_cleanup_proof',True),('broker_exit_claimed',True),('business_deadline_extended',True),
                 ('historical_cleanup_rewritten',True),('grants_action_authority',True),
                 ('independent_current_absence_required',False)]:
  add('origin_'+key,ORIGIN,[key],val)
 for key,val in [('current_absence_verified',False),('cleanup_known',False),('physical_device_identity_unchanged',False),
                 ('historical_cleanup_rewritten',True),('automatic_resume',True),('grants_action_authority',True),
                 ('current_boot_count',87),('request_id','00000000-0000-0000-0000-000000000000'),
                 ('task_id','0'*32),('generation','00000000-0000-0000-0000-000000000000')]:
  add('absence_'+key,PROOF,[key],val)
 for sample in ('before','after'):
  for keys,val in [(['model_workers_absent'],False),(['model_task_id'],'0'*32),
                   (['processes','complete'],False),(['processes','old_creator_absent'],False),
                   (['displays','complete'],False),(['displays','include_disabled'],False),
                   (['displays','exact_name_absent'],False),(['displays','recorded_id_absent'],False),
                   (['live','complete'],False),(['live','recorded_display_empty'],False),
                   (['live','target_task_ids'],[99]),(['recents','target_absent'],False)]:
   add('absence_'+sample+'_'+'_'.join(keys),PROOF,[sample]+keys,val)
 add('physical_identity_changed',PROOF,['after','physical','0'],'0'*64)
 add('wrong_current_apk',PROOF,['current_controller','source_sha256'],'0'*64)
 add('wrong_current_package',PROOF,['current_controller','package'],'org.invalid')
 add('wrong_current_version',PROOF,['current_controller','version_code'],568766021)
 for key,val in [('current_absence_verified',False),('journal_retired',False),('exit_observed',False),
                 ('exit_code',1),('stdout_eof',False),('stdout_overflow',True),('stdout_read_failed',True)]:
  add('receipt_'+key,RECEIPT,[key],val)
 cases.append(('wrong_instruction',lambda d,s:s.__setitem__('instruction_sha256','0'*64)))
 def activate(d,s):
  d['files']['files/general-app.active.v1.json']=copy.deepcopy(d['files'][JOURNAL]);d['active_present']=True;d['active_absence_bracketed']=False
 cases.append(('current_active_journal_retained',activate))
 outcomes=[]
 for name,mutate in cases:
  data,state=copy.deepcopy(BASE),copy.deepcopy(STATE);mutate(data,state);linked_rehash(data)
  try:control=run(m,data,state)
  except (RuntimeError,ValueError,KeyError,TypeError,AttributeError) as e:outcomes.append({'case':name,'rejected':True,'error':str(e)})
  else:
   ok=rejected_control(control);outcomes.append({'case':name,'rejected':ok,'cleanup_known':control.get('cleanup_known'),'goal_verified':control.get('goal_verified'),'phase':control.get('phase')})
  assert outcomes[-1]['rejected'],name
 # Missing independent evidence must not borrow the failed original close.
 for path in (PROOF,ORIGIN,RECEIPT,JOURNAL,START,END,TERM,RESOURCE):
  data,state=copy.deepcopy(BASE),copy.deepcopy(STATE);data['files'].pop(path)
  try:control=run(m,data,state)
  except (RuntimeError,ValueError,KeyError,TypeError,AttributeError) as e:outcomes.append({'case':'missing_'+path.rsplit('/',1)[-1],'rejected':True,'error':str(e)})
  else:outcomes.append({'case':'missing_'+path.rsplit('/',1)[-1],'rejected':rejected_control(control),'cleanup_known':control.get('cleanup_known'),'goal_verified':control.get('goal_verified'),'phase':control.get('phase')})
  assert outcomes[-1]['rejected'],path
 out['negative_cases']=outcomes;out['negative_count']=len(outcomes);out['passed']=True
 out['actual023_source_unchanged']=sha(SRC.read_bytes())=='dc723297eab24f37362f60a0635a8016283c8878b60e7a24e00248185a9f03b3'
 out['current022_parent_binding_unchanged']=sha((C/'BINDING.json').read_bytes())=='418a07fd53ac082f7fc4a546f0cd03cd5fcb02f36aee1eb55daf465d31224287'
 assert out['actual023_source_unchanged'] and out['current022_parent_binding_unchanged']
 write(Path('/home/qq/hepta-razr-daf91a-20261231/release022/ctrip-preparation-budget-candidate-r1/consumer-next-r1/actual023-controller-qualified-r1/122-QUALIFICATION.json'),out)
 print(json.dumps({'passed':True,'negative_count':len(outcomes),'failure_cleanup':{k:v[k] for k in ('phase','cleanup_known','recovered_current_absence','goal_verified','model_reported_complete','tool_workflow_complete','error')},'runtime_enabled':out['runtime_enabled_replay'],'qualification':ref(Path('/home/qq/hepta-razr-daf91a-20261231/release022/ctrip-preparation-budget-candidate-r1/consumer-next-r1/actual023-controller-qualified-r1/122-QUALIFICATION.json'))},ensure_ascii=False))
 return 0
if __name__=='__main__':raise SystemExit(main())
