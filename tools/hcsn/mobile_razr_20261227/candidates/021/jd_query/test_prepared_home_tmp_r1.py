#!/usr/bin/env python3
"""Recorded020 failure controls + explicitly synthetic021 protocol tests.
No numeric model, new phone task, live authorization or business success."""
from pathlib import Path
import argparse,ast,copy,hashlib,importlib.util,json,sys,traceback
R=Path('/home/qq/hepta-razr-final-e20-20261229');D=R/'jd021-dynamic-home-candidate-r1';O=Path(__file__).resolve().parent
C=R/'controller568766020-r1/controller/source'
E=C/'sessions/jd020-a2/entry-1798691740170454932-capture'
CHECKS=[];REJECTIONS=[]
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def pin(p):p=Path(p);return dict(path=str(p),bytes=p.stat().st_size,sha256=sha(p))
def ok(name,value):
 assert value,name;CHECKS.append(name)
def deny(name,fn,code=None):
 try:fn()
 except (ValueError,AssertionError,KeyError,TypeError,IndexError) as error:
  if code is not None:assert code in str(error),(name,type(error).__name__,str(error))
  REJECTIONS.append({'name':name,'error':str(error)[:180]});return
 raise AssertionError('accepted '+name)
def load(name,path):
 spec=importlib.util.spec_from_file_location(name,path);m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m);return m
def write(p,v):
 with Path(p).open('x',encoding='utf-8') as f:json.dump(v,f,ensure_ascii=False,indent=2);f.write('\n')
