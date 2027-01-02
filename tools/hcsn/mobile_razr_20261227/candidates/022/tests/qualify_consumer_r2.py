#!/usr/bin/env python3
"""HOST-only consumer qualification. All prepared-route events are synthetic.
Original021 failed observations supply immutable geometry and clock evidence.
No new phone task, model step, accepted input or flight result is claimed."""
from pathlib import Path
import argparse,ast,copy,hashlib,importlib.util,json,sys,traceback
R=Path('/home/qq/hepta-razr-final-e20-20261229')
D=Path(__file__).resolve().parent
DEPS=Path('/tmp/hepta-root021-final-e20-20261231/controller568766021-r2/controller/source')
sys.path.insert(0,str(DEPS))
import ordinary_flight_calendar as original_api
ap=argparse.ArgumentParser();ap.add_argument('--source',type=Path,required=True);ap.add_argument('--out',type=Path,required=True);a=ap.parse_args()
assert not a.out.exists() and a.out.parent==D;a.out.mkdir()
specmod=importlib.util.spec_from_file_location('ctrip022_consumer',a.source)
F=importlib.util.module_from_spec(specmod);specmod.loader.exec_module(F);F.configure(original_api)
P=DEPS/'ordinary_hcsn_flight_workflow.py'
raw=R/'ctrip021-live-route-audit-r1/originals'
pins={'019.json':'bf0e50e02ea0537947e55bd50fec5f899c674b74ad3f7a6392780c10a74d6826',
      '020.json':'a85b816594860fc843d69b25f9a345b7ebb654e33d70bb5cf1b3c20fbbdd7e18',
      '016.json':'ca5dd20a9f6c52d65118c933710bfe32a376747067c0232cd5c9e040c9cbab65',
      '018.json':'d665c78187f2859e01eb61d1c22f16f207163f8d26b7e7a69a6a34ede316f142',
      '021.json':'f6a8c1b1c13b3f03690bdb21de12549239dd6210bb67d4006000986cdd411ea8',
      '003.json':'93a7d5594bc1458a6050522514dbc78f1d3e4f683982f005865733bb5a3346e5'}
original={}
for name,h in pins.items():
 b=(raw/name).read_bytes();assert hashlib.sha256(b).hexdigest()==h;original[name]=json.loads(b)
anchor=original['020.json'];source=original['019.json'];route=original['016.json'];macro=original['018.json']
base='files/general-app-v1/'+source['task_id']+'/'
binding={k:source[k] for k in ('task_id','generation','owner_sha256','authorization_sha256','target_sha256','display_id','package')}
binding.update(target_uid=source['window_after']['full_uid'],original_work_deadline_elapsed_ms=798114990,
               runtime_generation='9cfe1b0064144daeb33a5505f47ed062')
owner_spec=copy.deepcopy(source['flight_result']['request'])
def entry(value):
 wire=json.dumps(value,ensure_ascii=False,separators=(',',':'),allow_nan=False)
 return {'original_utf8':wire,'bytes':len(wire.encode()),'sha256':F.sha(wire),'value':copy.deepcopy(value)}
def plan(ax):
 return {'role':'PRE_FORM','phase':'flight_home','field':'','literal':'','node_id':'n19','node_label':'机票查询入口',
 'source_observation_id':ax['observation_id'],'source_graph_sha256':ax['graph_sha256'],'data_only':True,'grants_action_authority':False}
