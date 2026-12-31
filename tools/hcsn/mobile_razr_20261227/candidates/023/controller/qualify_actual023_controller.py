#!/usr/bin/env python3
"""HOST-only consumer boundaries using saved fixtures, never phone authority."""
from pathlib import Path
import ast,copy,hashlib,json,sys,types,shutil
D=Path(__file__).resolve().parent
ROOT=Path('/home/qq/hepta-razr-daf91a-20261231/release022')
LIVE=ROOT/'controller568766023-r1/controller/source'
O=ROOT/'failure-cleanup-candidate-r1'
def ref(p):p=Path(p);b=p.read_bytes();return {'path':str(p),'bytes':len(b),'sha256':hashlib.sha256(b).hexdigest()}
def main():
 out=Path(sys.argv[1]).resolve();assert out.parent==D
 checks=[]
 def yes(v,label):
  assert v,label
  checks.append({'case':label,'pass':True})
 def reject(label,f):
  try:f()
  except (RuntimeError,ValueError,KeyError,TypeError,AttributeError) as e:
   checks.append({'case':label,'pass':True,'refusal':str(e)});return
  raise AssertionError(label+' accepted')
 manifest=json.loads((out/'DERIVATION.json').read_text());product=manifest['exact_product']
 shutil.copytree(LIVE/'protocol',out/'protocol',ignore=shutil.ignore_patterns('__pycache__'))
 for p in LIVE.glob('*.py'):
  if p.name not in ('ordinary_task_driver.py','ordinary_controller_handoff.py'):
   q=out/p.name
   if not q.exists():q.write_bytes(p.read_bytes())
 ns={'__name__':'offline_future_budget_consumer','__file__':str(out/'ordinary_task_driver.py')}
 exec(compile((out/'ordinary_task_driver.py').read_bytes(),ns['__file__'],'exec'),ns);m=types.SimpleNamespace(**ns);m.load_protocol()
 qns={'__name__':'saved_fixture_linkage'}
 exec(compile((O/'qualify_failure_cleanup.py').read_bytes(),str(O/'qualify_failure_cleanup.py'),'exec'),qns)
 BASE=qns['BASE'];STATE=qns['STATE'];START=qns['START'];END=qns['END'];ORIGIN=qns['ORIGIN'];JOURNAL=qns['JOURNAL'];TERM=qns['TERM'];RESOURCE=qns['RESOURCE'];PROOF=qns['PROOF']
 rehash=qns['linked_rehash']
 current=m.general_reconcile({'general':copy.deepcopy(BASE)},copy.deepcopy(STATE),validate_runtime=True)
 yes(current['cleanup_known'] is True and current['goal_verified'] is False and current['runtime_verified'] is True and current['error']=='后台响应提前结束','exact original failure cleanup and runtime validation retained')
 def data_at(span):
  data=copy.deepcopy(BASE);began=data['files'][START]['value']['started_elapsed_ms']
  data['files'][START]['value']['deadline_elapsed_ms']=began+span
  data['files'][END]['value']['deadline_elapsed_ms']=began+span
  rehash(data);return data
 def state_at(future=True):
  state=copy.deepcopy(STATE)
  if future:state.update(product)
  return state
 def retired(data,state,identity_mutator=None):
  journal,jref=m._general_post_file(data,JOURNAL,True,262144)
  identity=m.general_journal_identity(journal,state);identity.update(raw_journal=journal,journal_sha256=jref['sha256'])
  if identity_mutator:identity_mutator(identity)
  vals=[m._general_post_file(data,p,True,262144) for p in (ORIGIN,TERM,RESOURCE)]
  return m._general_retired_owner_origin(data,state,identity,vals[0][0],vals[0][1],vals[1][0],vals[1][1],vals[2][0],vals[2][1])
 retired(data_at(21500),state_at(False));yes(True,'current product original retired interval accepted')
 retired(data_at(30000),state_at());yes(True,'exact new product retired thirty second preparation accepted only as original failure evidence')
 reject('new product maximum plus one rejected',lambda:retired(data_at(30001),state_at()))
 reject('old current product never extends',lambda:retired(data_at(30000),state_at(False)))
 for key,value in [('version_code',product['version_code']+1),('version_code',str(product['version_code'])),('version_name','unbound'),('apk_sha256','a'*64),('target_user',0),('target_user',True),('target_package','com.jingdong.app.mall')]:
  st=state_at();st[key]=value;reject('exact product domain '+key+' '+repr(value),lambda st=st:retired(data_at(30000),st))
 reject('verified target package mismatch retains old interval',lambda:retired(data_at(30000),state_at(),lambda i:i['target'].__setitem__('package','com.jingdong.app.mall')))
 for label,path,key,value in [
  ('paired deadline changed',END,'deadline_elapsed_ms',803413385),
  ('started before owner',START,'started_elapsed_ms',0),
  ('worker not drained',END,'worker_drained',False),
  ('handoff falsely observed',END,'runtime_handoff_observed',True),
  ('failure changed to success',TERM,'goal_verified',True),
  ('owner changed',START,'owner_sha256','0'*64)]:
  data=data_at(30000);data['files'][path]['value'][key]=value;rehash(data)
  reject(label,lambda data=data:retired(data,state_at()))
 ordinary=data_at(30000)
 ordinary['files'][START]['value']['schema']='hepta.general-app-permission-start.v1'
 ordinary['files'][END]['value']['schema']='hepta.general-app-permission-terminal.v1'
 for path in (START,END):
  for key in ('controller_runtime_handoff','start_attempt_id','start_attempt_request_sha256','runtime_handoff_observed','root_handoff_is_pending','serialized_evidence_is_authority','runtime_handoff_initial','runtime_handoff_latest'):ordinary['files'][path]['value'].pop(key,None)
 rehash(ordinary);reject('legacy schema never extends for new product',lambda:retired(ordinary,state_at()))
 api=m.controller_handoff_api()
 def handoff(data,state):
  final='files/general-app-v1/'+data['task_id']+'/final-journal.json'
  data['files'][final]=copy.deepcopy(data['files'][JOURNAL])
  state['general_task_id']=data['task_id']
  return api._start(data,state)
 yes(handoff(data_at(21500),state_at(False)) is not None,'current handoff context retains original interval')
 yes(handoff(data_at(30000),state_at()) is not None,'exact future handoff context thirty second interval')
 reject('current handoff does not acquire future interval',lambda:handoff(data_at(30000),state_at(False)))
 reject('future handoff rejects maximum plus one',lambda:handoff(data_at(30001),state_at()))
 for label,mutate in [
  ('missing independent absence',lambda d:d['files'].pop(PROOF)),
  ('recorded display still present',lambda d:d['files'][PROOF]['value']['after']['displays'].__setitem__('recorded_id_absent',False)),
  ('physical identity changed',lambda d:d['files'][PROOF]['value']['after']['physical'].__setitem__('0','0'*64))]:
  data=copy.deepcopy(BASE);mutate(data)
  if PROOF in data['files']:rehash(data)
  try:control=m.general_reconcile({'general':data},copy.deepcopy(STATE))
  except (RuntimeError,ValueError,KeyError,TypeError,AttributeError) as e:yes(True,label+' refuses: '+str(e))
  else:yes(control.get('cleanup_known') is not True and control.get('goal_verified') is not True,label+' never proves cleanup')
 # New NPU wording is accepted only as genuinely visible exact product/profile/target evidence.
 npu_dir=ROOT/'controller568766022-r1/controller/source/sessions/notes022-npu-a1/entry-1798712994681900194-create'
 npu_state=json.loads((npu_dir/'STATE-AFTER.json').read_text())
 npu_obs=json.loads((npu_dir/'review/observation.json').read_text())
 exact_text='内置 HCSN 权重已核验 · 备忘录任务启动时核验 NPU · 无障碍已启用'
 matches=[x for x in m.focused(npu_obs,npu_state) if x.get('text')==exact_text]
 yes(len(matches)==1 and matches[0]['visible'] is False,'actual022 NPU status was hidden and retained as hidden')
 old_npu_state=copy.deepcopy(npu_state);npu_state.update(product)
 yes(m.start_readiness_visible(matches[0],npu_state) is False,'hidden actual NPU status never becomes ready')
 reject('actual022 whole hidden readiness still refuses',lambda:m.require_start_ui(npu_obs,npu_state))
 npu_node=copy.deepcopy(matches[0]);npu_node.update(visible=True,bounds='24 334 696 402')
 yes(m.start_readiness_visible(npu_node,npu_state) is True,'HOST future layout fixture accepts exact visible NPU status')
 yes(m.start_readiness_visible(npu_node,old_npu_state) is False,'old022 does not gain new readiness semantics')
 for key,value in [('expected_compute','gpu'),('expected_profile','hepta-hcsn-razr-edit1-gles'),('target_package','com.jingdong.app.mall'),('target_user',0),('target_user',True),('selection_mode','automatic'),('version_code',568766022),('apk_sha256','a'*64),('version_name','wrong')]:
  state=copy.deepcopy(npu_state);state[key]=value
  yes(m.start_readiness_visible(npu_node,state) is False,'NPU exact context rejects '+key+' '+repr(value))
 for key,value in [('text',exact_text+' '),('text',exact_text.replace('无障碍已启用','无障碍未启用')),('visible',False),('visible',1),('class','android.widget.Button'),('package','org.foreign'),('bounds','24 2068 696 1143'),('bounds','-1 0 720 200'),('bounds','0 0 721 100'),('bounds','0 0 100 1281'),('bounds','0 0 100 0'),('bounds',None)]:
  node=copy.deepcopy(npu_node);node[key]=value
  yes(m.start_readiness_visible(node,npu_state) is False,'NPU exact visible node rejects '+key+' '+repr(value))
 result={'schema':'hepta.new-preparation-envelope.consumer-qualification.v1','pass':True,'checks':len(checks),'results':checks,'phone_operations':0,'original_phone_records_modified':False,'synthetic_timing_and_future_layout_fields_only':True,'source_bound_to_actual_signed_installed_product':True,'installation_performed_by_test':False,'business_success':False,'source':[ref(out/x) for x in ('ordinary_task_driver.py','ordinary_controller_handoff.py')],'exact_original_failure_preserved':True,'qualification_script':ref(Path(__file__))}
 p=out/'QUALIFICATION.json'
 with p.open('x',encoding='utf-8') as f:json.dump(result,f,ensure_ascii=False,indent=2);f.write('\n')
 print(json.dumps({'pass':True,'checks':len(checks),'result':ref(p)}))
if __name__=='__main__':main()