def main():
 ap=argparse.ArgumentParser();ap.add_argument('--out',required=True);a=ap.parse_args()
 out=Path(a.out).resolve();assert O==Path('/tmp/hepta-jd021-final-e20-20261231') and out.parent==O;out.mkdir()
 result={'schema':'hepta.jd021.prepared-home.consumer-qualification.v1','pass':False,
  'phone_calls':0,'model_calls':0,'synthetic_protocol_is_phone_evidence':False,'new_device_success':False}
 try:
  parent=C/'ordinary_hcsn_jd_workflow.py';candidate=D/'source/ordinary_hcsn_jd_workflow.py'
  assert sha(parent)=='79e344d067648437234b3d00613ba513e468eec1aa73193e62af1f966a73a327'
  assert sha(candidate)=='ab86f0283a1094951ca501a253d38d1b55fccb4c100c0a8561628dbbd0917fca'
  assert sha(E/'RESULT.json')=='6bda9a635155673b4fbfd94e336a8a12a5e90225dc2905bf906aa98b9f3e0ca8'
  sys.path.insert(0,str(C));import ordinary_flight_calendar as original
  old=load('jd021_parent_control',parent);m=load('jd021_candidate_control',candidate)
  old.configure(original);m.configure(original)
  def funcs(path):return {n.name:ast.dump(n,include_attributes=False) for n in ast.parse(path.read_text()).body if isinstance(n,(ast.FunctionDef,ast.AsyncFunctionDef))}
  before,after=funcs(parent),funcs(candidate)
  permitted={'_binding','paths_for','_policy'}
  for name,value in before.items():
   if name not in permitted:ok('old consumer function unchanged '+name,value==after[name])
  wrapper=json.loads((E/'RESULT.json').read_text());data=wrapper['app_observation']['general']
  base='files/general-app-v1/771614dbd4c046548113d0fe9acc92b3/'
  terminal=data['files'][base+'RESULT.json']['value']
  workflow=data['files'][base+'hcsn-jd-query.json']['value']
  full=copy.deepcopy(data)
  w=workflow
  work=next(e['original_work_deadline_elapsed_ms'] for e in w['events'] if e['kind']=='unclaimed_home_proposal_retired_for_new_round')
  def real(name,digest):
   p=E/name;assert sha(p)==digest;return json.loads(p.read_text())
  anchor=real('after-capture-general-16.json','24999406d5d57abf12527aef68220dbf2016be8e785ae7efcf46cae14105b358')
  prepared=real('after-capture-general-15.json','980a0e3e9e700f6fa957ac797b7edd36ccad2afad47cd880c5340a8d36e11277')
  b={k:anchor[k] for k in ('task_id','owner_sha256','generation','authorization_sha256','target_sha256','display_id')}
  b.update(runtime_generation=w['runtime_generation'],runtime_config_sha256=w['runtime_config_sha256'],package=m.PACKAGE,owner_uid=10481,original_work_deadline_elapsed_ms=work,
    original_lease_deadline_elapsed_ms=work+30000,target_uid=anchor['window_after']['full_uid'])
  authids=m._dismiss_observation_ids(w)
  def actual_observe(oid):return m._observe(data,base,oid,b,oid in authids)
  query=m._owner(w['owner_request']['owner'],w['owner_request'])
  baseline=old._policy(data,base,b,terminal,w,query,actual_observe)
  actual=m._policy(data,base,b,terminal,w,query,actual_observe)
  filtered={k:v for k,v in actual[0].items() if not k.startswith('prepared_home_')}
  ok('actual020 original failing workflow preserved',filtered==baseline[0] and actual[1]==baseline[1])
  ok('actual020 still no query submission',actual[0]['query_submission_and_fresh_read_verified'] is False)
  ok('actual020 original one dismissal and one retirement',actual[0]['accepted_inputs']==1 and actual[0]['unclaimed_home_retirement_count']==1)
  stop=next(i for i,e in enumerate(w['events']) if e['kind']=='verified_effect_numeric_commit' and e['role']=='DISMISS_AUTHENTICATION')
  committed=w['events'][stop]
  original_winner=next(e for e in w['events'][:stop] if e['kind']=='actual_hcsn_numeric_candidate' and e.get('selected'))
  state=original_winner['next_state']
  last=dict(role='DISMISS_AUTHENTICATION',observation_id=anchor['observation_id'],
    attempt_id=committed['verified_effect_attempt_id'],state_sha256=m.float_hash(state),annotated=True)
  start=786608770;deadline=min(work,start+16000,anchor['started_elapsed_ms']+90000,b['original_lease_deadline_elapsed_ms'])
  before_proof=prepared['window_before'];after_proof=prepared['window_after']
  effective=min(deadline,before_proof['expires_elapsed_ms'],after_proof['expires_elapsed_ms'])
  event={'kind':'home_prepared_before_model','preparation_id':'11111111-2222-4333-8444-555555555555',
   'source_observation_id':anchor['observation_id'],'source_graph_sha256':anchor['graph_sha256'],
   'observation_id':prepared['observation_id'],'graph_sha256':prepared['graph_sha256'],
   'preparation_started_elapsed_ms':start,'preparation_deadline_elapsed_ms':deadline,
   'input_deadline_elapsed_ms':effective,'original_work_deadline_elapsed_ms':work,
   'original_lease_deadline_elapsed_ms':b['original_lease_deadline_elapsed_ms'],
   'before_proof_sha256':before_proof['proof_sha256'],'after_proof_sha256':after_proof['proof_sha256'],
   'proof_observed_elapsed_ms':after_proof['observed_elapsed_ms'],'proof_expires_elapsed_ms':after_proof['expires_elapsed_ms'],
   'before_proof_expires_elapsed_ms':before_proof['expires_elapsed_ms'],
   'window_id':prepared['window_id'],'task_id_android':prepared['task_id_android'],
   'display_id':prepared['display_id'],'window_set_sha256':prepared['window_set_sha256'],
   'numeric_state_sha256':m.float_hash(state),'action_attempts':1,'consumed_attempts':1,
   'typed_numeric_decisions_before':1,'actual_gpu_forward_calls_before':2,'verified_effects_before':1,
   'complete_preparation_before_model':True,'new_proposal_only':True,'same_live_proof_objects':True,
   'serialized_evidence_grants_authority':False,'numeric_state_committed':False,'input_replayed':False,
   'proof_deadline_extended':False,'preparation_deadline_extended':False,
   'prior_verified_effect_role':'DISMISS_AUTHENTICATION','prior_verified_effect_attempt_id':last['attempt_id'],
   'prior_verified_effect_observation_id':anchor['observation_id'],'prior_verified_effect_state_sha256':last['state_sha256'],
   'home_ready':True}
  def prepare(e=None,obs=actual_observe):
   return m._prepared_home_start(copy.deepcopy(event if e is None else e),b,obs,w['owner_request'],state,1,1,1,last)
  p=prepare();ok('synthetic prepared protocol uses actual current home semantics',p['ready'] and p['deadline']==effective)
  ok('new preparation cannot extend either original proof',p['deadline']<=before_proof['expires_elapsed_ms'] and p['deadline']<=after_proof['expires_elapsed_ms'])
  for key,value in [
   ('preparation_deadline_elapsed_ms',deadline+1),('input_deadline_elapsed_ms',effective+1),
   ('original_work_deadline_elapsed_ms',work+1),('original_lease_deadline_elapsed_ms',work+30001),
   ('source_graph_sha256','0'*64),('graph_sha256','0'*64),('before_proof_sha256','0'*64),
   ('after_proof_sha256','0'*64),('proof_expires_elapsed_ms',after_proof['expires_elapsed_ms']+1),
   ('before_proof_expires_elapsed_ms',before_proof['expires_elapsed_ms']+1),
   ('display_id',0),('window_id',3773),('task_id_android',3860),
   ('numeric_state_sha256','0'*64),('action_attempts',0),('consumed_attempts',0),
   ('typed_numeric_decisions_before',0),('actual_gpu_forward_calls_before',0),
   ('verified_effects_before',0),('complete_preparation_before_model',False),
   ('new_proposal_only',False),('same_live_proof_objects',False),
   ('serialized_evidence_grants_authority',True),('numeric_state_committed',True),
   ('input_replayed',True),('proof_deadline_extended',True),('preparation_deadline_extended',True),
   ('prior_verified_effect_role','OPEN_SEARCH'),('prior_verified_effect_attempt_id','22222222-2222-4222-8222-222222222222'),
   ('prior_verified_effect_observation_id',prepared['observation_id']),('home_ready',False)]:
   altered=copy.deepcopy(event);altered[key]=value;deny('preparation field '+key,lambda e=altered:prepare(e))
  for value in (None,dict(last,role='TYPE_QUERY'),dict(last,annotated=False),dict(last,state_sha256='0'*64)):
   deny('verified prefix '+str(value is None),lambda v=value:m._prepared_home_start(event,b,actual_observe,w['owner_request'],state,1,1,1,v))
  for name,key,value in [('wrong UID','full_uid',1010488),('wrong serial','user_serial',11),('foreign token','task_token_id','22222222-2222-4222-8222-222222222222')]:
   bad=copy.deepcopy(prepared);bad['window_after'][key]=value
   def observed(oid,bad=bad):return bad if oid==prepared['observation_id'] else actual_observe(oid)
   deny(name,lambda observed=observed:prepare(obs=observed))
  # Explicit synthetic round. Copied numeric arrays test only the protocol;
  # they are not a new GPU receipt, training label, or device business result.
  oldmid=next(e['model_run_id'] for e in w['events'] if e['kind']=='actual_hcsn_numeric_candidate' and e['role']=='OPEN_SEARCH')
  block=copy.deepcopy([e for e in w['events'] if e['kind']=='actual_hcsn_numeric_candidate' and e['model_run_id']==oldmid])
  mid='11111111222233334444555555555555';selection=min(prepared['finished_elapsed_ms']+1500,work,effective)
  for e in block:
   e.update(model_run_id=mid,observation_id=prepared['observation_id'],graph_sha256=prepared['graph_sha256'],
     original_deadline_elapsed_ms=selection)
  winner=next(e for e in block if e.get('selected'))
  m._prepared_home_numeric(p,block,prepared,b)
  packet=copy.deepcopy(data['files'][base+'hcsn-jd-proposal-'+oldmid+'.json']['value'])
  packet.update(model_run_id=mid,observation_id=prepared['observation_id'],graph_sha256=prepared['graph_sha256'],
    numeric_candidates=block,selected_numeric_candidate=winner)
  packet['typed_proposal']['observation_id']=prepared['observation_id']
  wire=json.dumps(packet,ensure_ascii=False,separators=(',',':'));packetsha=hashlib.sha256(wire.encode()).hexdigest()
  pending=(winner,packet,packetsha)
  selected=dict(p['common'],kind='prepared_home_proposal_selected',model_run_id=mid,
    numeric_proposal_sha256=packetsha,model_rounds=2,selection_deadline_elapsed_ms=selection)
  m._prepared_home_selected(p,selected,pending,b,state,2,1,1)
  admitted=dict(p['common'],kind='prepared_home_dispatch_admitted',model_run_id=mid,
    numeric_proposal_sha256=packetsha,selection_deadline_elapsed_ms=selection,
    dispatch_started_elapsed_ms=prepared['finished_elapsed_ms']+100,dispatch_deadline_elapsed_ms=effective)
  m._prepared_home_admitted(p,admitted,pending)
  ok('complete read/selection/admission retains original deadline',p['stage']=='admitted' and p['deadline']==effective)
  def selected_state():
   x=prepare();m._prepared_home_selected(x,selected,pending,b,state,2,1,1);return x
  for key,value in [('dispatch_deadline_elapsed_ms',effective+1),('dispatch_started_elapsed_ms',selection),
      ('model_run_id','2'*32),('numeric_proposal_sha256','0'*64),('selection_deadline_elapsed_ms',selection+1)]:
   e=copy.deepcopy(admitted);e[key]=value
   deny('admission field '+key,lambda e=e:m._prepared_home_admitted(selected_state(),e,pending))
  deny('repeated admission',lambda:m._prepared_home_admitted(p,admitted,pending))
  deny('unselected admission',lambda:m._prepared_home_admitted(prepare(),admitted,pending))
  for key,value in [('observation_id',anchor['observation_id']),('graph_sha256','0'*64),
      ('selection_deadline_elapsed_ms',selection+1),('model_rounds',1),('numeric_proposal_sha256','0'*64)]:
   e=copy.deepcopy(selected);e[key]=value
   deny('selected field '+key,lambda e=e:m._prepared_home_selected(prepare(),e,pending,b,state,2,1,1))
  late=copy.deepcopy(block);late[0]['original_deadline_elapsed_ms']+=1
  deny('new model cannot reset deadline',lambda:m._prepared_home_numeric(prepare(),late,prepared,b))
  deny('old graph cannot replace prepared model source',lambda:m._prepared_home_numeric(prepare(),block,anchor,b))
  full['files'][base+'hcsn-jd-proposal-'+mid+'.json']={
   'value':packet,'sha256':packetsha,'bytes':len(wire.encode()),'original_utf8':wire,
   'fixture_kind':'synthetic021; no original numeric-run claim'}
  synthetic=copy.deepcopy(w);synthetic.update(events=copy.deepcopy(w['events'][:stop+1])+[event]+block+[selected,admitted],
   typed_numeric_decisions=2,actual_gpu_forward_calls=4,verified_input_effects=1,
   numeric_branch_pending=True,state_sha256=m.float_hash(state),result_candidate=None,error='HOST_FIXTURE_STOP_BEFORE_INPUT')
  synthetic_terminal=copy.deepcopy(terminal);synthetic_terminal.update(model_rounds=2,action_attempts=1)
  def synthetic_observe(oid):return m._observe(full,base,oid,b,oid in authids)
  def policy(value):return m._policy(full,base,b,synthetic_terminal,value,query,synthetic_observe)
  accepted=policy(synthetic)
  ok('full policy loop accepts synthetic prepared protocol without new input',
    accepted[0]['prepared_home_before_model_count']==1 and accepted[0]['accepted_inputs']==1
    and accepted[0]['typed_decisions']==2 and accepted[0]['pending_branch_preserved'] is True and accepted[1] is None)
  for drop in ('home_prepared_before_model','prepared_home_proposal_selected'):
   altered=copy.deepcopy(synthetic);altered['events']=[e for e in altered['events'] if e['kind']!=drop]
   deny('full loop missing '+drop,lambda w=altered:policy(w))
  duplicate=copy.deepcopy(synthetic);duplicate['events'].append(copy.deepcopy(admitted))
  deny('full loop repeated preparation consumption',lambda:policy(duplicate))
  mixed=copy.deepcopy(synthetic);mixed['events'].append(next(copy.deepcopy(e) for e in w['events'] if e['kind']=='unclaimed_home_proposal_retired_for_new_round'))
  deny('full loop cannot splice legacy retirement onto prepared proposal',lambda:policy(mixed))
  fast=copy.deepcopy(prepared);fastid='22222222333344445555666666666666'
  fast.update(observation_id=fastid,started_elapsed_ms=prepared['finished_elapsed_ms']+200,
    finished_elapsed_ms=prepared['finished_elapsed_ms']+300,
    hcsn_jd_prepared_home=dict(p['common'],phase='new_complete_ax_under_original_live_preparation'))
  receipt={'fresh_observation_id':fastid,'finished_elapsed_ms':prepared['finished_elapsed_ms']+400,
    'final_input_read':{'original_preparation_deadline_elapsed_ms':effective,'proof_renewed':False,
      'started_elapsed_ms':prepared['finished_elapsed_ms']+310,'finished_elapsed_ms':prepared['finished_elapsed_ms']+330}}
  def admitted_state():
   x=selected_state();m._prepared_home_admitted(x,admitted,pending);return x
  def check_return(fastview=fast,returned=receipt,scope=None):
   x=admitted_state() if scope is None else scope
   def obs(oid):return fastview if oid==fastid else actual_observe(oid)
   m._prepared_home_returned(x,pending,(prepared,returned,'0'*64),obs);return x
  ended=check_return()
  ok('new receipt extension independently joins retained proofs and unchanged deadline',ended['stage']=='returned')
  deny('duplicate returned input',lambda:check_return(scope=ended))
  deny('return without admission',lambda:check_return(scope=selected_state()))
  for key,value in [('finished_elapsed_ms',effective),('fresh_observation_id',prepared['observation_id'])]:
   r=copy.deepcopy(receipt);r[key]=value;deny('return field '+key,lambda r=r:check_return(returned=r))
  for key,value in [('original_preparation_deadline_elapsed_ms',effective+1),('proof_renewed',True),
      ('started_elapsed_ms',fast['finished_elapsed_ms']-1),('finished_elapsed_ms',effective)]:
   r=copy.deepcopy(receipt);r['final_input_read'][key]=value
   deny('final input field '+key,lambda r=r:check_return(returned=r))
  for side in ('window_before','window_after'):
   f=copy.deepcopy(fast);f[side]['expires_elapsed_ms']+=1
   deny('replacement '+side,lambda f=f:check_return(fastview=f))
  for key,value in [('display_id',0),('window_id',3773),('task_id_android',3860),('window_set_sha256','0'*64)]:
   f=copy.deepcopy(fast);f[key]=value;deny('fast frame '+key,lambda f=f:check_return(fastview=f))
  for key,value in [('preparation_id','22222222-2222-4222-8222-222222222222'),('input_deadline_elapsed_ms',effective+1),
      ('serialized_evidence_grants_authority',True),('same_live_proof_objects',False)]:
   f=copy.deepcopy(fast);f['hcsn_jd_prepared_home'][key]=value
   deny('fast capability '+key,lambda f=f:check_return(fastview=f))
  moved=copy.deepcopy(fast)
  node=next(n for n in moved['nodes'] if n['id']=='n63');node['bounds'][2]+=1
  deny('original consumer still rejects target change after preparation',
    lambda:m._home_target_continuity(prepared,moved,'n63','n63'))
  # Preserve original artifacts and report the synthetic subset explicitly.
  ok('original020 capture remains exact',sha(E/'RESULT.json')=='6bda9a635155673b4fbfd94e336a8a12a5e90225dc2905bf906aa98b9f3e0ca8')
  result.update({'pass':True,'checks':CHECKS,'rejections':REJECTIONS,'check_count':len(CHECKS),
   'rejection_count':len(REJECTIONS),'actual_original_policy_control':actual[0],
   'synthetic_prepared_partial_protocol':accepted[0],
   'original_evidence':[pin(E/'RESULT.json'),pin(E/'after-capture-general-15.json'),pin(E/'after-capture-general-16.json')],
   'parent_consumer':pin(parent),'candidate_consumer':pin(candidate),'runner':pin(__file__),
   'original_full_prepared_input_validator_unchanged':True,'new_protocol_requires_actual_app_and_phone':True,
   'synthetic_limits':'HOST protocol only; copied arrays are not new GPU evidence; no input/effect is fabricated as a phone success'})
 except BaseException as e:result.update(error=repr(e),traceback=traceback.format_exc(),checks=CHECKS,rejections=REJECTIONS)
 write(out/'RESULT.json',result)
 print(json.dumps({'pass':result['pass'],'result':pin(out/'RESULT.json'),'check_count':len(CHECKS),'rejection_count':len(REJECTIONS),'error':result.get('error')}),flush=True)
 return 0 if result['pass'] else 1
if __name__=='__main__':raise SystemExit(main())