def bundle():
 before,after=source['window_before'],source['window_after'];start=797578644
 deadline=min(start+16000,anchor['started_elapsed_ms']+90000,798114990,798144990,route['routing_deadline_elapsed_ms'])
 inp=min(deadline,before['expires_elapsed_ms'],after['expires_elapsed_ms'])
 event={'kind':'routing_prepared_before_model','preparation_id':'11111111-2222-4333-8444-555555555555',
  'source_observation_id':anchor['observation_id'],'source_graph_sha256':anchor['graph_sha256'],
  'observation_id':source['observation_id'],'graph_sha256':source['graph_sha256'],
  'preparation_started_elapsed_ms':start,'preparation_deadline_elapsed_ms':deadline,'input_deadline_elapsed_ms':inp,
  'original_work_deadline_elapsed_ms':798114990,'original_lease_deadline_elapsed_ms':798144990,
  'before_proof_sha256':before['proof_sha256'],'after_proof_sha256':after['proof_sha256'],
  'proof_observed_elapsed_ms':after['observed_elapsed_ms'],'proof_expires_elapsed_ms':after['expires_elapsed_ms'],
  'before_proof_expires_elapsed_ms':before['expires_elapsed_ms'],
  **{k:source[k] for k in ('window_id','task_id_android','display_id','window_set_sha256')},
  'numeric_state_sha256':F.float_hash([.5]*64),'action_attempts':0,'consumed_attempts':0,
  'typed_numeric_decisions_before':1,'actual_gpu_forward_calls_before':2,'verified_effects_before':0,
  'model_rounds_before':1,'routed_inputs_before':0,'complete_preparation_before_model':True,'new_proposal_only':True,
  'same_live_proof_objects':True,'serialized_evidence_grants_authority':False,'numeric_state_committed':False,
  'input_replayed':False,'proof_deadline_extended':False,'preparation_deadline_extended':False,
  'prior_role':plan(anchor),'prepared_role':plan(source)}
 data={'files':{base+'observation-'+v['observation_id']+'.json':entry(v) for v in (anchor,source)}}
 return {'event':event,'data':data,'binding':copy.deepcopy(binding),'route':copy.deepcopy(route),'spec':copy.deepcopy(owner_spec)}
def observe(b,oid):return F.observation(b['data'],base,oid,b['binding'],original_api)
def begin(b,recovery=None):return F._prepared_route_begin(b['event'],b['binding'],b['route'],[.5]*64,0,1,2,0,0,[],[],recovery,b['spec'],lambda oid:observe(b,oid))
cases=[]
def check(name,fn,want=True,code=None):
 try:out=fn();accepted=True;error=None
 except Exception as e:out=None;accepted=False;error=type(e).__name__+': '+str(e)
 good=accepted==want and (code is None or error is not None and code in error)
 cases.append({'case':name,'accepted':accepted,'expected_accept':want,'pass':good,'error':error})
 return out
def mutate(name,edit,code=None):
 b=bundle();edit(b);check(name,lambda:begin(b),False,code)
def changed_observation(b,oid,edit):
 p=base+'observation-'+oid+'.json';v=copy.deepcopy(b['data']['files'][p]['value']);edit(v);b['data']['files'][p]=entry(v)
def selected_bundle(b=None):
 b=bundle() if b is None else b;prepared=begin(b)
 block=copy.deepcopy(route['hcsn_policy']['events'][2:4])
 sd=min(source['finished_elapsed_ms']+1500,b['binding']['original_work_deadline_elapsed_ms'],
        b['route']['routing_deadline_elapsed_ms'],b['event']['input_deadline_elapsed_ms'])
 for e in block:e.update(observation_id=source['observation_id'],graph_sha256=source['graph_sha256'],original_deadline_elapsed_ms=sd)
 mid='22222222333344445555666666666666';macro_sha=hashlib.sha256((raw/'018.json').read_bytes()).hexdigest()
 packet={'schema':'hepta.hcsn-flight-routing-proposal.v1','model_run_id':mid,
  'parent_model_run_id':route['parent_model_run_id'],'parent_model_receipt_sha256':macro_sha,
  'checkpoint_sha256':F.CHECKPOINT,'edit_epoch':1,**{k:binding[k] for k in ('task_id','generation','owner_sha256','target_sha256','display_id','runtime_generation')},
  'observation_id':source['observation_id'],'graph_sha256':source['graph_sha256'],
  'language_model_generated_text':False,'parameters_are_original_owner_literals':True,'grants_action_authority':False,
  'external_model_used':False,'old_llm_used':False,'actual_numeric_selection':block[0],'role_contract':plan(source),
  'typed_proposal':{'action':'click','observation_id':source['observation_id'],'package':F.PACKAGE,'node_id':'n19','node_label':'机票查询入口'}}
 path=base+'hcsn-flight-route-proposal-'+mid+'.json';b['data']['files'][path]=entry(packet)
 selected={k:v for k,v in b['event'].items() if k not in ('kind','prior_role','prepared_role')}
 selected.update(kind='prepared_route_proposal_selected',model_run_id=mid,
  numeric_proposal_sha256=b['data']['files'][path]['sha256'],selection_deadline_elapsed_ms=sd)
 return b,prepared,block,packet,selected,macro_sha
