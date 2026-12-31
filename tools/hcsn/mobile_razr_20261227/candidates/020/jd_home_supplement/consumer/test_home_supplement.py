#!/usr/bin/env python3
"""Real retained node fixtures plus actual-JAR role projections; data-only tests."""
from pathlib import Path
import argparse,ast,copy,hashlib,importlib.util,json,sys
sys.dont_write_bytecode=True
R=Path('/home/qq/hepta-razr-final-e20-20261229');D=Path(__file__).resolve().parent.parent
PARENT=R/'jd019-consumer-newround-r2';DEPS=PARENT/'reference/controller018'
PINS={'hcsn_receipt_common.py':'433d98d7f0014ab861df9c93859404a10412d7eb49cee57ffba902f045a7192b','hcsn_input_read_proof.py':'ed59d5edc7cf7ef85f0a1cef8f3c8a7737ee86bbb68a7f6f728e8b744ff0a32f','hcsn_jd_result_verifier.py':'86e14256f3081b13cc439a4ba237874974871689dbc59844d71f6872482bc54d'}
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
for name,digest in PINS.items():assert sha(DEPS/name)==digest
sys.path.insert(0,str(DEPS))
def load(name,path):
 spec=importlib.util.spec_from_file_location(name,path);m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m);return m
ap=argparse.ArgumentParser();ap.add_argument('--consumer',type=Path,required=True);ap.add_argument('--roles',type=Path,required=True);ap.add_argument('--report',type=Path,required=True);ap.add_argument('--actual-jar',type=Path,required=True);ap.add_argument('--actual-jar-sha256',required=True);a=ap.parse_args()
assert sha(a.actual_jar)==a.actual_jar_sha256
assert sha(a.consumer)=='79e344d067648437234b3d00613ba513e468eec1aa73193e62af1f966a73a327'
assert sha(PARENT/'candidate/source/ordinary_hcsn_jd_workflow.py')=='265cddcf5998a7e046226e6f613476081a859a164058deced2aa9593467a17a4'
M=load('supplement_candidate',a.consumer);B=load('frozen019',PARENT/'candidate/source/ordinary_hcsn_jd_workflow.py')
checks=[]
def ok(name,value=True):
 assert value,name;checks.append({'name':name,'pass':True})
def reject(name,fn,code=None):
 try:fn()
 except Exception as e:
  if code is not None:assert code in str(e),(name,str(e))
  ok(name);return
 raise AssertionError('accepted '+name)
def node(j,id):return next(n for n in j['nodes'] if n['id']==id)
roles=json.loads(a.roles.read_text())
assert roles['schema']=='hepta.jd019.actual-class-derived-role-fixture.v1'
assert roles['actual_class_source']=='file:'+str(a.actual_jar)
assert roles['phone_calls']==0 and roles['input_calls']==0 and roles['phone_success_claimed'] is False
observations={}
for row in roles['rows']:
 p=Path(row['original_path']);assert p.parent==D/'audit-r1' and sha(p)==row['original_sha256']
 raw=json.loads(p.read_text());assert raw['graph_sha256']==row['original_graph_sha256']
 derived=copy.deepcopy(raw);derived['jd_home_observed_roles']=row['derived_projection'];derived['jd_home_text_navigation']=row['derived_navigation']
 observations[p.name]=(raw,derived)
 q=row['derived_projection']['read_only_search_request']
 ok('actual-JAR projection binds primary '+raw['observation_id'],M._home(derived,q)['id']=='n63')
 ok('input authority remains false '+raw['observation_id'],row['derived_projection']['grants_action_authority'] is False and row['raw_nodes_rewritten'] is False)
 if p.name!='after-capture-general-15.json':
  ok('legacy original projection accepted unchanged '+raw['observation_id'],B._home(raw,q)['id']=='n63')
fresh,derived=observations['after-capture-general-15.json'];request=derived['jd_home_observed_roles']['read_only_search_request']
oldA=observations['after-capture-general-14.json'][0];oldB=observations['after-capture-general-16.json'][0]
ok('original failed observation remains without a home role','jd_home_observed_roles' not in fresh)
reject('frozen019 consumer rejects actual-JAR two-leaf projection',lambda:B._home(derived,request),'JD_ACTUAL_HOME_TEXT_REGION_NOT_RIGHT_BUTTON')
ok('candidate accepts primary recommendation only',M._home(derived,request)['id']=='n63')
ok('candidate does not reinterpret right search button',derived['jd_home_observed_roles']['right_button_node']=='n65')
def bad(name,edit):
 j=copy.deepcopy(derived);edit(j)
 reject(name,lambda:M._home(j,request))