def select(z):
 b,p,block,packet,event,msha=z
 return F._prepared_route_selected(event,p,block[0],block,b['data'],base,b['binding'],b['route'],msha)
def dispatch_bundle():
 z=selected_bundle();b,p,block,packet,event,msha=z;select(z)
 fresh=copy.deepcopy(source);fresh['observation_id']='33333333444445555666677777777777'
 fresh['started_elapsed_ms']=source['finished_elapsed_ms']+100;fresh['finished_elapsed_ms']=source['finished_elapsed_ms']+300
 fresh['graph_consistency']='latest_complete_owned_ax_snapshot';fresh['observation_alone_grants_input']=False
 fresh['hcsn_flight_prepared_route']={k:v for k,v in b['event'].items() if k not in ('kind','prior_role','prepared_role')}
 fresh['hcsn_flight_prepared_route']['phase']='new_complete_ax_under_original_live_preparation'
 returned={'dispatch_attempted':True,'accepted':True,'final_input_read':{
 'original_preparation_deadline_elapsed_ms':b['event']['input_deadline_elapsed_ms'],
 'read_deadline_elapsed_ms':b['event']['input_deadline_elapsed_ms'],
 'finished_elapsed_ms':source['finished_elapsed_ms']+500}}
 return b,p,packet,fresh,returned
def dispatch(z,unclaimed=False):
 b,p,packet,fresh,r=z
 return F._prepared_route_dispatch(p,packet,source,fresh,{},r,b['binding'],unclaimed)
try:
 check('original021 failure remains explicit',lambda: F.need(route['error']=='HCSN_SEARCH_LIVE_PRIVATE_ROUTING_ORIGIN_REQUIRED'
       and source['finished_elapsed_ms']-route['hcsn_policy']['events'][2]['original_deadline_elapsed_ms']==4644,'ORIGINAL_COUNTEREXAMPLE'))
 check('synthetic preparation on exact original complete frames',lambda:begin(bundle()))
 for key,value in [('serialized_evidence_grants_authority',True),('numeric_state_committed',True),('input_replayed',True),
   ('proof_deadline_extended',True),('preparation_deadline_extended',True),('same_live_proof_objects',False),
   ('new_proposal_only',False),('complete_preparation_before_model',False),('action_attempts',1),
   ('consumed_attempts',1),('typed_numeric_decisions_before',2),('actual_gpu_forward_calls_before',3),
   ('verified_effects_before',1),('model_rounds_before',2),('routed_inputs_before',1),('numeric_state_sha256','0'*64),
   ('source_graph_sha256','0'*64),('graph_sha256','0'*64),('display_id',0),('window_id',0),
   ('task_id_android',0),('window_set_sha256','0'*64),('before_proof_sha256','0'*64),('after_proof_sha256','0'*64),
   ('original_work_deadline_elapsed_ms',798114991),('original_lease_deadline_elapsed_ms',798144991),
   ('preparation_deadline_elapsed_ms',797594645),('preparation_started_elapsed_ms',797578643)]:
  mutate('reject preparation '+key,lambda b,k=key,v=value:b['event'].__setitem__(k,v))
 mutate('reject extending input proof',lambda b:b['event'].__setitem__('input_deadline_elapsed_ms',b['event']['input_deadline_elapsed_ms']+1))
 mutate('reject duplicate old observation as prepared',lambda b:b['event'].__setitem__('observation_id',anchor['observation_id']))
 mutate('reject missing original anchor',lambda b:b['data']['files'].pop(base+'observation-'+anchor['observation_id']+'.json'))
 mutate('reject raw byte corruption',lambda b:b['data']['files'][base+'observation-'+source['observation_id']+'.json'].__setitem__('original_utf8','{}'))
 for key,value in [('full_uid',10481),('user_id',0),('user_serial',11),('task_token_id','44444444-5555-4666-8777-888888888888'),('parent_task_id',0)]:
  mutate('reject after proof '+key,lambda b,k=key,v=value:changed_observation(b,source['observation_id'],lambda o:o['window_after'].__setitem__(k,v)))
 for key,value in [('phase','login_detour'),('node_label','登录'),('field','to'),('literal','其他'),('node_id','n18')]:
  mutate('reject current finite role '+key,lambda b,k=key,v=value:b['event']['prepared_role'].__setitem__(k,v))
 check('new selection uses original capsule and exact 1500ms',lambda:select(selected_bundle()))
 for key,value in [('model_run_id','0'*32),('numeric_proposal_sha256','0'*64),('selection_deadline_elapsed_ms',797586028),
                   ('observation_id',anchor['observation_id']),('numeric_state_committed',True),('input_replayed',True)]:
  z=selected_bundle();z[4][key]=value;check('reject selected '+key,lambda z=z:select(z),False)
 z=selected_bundle();z[2][0]['original_deadline_elapsed_ms']+=1
 check('reject changed numeric deadline despite unchanged packet hash',lambda:select(z),False)
 z=selected_bundle();select(z);check('reject selected capsule reuse',lambda:select(z),False)
 z=selected_bundle();z[1]['source']=copy.deepcopy(anchor);check('reject old source selection',lambda:select(z),False)
 check('synthetic input audit retains both original proof objects bytes',lambda:dispatch(dispatch_bundle()))
 for key,value in [('preparation_deadline_elapsed_ms',797594645),('before_proof_sha256','0'*64),('phase','renewed'),('numeric_state_committed',True)]:
  z=dispatch_bundle();z[3]['hcsn_flight_prepared_route'][key]=value;check('reject dispatch capsule '+key,lambda z=z:dispatch(z),False)
 for key,value in [('expires_elapsed_ms',798000000),('proof_sha256','0'*64),('task_token_id','44444444-5555-4666-8777-888888888888')]:
  z=dispatch_bundle();z[3]['window_before'][key]=value;check('reject borrowed proof '+key,lambda z=z:dispatch(z),False)
 z=dispatch_bundle();z[4]['final_input_read']['finished_elapsed_ms']=z[1]['selection']['selection_deadline_elapsed_ms']
 check('reject input at exact expired selection deadline',lambda:dispatch(z),False)
 z=dispatch_bundle();z[4]['final_input_read']['original_preparation_deadline_elapsed_ms']+=1
 check('reject renewed final input deadline',lambda:dispatch(z),False)
 z=dispatch_bundle();z[4]['dispatch_attempted']=False;z[4]['accepted']=None;z[4]['error']='GENERAL_APP_NODE_REFRESH_STALE'
 z[4]['final_input_read']['finished_elapsed_ms']=z[1]['selection']['selection_deadline_elapsed_ms']+1
 check('sealed unclaimed rejection may be later without claiming input',lambda:dispatch(z,True))
 z[4]['accepted']=True;check('unclaimed path cannot hide accepted input',lambda:dispatch(z,True),False)
 z=dispatch_bundle();z=(z[0],None,z[2],z[3],z[4]);check('reused proof cannot omit prepared event',lambda:dispatch(z),False)
 fresh=copy.deepcopy(source);check('unchanged legacy capture without capsule remains legacy',
  lambda:F._prepared_route_dispatch(None,{},source,fresh,{}, {},binding))
 # Full actual policy loop, ending before a proposal: this is explicitly a failed
 # synthetic preparation, not a successful input or a complete flight workflow.
 b=bundle();macro_events=copy.deepcopy(route['hcsn_policy']['events'][:2])
 policy=copy.deepcopy(route['hcsn_policy']);policy.update(events=macro_events+[b['event']],actual_gpu_forward_calls=2,phase_decisions=1,
  independently_verified_inputs=0,state_sha256=F.float_hash([.5]*64),terminal_goal_verified=False)
 rr=copy.deepcopy(route);rr.update(hcsn_policy=policy,routing_dispatch_calls=0,pending_numeric_branch=False)
 terminal={'error':'EXPLICIT_SYNTHETIC_PREPARATION_FAILURE','max_model_rounds':original['003.json']['max_model_rounds'],'goal_verified':False}
 obs={v['observation_id']:v for v in (anchor,source)}
 macro_observation=original['021.json'];obs[macro_observation['observation_id']]=macro_observation
 def policy_call(events=None):
  pp=copy.deepcopy(policy);tt=copy.deepcopy(rr)
  if events is not None:pp['events']=events
  tt['hcsn_policy']=pp
  return F._search_policy(b['data'],base,binding,terminal,tt,pp,macro,hashlib.sha256((raw/'018.json').read_bytes()).hexdigest(),owner_spec,obs.__getitem__)
 def partial():
  v=policy_call();assert v['route_inputs']==0 and v['committed_input_effects']==0 and not v['finished'];return v
 check('actual full policy loop preparation stays zero-input partial',partial)
 check('duplicate prepared event rejected in actual loop',lambda:policy_call(policy['events']+[b['event']]),False)
 bad=copy.deepcopy(b['event']);bad['numeric_state_committed']=True
 check('prepared event cannot commit state in actual loop',lambda:policy_call(macro_events+[bad]),False)

 def closure():
  t=copy.deepcopy(original['003.json']);t['hcsn_flight_preparation']=copy.deepcopy(rr)
  paths=F.paths_for(t,source['task_id'],b['data'])
  assert base+'observation-'+anchor['observation_id']+'.json' in paths
  assert base+'observation-'+source['observation_id']+'.json' in paths
 check('bounded collector closes both original preparation frames',closure)
 z=selected_bundle();bb,p,bl,packet,se,ms=z
 def selected_closure():
  t=copy.deepcopy(original['003.json']);r=copy.deepcopy(rr)
  pol=copy.deepcopy(policy);pol['events']=macro_events+[bb['event']]+bl+[se]
  pol.update(actual_gpu_forward_calls=4,phase_decisions=2)
  r['hcsn_policy']=pol;t['hcsn_flight_preparation']=r
  paths=F.paths_for(t,source['task_id'],bb['data'])
  assert base+'hcsn-flight-route-proposal-'+se['model_run_id']+'.json' in paths
 check('collector includes new proposal even before an accepted return',selected_closure)

 # Execute the actual dispatcher receipt consumer, including original final_input,
 # against authored records. These are not phone receipts or a business success.
 def carrier(whole=False,ad=False):
  z=dispatch_bundle();bb,pp,packet,fresh,ret=z
  src=copy.deepcopy(source);bind=copy.deepcopy(binding);sp=copy.deepcopy(owner_spec);ba=base
  if ad:
   path=R/'controller014-consumer-r1/flight-package-r1/evidence/observation-8f003414aca34eaba1bc692f3e8984bb.json'
   orig=path.read_bytes();assert len(orig)==13203 and hashlib.sha256(orig).hexdigest()=='5865c54dfd0671d9519fac8bbb974b5386391e8e7467cda8b6161b1c753a88bf'
   src=json.loads(orig)
   src['ctrip_ad_dismiss']={'schema':'hepta.general-ctrip-ad-dismiss.v1','role':'dismiss_ad',
     'node_id':'n3','node_path':'0/0/0','resource':F.PACKAGE+':id/sdk_dis_ad_close','derived_label':'关闭广告',
     'source':'exact_pinned_sdk_ad_parent_and_sibling_layout','version_code':1779,
     'apk_set_sha256':hashlib.sha256(b'base\t666ce1e8234682c89247d5109c5cfa36451c6e67238ee38a545c2d84c88360fa\n').hexdigest(),
     **{k:src[k] for k in ('target_sha256','generation','display_id','window_id','task_id_android','graph_sha256')},
     'target_uid':src['window_after']['full_uid'],'complete_graph_equality_required':True,'model_selection_required':True,
     'automatic_dispatch':False,'grants_action_authority':False,'business_success_claimed':False}
   src['click_nodes']=['n3'];src['action_policy']={'n3':'ordinary_local_navigation'}
   bind={k:src[k] for k in ('task_id','generation','owner_sha256','authorization_sha256','target_sha256','display_id','package')}
   bind.update(target_uid=src['window_after']['full_uid'],original_work_deadline_elapsed_ms=src['finished_elapsed_ms']+30000,
               runtime_generation='9cfe1b0064144daeb33a5505f47ed062')
   sp=copy.deepcopy(src['flight_result']['request']);ba='files/general-app-v1/'+src['task_id']+'/'
   action_plan={'role':'PRE_FORM','phase':'dismiss_ad','field':'','literal':'','node_id':'n3','node_label':'关闭广告',
     'source_observation_id':src['observation_id'],'source_graph_sha256':src['graph_sha256'],
     'data_only':True,'grants_action_authority':False}
   first=copy.deepcopy(pp['event']);first.update(observation_id=src['observation_id'],graph_sha256=src['graph_sha256'],
     before_proof_sha256=src['window_before']['proof_sha256'],after_proof_sha256=src['window_after']['proof_sha256'],
     preparation_deadline_elapsed_ms=src['started_elapsed_ms']+16000,
     input_deadline_elapsed_ms=min(src['started_elapsed_ms']+16000,src['window_before']['expires_elapsed_ms'],src['window_after']['expires_elapsed_ms']))
   pp={'event':first,'source':src,'anchor':src,'plan':action_plan,'selection':{'model_run_id':packet['model_run_id'],
       'selection_deadline_elapsed_ms':min(src['finished_elapsed_ms']+1500,first['input_deadline_elapsed_ms'])}}
   selection={'role':'FLIGHT_ROUTE_ENTRY','node_id':'n3'}
   packet.update(**{k:bind[k] for k in ('task_id','generation','owner_sha256','target_sha256','display_id','runtime_generation')},
      observation_id=src['observation_id'],graph_sha256=src['graph_sha256'],role_contract=action_plan,actual_numeric_selection=selection,
      typed_proposal={'action':'click','observation_id':src['observation_id'],'package':F.PACKAGE,'node_id':'n3','node_label':'关闭广告'})
   fresh=copy.deepcopy(src);fresh.update(observation_id='33333333444445555666677777777777',
      started_elapsed_ms=src['finished_elapsed_ms']+1,finished_elapsed_ms=src['finished_elapsed_ms']+2,
      graph_consistency='latest_complete_owned_ax_snapshot',observation_alone_grants_input=False)
   fresh['hcsn_flight_prepared_route']={k:v for k,v in first.items() if k not in ('kind','prior_role','prepared_role')}
   fresh['hcsn_flight_prepared_route']['phase']='new_complete_ax_under_original_live_preparation'
   bb={'data':{'files':{}},'binding':bind}
   whole=True
  selection=packet['actual_numeric_selection'];mid=packet['model_run_id'];node=F._nodes(src)[packet['role_contract']['node_id']]
  aid='12345678-1234-4234-8234-123456789012';mode='unchanged_complete_graph' if whole else 'same_live_ax_identity_and_subtree'
  common={k:bind[k] for k in ('task_id','generation','owner_sha256','authorization_sha256','target_sha256','display_id')}
  common.update(schema='hepta.general-app-action-attempt.v1',attempt_id=aid,model_run_id=mid,action='click',
     observation_id=src['observation_id'],source_graph_sha256=src['graph_sha256'],proposed_node_id=node['id'],
     physical_input=False,requires_human_confirmation=False,actor_kind='hcsn_numeric_typed_proposal',model_issued=True,
     hcsn_flight_routing=True,hcsn_checkpoint_sha256=F.CHECKPOINT,hcsn_edit_epoch=1,typed_literal_parameters=True,
     language_model_generated_text=False,parent_model_run_id=packet['parent_model_run_id'])
  wire=entry(packet);common['model_receipt_sha256']=wire['sha256']
  claim=dict(common,dispatch_attempted=False,accepted=None)
  finish=fresh['finished_elapsed_ms']+3
  ret=dict(common,dispatch_attempted=True,accepted=True,fresh_observation_id=fresh['observation_id'],
     graph_sha256=fresh['graph_sha256'],finished_elapsed_ms=finish,window_ownership=fresh['window_after'],
     node_id=node['id'],node_path=node['path'],target_continuity=mode)
  ret['final_input_read']={'schema':'hepta.general-app-final-input-read.v1','complete':True,
     'original_observation_finished_elapsed_ms':fresh['finished_elapsed_ms'],'freshness_ms':2500,
     'freshness_origin':'actual_final_read_start','expected_graph_sha256':fresh['graph_sha256'],
     'expected_window_set_sha256':fresh['window_set_sha256'],'complete_graph_equality_required':whole,
     'target_continuity':mode,'window_set_sha256':fresh['window_set_sha256'],'display_id':bind['display_id'],
     'window_id':fresh['window_id'],'task_id_android':fresh['task_id_android'],'original_window_ownership':fresh['window_after'],
     'proof_renewed':False,'graph_reads':1,'input_or_model_replayed':False,
     'started_elapsed_ms':fresh['finished_elapsed_ms']+1,'finished_elapsed_ms':fresh['finished_elapsed_ms']+2,
     'read_deadline_elapsed_ms':pp['event']['input_deadline_elapsed_ms'],
     'original_preparation_deadline_elapsed_ms':pp['event']['input_deadline_elapsed_ms'],
     'graph_sha256':fresh['graph_sha256'],'prepared_node_id':None if whole else node['id'],'current_node_path':node['path']}
  q={'data':bb['data'],'base':ba,'binding':bind,'packet':packet,'selection':selection,'returned':ret,
     'claim':claim,'spec':sp,'preparation':pp,'source':src,'fresh':fresh}
  refresh_carrier(q);return q
 def refresh_carrier(q):
  data,ba=q['data'],q['base'];packet=q['packet'];aid=q['returned']['attempt_id']
  for v in (q['source'],q['fresh']):data['files'][ba+'observation-'+v['observation_id']+'.json']=entry(v)
  data['files'][ba+'hcsn-flight-route-proposal-'+packet['model_run_id']+'.json']=entry(packet)
  for kind in ('claim','returned'):
   name='claim' if kind=='claim' else 'result'
   data['files'][ba+'attempt-'+aid+'.'+name+'.json']=entry(q[kind])
 def actual_dispatch(q,module=F,prepared=True):
  observe=lambda oid:F.observation(q['data'],q['base'],oid,q['binding'],original_api)
  args=(q['data'],q['base'],q['binding'],q['packet'],q['selection'],q['returned'],q['spec'],observe)
  return module._route_dispatch(*args,**({'preparation':q['preparation']} if prepared else {}))
 check('actual route consumer synthetic live subtree accepted return',lambda:actual_dispatch(carrier()))
 check('actual route consumer synthetic whole graph accepted return',lambda:actual_dispatch(carrier(True)))
 check('actual prepared ad keeps original proof clocks without inventing recapture',lambda:actual_dispatch(carrier(ad=True)))
 oldspec=importlib.util.spec_from_file_location('original021_flight_consumer',P)
 oldmod=importlib.util.module_from_spec(oldspec);oldspec.loader.exec_module(oldmod);oldmod.configure(original_api)
 check('old consumer rejects borrowed ad proof as newly recaptured',lambda:actual_dispatch(carrier(ad=True),oldmod,False),False)
 for label,edit in [
  ('retired selection deadline',lambda q:q['returned']['final_input_read'].__setitem__('finished_elapsed_ms',q['preparation']['selection']['selection_deadline_elapsed_ms'])),
  ('changed original preparation deadline',lambda q:q['returned']['final_input_read'].__setitem__('original_preparation_deadline_elapsed_ms',q['preparation']['event']['input_deadline_elapsed_ms']+1)),
  ('replayed final input',lambda q:q['returned']['final_input_read'].__setitem__('input_or_model_replayed',True)),
  ('renewed final proof',lambda q:q['returned']['final_input_read'].__setitem__('proof_renewed',True)),
  ('wrong physical display',lambda q:q['returned']['final_input_read'].__setitem__('display_id',0)),
  ('unaccepted original input',lambda q:q['returned'].__setitem__('accepted',False)),
  ('claim falsely already accepted',lambda q:q['claim'].__setitem__('accepted',True)),
  ('incomplete fresh tree',lambda q:q['fresh'].__setitem__('complete',False)),
  ('mutated exact target subtree',lambda q:q['fresh']['nodes'][18].__setitem__('description','changed')),
  ('omitted capsule',lambda q:q['fresh'].pop('hcsn_flight_prepared_route'))]:
  q=carrier();edit(q);refresh_carrier(q);check('actual dispatcher rejects '+label,lambda q=q:actual_dispatch(q),False)
 for label,edit in [
  ('new offered action',lambda q:q['fresh']['click_nodes'].append('n2')),
  ('changed ad parent',lambda q:q['fresh']['nodes'][0].__setitem__('text','changed')),
  ('changed ad evidence',lambda q:q['fresh']['ctrip_ad_dismiss'].__setitem__('derived_label','购买')),
  ('changed ad action policy',lambda q:q['fresh']['action_policy'].__setitem__('n3','requires_confirmation'))]:
  q=carrier(ad=True);edit(q);refresh_carrier(q);check('actual prepared ad rejects '+label,lambda q=q:actual_dispatch(q),False)
 def returned_policy(extra=None,commit_state=False):
  q=carrier();b,p,block,packet,se,msha=selected_bundle()
  p=q['preparation'];se=p['selection']
  # Rebuild the same explicit selected event from the qualified source capsule.
  se={k:v for k,v in p['event'].items() if k not in ('kind','prior_role','prepared_role')}
  se.update(kind='prepared_route_proposal_selected',model_run_id=q['packet']['model_run_id'],
       numeric_proposal_sha256=q['data']['files'][base+'hcsn-flight-route-proposal-'+q['packet']['model_run_id']+'.json']['sha256'],
       selection_deadline_elapsed_ms=p['selection']['selection_deadline_elapsed_ms'])
  event={'kind':'routed_original_dispatch_returned','model_run_id':q['packet']['model_run_id'],
       'numeric_proposal_sha256':se['numeric_proposal_sha256'],'receipt':q['returned'],'numeric_state_committed':False}
  ev=copy.deepcopy(route['hcsn_policy']['events'][:2])+[p['event']]+block+[se,event]
  if extra is not None:extra(ev,q)
  pol=copy.deepcopy(route['hcsn_policy']);pol.update(events=ev,actual_gpu_forward_calls=4,phase_decisions=2,
       independently_verified_inputs=0,state_sha256=F.float_hash(block[0]['next_state'] if commit_state else [.5]*64),terminal_goal_verified=False)
  rr=copy.deepcopy(route);rr.update(hcsn_policy=pol,routing_dispatch_calls=1,pending_numeric_branch=True)
  term={'error':'EXPLICIT_SYNTHETIC_NO_EFFECT_READ','max_model_rounds':original['003.json']['max_model_rounds'],'goal_verified':False}
  q['data']['files'][base+'observation-'+anchor['observation_id']+'.json']=entry(anchor)
  q['data']['files'][base+'observation-'+original['021.json']['observation_id']+'.json']=entry(original['021.json'])
  obs=lambda oid:F.observation(q['data'],base,oid,binding,original_api)
  return F._search_policy(q['data'],base,binding,term,rr,pol,macro,msha,owner_spec,obs)
 def no_commit():
  v=returned_policy();assert v['route_inputs']==1 and v['route_commits']==0 and v['committed_input_effects']==0 and not v['finished']
 check('full actual policy accepted synthetic return stays uncommitted without effect',no_commit)
 check('full actual policy rejects state advanced on accepted return alone',lambda:returned_policy(commit_state=True),False)
 check('full actual policy rejects return marked committed',lambda:returned_policy(lambda e,q:e[-1].__setitem__('numeric_state_committed',True)),False)
 check('full actual policy requires explicit selected capsule before input',lambda:returned_policy(lambda e,q:e.pop(-2)),False)
 check('full actual policy cannot commit without fresh independent read',
       lambda:returned_policy(lambda e,q:e.append({'kind':'routed_actual_effect_commit','numeric_state_committed':True,'model_run_id':q['packet']['model_run_id']})),False)

 checks_ast=[]
 old=ast.parse(P.read_text());new=ast.parse(a.source.read_text())
 of={n.name:n for n in old.body if isinstance(n,ast.FunctionDef)};nf={n.name:n for n in new.body if isinstance(n,ast.FunctionDef)}
 for name,node in of.items():
  if name not in {'paths_for','_route_dispatch','_search_policy'}:
   check('unchanged legacy function AST '+name,lambda n=name,x=node:F.need(ast.dump(x,include_attributes=False)==ast.dump(nf[n],include_attributes=False),'LEGACY_FUNCTION'))
except BaseException as e:
 cases.append({'case':'qualification setup or execution','pass':False,'error':repr(e),'traceback':traceback.format_exc()})
report={'schema':'hepta.ctrip022.prepared-route.consumer-host-qualification.v2','passed':all(x['pass'] for x in cases),
 'case_count':len(cases),'checks':cases,'phone_calls':0,'model_calls':0,'new_accepted_business_input':False,
 'fixture_scope':'unaltered original021 failed observations; all new prepared/select/capture events explicitly synthetic',
 'full_flight_business_success_fixture':False,'source':{'path':str(a.source),'sha256':hashlib.sha256(a.source.read_bytes()).hexdigest()},
 'original_refs':pins,'original_device_failure_preserved':True}
out=a.out/'RESULT.json'
with out.open('x',encoding='utf-8') as f:json.dump(report,f,ensure_ascii=False,indent=2);f.write('\n')
print(json.dumps({'passed':report['passed'],'cases':len(cases),'failures':[x for x in cases if not x['pass']],
 'result':{'path':str(out),'bytes':out.stat().st_size,'sha256':hashlib.sha256(out.read_bytes()).hexdigest()}},ensure_ascii=False))
raise SystemExit(0 if report['passed'] else 1)