for k in ('clickable','editable','password','scrollable','heading','collection','focused','selected','checkable','checked','showing_hint_text'):
 bad('secondary '+k,lambda j,k=k:node(j,'n83').update({k:True}))
for k in ('visible','enabled'):bad('secondary '+k,lambda j,k=k:node(j,'n83').update({k:False}))
for action in (16,32,2097152,4096,16908349,999999):
 bad('secondary interaction '+str(action),lambda j,action=action:node(j,'n83')['actions'].append(action))
for k in ('description','hint','resource'):bad('secondary nonempty '+k,lambda j,k=k:node(j,'n83').update({k:'other'}))
for value in ('','bad\ntext','bad\u202etext'):
 bad('secondary invalid text '+repr(value),lambda j,value=value:node(j,'n83').update(text=value))
bad('secondary button class',lambda j:node(j,'n83').update({'class':'android.widget.Button'}))
bad('secondary declared descendants',lambda j:node(j,'n83').update(children=1))
bad('secondary equals primary',lambda j:node(j,'n83').update(text=node(j,'n82')['text']))
bad('secondary wrong parent',lambda j:node(j,'n83').update(parent='n65'))
bad('secondary duplicate path',lambda j:node(j,'n83').update(path=node(j,'n82')['path']))
bad('secondary cross window',lambda j:node(j,'n83').update(window=j['window_id']+1))
bad('primary interactive candidate',lambda j:node(j,'n82').update(clickable=True))
bad('primary changed description',lambda j:node(j,'n82').update(description='other'))
bad('primary descendants',lambda j:node(j,'n82').update(children=1))
bad('secondary overlaps primary',lambda j:node(j,'n83').update(bounds=[300,311,493,357]))
bad('secondary outside region',lambda j:node(j,'n83').update(bounds=[361,311,503,357]))
bad('secondary vertically outside primary',lambda j:node(j,'n83').update(bounds=[361,280,493,357]))
bad('region wrong ancestry',lambda j:node(j,'n63').update(parent='n13'))
bad('region count3',lambda j:node(j,'n63').update(children=3))
def duplicate_bar(j):
 n=copy.deepcopy(node(j,'n13'));n.update(id='n999',path='0/99');j['nodes'].append(n)
bad('duplicate search bar',duplicate_bar)
def duplicate_home(j):
 n=copy.deepcopy(next(n for n in j['nodes'] if n['description']=='首页' and n['selected']));n.update(id='n998',path='0/98');j['nodes'].append(n)
bad('duplicate selected home',duplicate_home)
def third_region(j):
 n=copy.deepcopy(node(j,'n63'));n.update(id='n997',path='0/11/0/4');j['nodes'].append(n);node(j,'n43')['children']=5
bad('third independent search candidate',third_region)
def descendant(j):
 n=copy.deepcopy(node(j,'n83'));n.update(id='n996',path='0/11/0/1/1/0',parent='n83',clickable=True);n['actions'].append(16);j['nodes'].append(n)
bad('hidden actionable descendant',descendant)
bad('scan sibling role changed',lambda j:node(j,'n62').update(description='支付'))
bad('camera sibling role changed',lambda j:node(j,'n64').update(description='other'))
bad('right button becomes editor',lambda j:node(j,'n65').update(editable=True))
bad('root class changed',lambda j:node(j,'n1').update({'class':'android.view.ViewGroup'}))
bad('projection lies about primary',lambda j:j['jd_home_observed_roles'].update(displayed_search_bar_text='other'))
bad('projection swaps right and primary',lambda j:j['jd_home_observed_roles'].update(text_region_node='n65',right_button_node='n63'))
bad('projection claims authority',lambda j:j['jd_home_observed_roles'].update(grants_action_authority=True))
# Preserve the original failure bytes. Only this derived HOST fixture receives a
# role computed by the actual candidate JAR and a corresponding hypothetical ready flag.
wp=D/'audit-r1/after-capture-general-07.json'
assert sha(wp)=='b1c0376dd716aacc8942a3814f4ecd1caa4e9e9a77e5dc99a7d546dc4cc1e68b'
workflow=json.loads(wp.read_text())
retired=next(e for e in workflow['events'] if e['kind']=='unclaimed_home_proposal_retired_for_new_round')
original_event=next(e for e in workflow['events'] if e['kind']=='fresh_home_new_round_read')
state=next(e['next_state'] for e in workflow['events'] if e['kind']=='actual_hcsn_numeric_candidate' and e['role']=='DISMISS_AUTHENTICATION' and e.get('selected') is True)
assert M.float_hash(state)==workflow['state_sha256']
def round_fixture():
 r={'stage':'retired','reads':0,'source':copy.deepcopy(oldA),'failed':copy.deepcopy(oldB),
  'retired_at':retired['retired_elapsed_ms'],'work_deadline':retired['original_work_deadline_elapsed_ms'],
  'retirement_id':retired['retirement_id'],'retired_model':retired['model_run_id'],'decisions':2,
  'actions':1,'commits':1,'state_sha256':workflow['state_sha256']}
 e=copy.deepcopy(original_event);e['home_ready']=True
 return r,e,copy.deepcopy(derived)
r,e,current=round_fixture()
M._home_new_round_read(r,e,lambda oid:current,request,state,2,1,1)
ok('unchanged typed new-round reader accepts actual-JAR derived role',r['stage']=='read' and r['reads']==1 and r['ready_flag'] is True)
ok('original terminal remains failed with four forwards',workflow['goal_verified'] is False and workflow['actual_gpu_forward_calls']==4 and original_event['home_ready'] is False)
reject('same new-round read cannot be replayed',lambda:M._home_new_round_read(r,e,lambda oid:current,request,state,2,1,1),'JD_NEW_HOME_EXACTLY_ONE_FULL_READ')
for mode in ('display','window','task','owner','target','generation','expired','too-early','counter','event-hash','replayed','state-committed','ready-mismatch'):
 r,e,current=round_fixture()
 if mode=='display':current['display_id']+=1
 if mode=='window':current['window_id']+=1
 if mode=='task':current['task_id_android']+=1
 if mode=='owner':current['owner_sha256']='f'*64
 if mode=='target':current['target_sha256']='f'*64
 if mode=='generation':current['generation']='changed'
 if mode=='expired':r['work_deadline']=current['finished_elapsed_ms']
 if mode=='too-early':r['retired_at']=current['started_elapsed_ms']+1
 if mode=='counter':r['actions']=0
 if mode=='event-hash':e['graph_sha256']='f'*64
 if mode=='replayed':e['input_replayed']=True
 if mode=='state-committed':e['numeric_state_committed']=True
 if mode=='ready-mismatch':e['home_ready']=False
 reject('unchanged new-round rejects '+mode,lambda:M._home_new_round_read(r,e,lambda oid:current,request,state,2,1,1))
# Explicitly identify the narrow AST delta instead of treating changed semantics
# as an unchanged whole-file pin.
old=ast.parse((PARENT/'candidate/source/ordinary_hcsn_jd_workflow.py').read_text());new=ast.parse(a.consumer.read_text())
of={n.name:n for n in old.body if isinstance(n,ast.FunctionDef)};nf={n.name:n for n in new.body if isinstance(n,ast.FunctionDef)}
ok('only one new data helper',set(nf)-set(of)=={'_home_passive_supplement'})
for name in of:
 if name=='_home_displayed_text':continue
 ok('original function AST unchanged '+name,ast.dump(of[name])==ast.dump(nf[name]))
body=nf['_home_displayed_text'].body
new_if=[n for n in body if isinstance(n,ast.If) and ast.unparse(n.test)=="region['children'] == 2"]
assert len(new_if)==1;body.remove(new_if[0])
ok('old displayed-label branches retained exactly',ast.dump(of['_home_displayed_text'])==ast.dump(nf['_home_displayed_text']))
report={'schema':'hepta.jd019.home-supplement-consumer-boundaries.v1','pass':True,'check_count':len(checks),'checks':checks,
 'consumer':{'path':str(a.consumer),'sha256':sha(a.consumer)},'actual_java_role_fixture':{'path':str(a.roles),'sha256':sha(a.roles)},
 'original_phone_evidence_rewritten':False,'derived_ready_fixture_is_phone_receipt':False,
 'full_workflow_current_phone_success_claimed':False,'phone_calls':0,'input_calls':0,'model_calls':0}
with a.report.open('x') as f:json.dump(report,f,ensure_ascii=False,indent=2);f.write('\n')
print(json.dumps({'pass':True,'check_count':len(checks),'report_sha256':sha(a.report),'phone_calls':0}))
