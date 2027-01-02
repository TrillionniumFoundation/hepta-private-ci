"""HOST-only refusal, new UI-domain, recovery and inherited-guard regression.

Synthetic records below are test inputs, never phone or business evidence.
No Phone, ADB, shell, process launch, lock or device access is performed.
"""
import argparse
import ast
import contextlib
import copy
import hashlib
import importlib.util
import io
import json
import types
from pathlib import Path

ROOT=Path(__file__).resolve().parent
spec=importlib.util.spec_from_file_location('readonly032',ROOT/'readonly_controller032.py')
r=importlib.util.module_from_spec(spec);spec.loader.exec_module(r)
checks=[];refusals=[]

def check(ok,name):
 if not ok:raise AssertionError(name)
 checks.append(name)

def refuse(fn,name):
 try:fn()
 except (RuntimeError,ValueError,TypeError,KeyError,AttributeError,SystemExit):
  checks.append(name);refusals.append(name);return
 raise AssertionError('unexpected admission: '+name)

def mutate(value,key,new):
 result=copy.deepcopy(value);result[key]=new;return result

def main():
 p=argparse.ArgumentParser();p.add_argument('--base',type=Path,required=True);p.add_argument('--output',type=Path,required=True)
 args=p.parse_args();raw=args.base.read_bytes();check(r.pin(raw)==r.BASE_PIN,'actual complete032 base pinned')
 policy=r.read_policy();entry=r.sha((ROOT/'readonly_controller032.py').read_bytes())
 b=r.build_base(raw,args.base,policy,entry)
 # Source loading and pure binding checks do not instantiate Phone.
 check(b.HTP316_PRODUCT_BINDING==r.PRODUCT and b.HTP316_BUILD_BINDING_SHA256==r.PRODUCT_BINDING_SHA,'same actual product binding')
 fixture=types.SimpleNamespace(target_package='com.motorola.cn.calculator',dex=Path('/nonexecuted-probe.dex'))
 state=r.create_state(b,fixture,policy,entry);b.readonly_check(state);check(True,'fresh no-model readonly state admitted')
 for key,new in {
  'schema':'hepta.ordinary-owned-ui.edit1gpu-032-functional.cohort1.v1',
  'controller_protocol':'hepta.ordinary-owned-ui.edit1gpu-027.cohort1.v1',
  'controller_evidence_route':'hepta.edit1gpu.jd-ctrip-032-functional-cohort1-evidence-route.v1',
  'version_code':568766028,'version_name':'0.568766029.0-hcsn-local-bg','apk_sha256':'d'*64,
  'controller_product_binding_sha256':'e'*64,'readonly_entry_sha256':'f'*64,
  'readonly_policy_pin':{'bytes':1,'sha256':'e'*64},'readonly_original_driver_pin':{},
  'controller_entry_mode':None,'target_user':0,'expected_profile':'hepta-hcsn-razr-edit1-gles',
  'expected_compute':'gpu','selection_mode':'manual','start_refusal_protocol':'legacy',
  'start_attempted':True,'business_start_observed':True,'business_task_id':'1'*32,
  'model_inference_authorized':True,'target_app_input_authorized':True,
  'general_task_id':'1'*32,'contacts_model_read_attempt':{'x':1},'xiaomi_home_readonly_attempt':{'x':1},
  'readonly_target_policy':{},'instruction':'开始下单','instruction_sha256':'e'*64,
 }.items():refuse(lambda k=key,n=new:b.readonly_check(mutate(state,k,n)),'foreign or changed state: '+key)
 for key,value in {'schema':'hepta.ordinary-explicit-readonly029-owned-ui.v1','controller_protocol':'hepta.explicit-readonly029.single-initial-view.cohort1.v1','controller_evidence_route':'hepta.explicit-readonly029.no-model-no-target-input.v1','start_refusal_protocol':'hepta.explicit-readonly029.business-start-forbidden.v1','version_code':568766029,'apk_sha256':'6ebcc7a230780d3477c1f94565c68c01d211fcb4c9077f3379d9445b355fd1f4','controller_product_binding_sha256':'38a8b2d3758c3b5b7f5a19e305e1681a6298a714249d2f445ed9d0dc63cec2bc'}.items():
  refuse(lambda k=key,v=value:b.readonly_check(mutate(state,k,v)),'prior029 readonly state refused '+key)
 for package in ('com.motorola.camera5','com.motorola.cn.gallery','com.netease.cloudmusic','ctrip.android.view','com.motorola.stylus',
                 'com.xiaomi.shop','org.trillionnium.owneropen','unknown.package','com.motorola.cn.calculator;sh'):
  refuse(lambda q=package:r.policy_row(policy,q),'excluded or unknown package '+package)
 check(len(policy['rows'])==111 and len([x for x in policy['rows']if x['android_user']==10])==54,'all observed user-package rows retained')
 check(len(policy['eligible_packages'])==14,'fourteen initial-view candidates; no success claim')
 check(all(x['initial_view_test']=='NOT_RUN' and x['hcsn_business_result_claimed'] is False for x in policy['rows']),'inventory is not a test pass')

 def ui(text,armed=False,**overrides):
  s=copy.deepcopy(state)
  if armed:s['explicit_readonly_attempt']={'synthetic':True}
  a=types.SimpleNamespace(text=text,start_task=False,stop_task=text=='停止',owner_task_ui=False)
  for k,v in overrides.items():setattr(a,k,v)
  node={'text':text,'window_id':7};obs=[{'text':r.TITLE,'visible':True,'window_id':7}]
  return r.ui_kind(obs,s,node,a,lambda o,_:o)
 for text,kind in ((r.CHOOSE,'choose'),(r.OPEN,'open'),('计算器 · 工作资料 10\ncom.motorola.cn.calculator','select'),('取消','cancel')):
  check(ui(text)==kind,'exact idle UI '+kind)
 for text in ('开始任务','用本机模型执行所选应用只读任务','允许','下单','支付','选择本地模型',r.RECOVER,'停止',
              '京东 · 工作资料 10\ncom.jingdong.app.mall','计算器 · 工作资料 0\ncom.motorola.cn.calculator'):
  refuse(lambda t=text:ui(t),'forbidden idle UI '+text)
 for text in (r.CHOOSE,r.OPEN,'取消','计算器 · 工作资料 10\ncom.motorola.cn.calculator'):
  refuse(lambda t=text:ui(t,True),'no second request/selection after arm '+text)
 check(ui('停止',True)=='stop' and ui(r.RECOVER,True)=='recover','only original Stop/recover after arm')
 refuse(lambda:ui('停止',True,stop_task=False),'Stop needs explicit flag')
 refuse(lambda:ui(r.RECOVER,True,stop_task=True),'recover is not Stop')
 refuse(lambda:ui(r.OPEN,start_task=True),'Start flag never admitted')
 refuse(lambda:ui(r.OPEN,owner_task_ui=True),'owner business flag never admitted')
 refuse(lambda:r.ui_kind([],state,{'text':'取消','window_id':7},types.SimpleNamespace(text='取消',start_task=False,
  stop_task=False,owner_task_ui=False),lambda o,_:o),'cancel outside exact dialog rejected')
 for arg in ('--start-task','--owner-task-ui','--target-user','--selection-mode','--apk-sha256','--allow-physical'):
  with contextlib.redirect_stderr(io.StringIO()):
   refuse(lambda x=arg:r.parser().parse_args(['capture','--session','/nonexecuted',x]),'unsupported CLI permission '+arg)

 s=copy.deepcopy(state);s['display_id']=1055
 inspection={'path':'/synthetic/review.json','bytes':1,'sha256':'a'*64}
 s['last_input']={'readonly_ui_kind':'choose','target':{'text':r.CHOOSE},'inspection':inspection}
 cmd=['input','-d','1055','tap','100','100'];r.input_admission(s,cmd);check(True,'only exact controller display tap')
 for display in (0,1,1056,-1):refuse(lambda d=display:r.input_admission(s,['input','-d',str(d),'tap','100','100']),'physical/foreign display '+str(display))
 for command in (['input','tap','100','100'],['input','-d','1055','text','arbitrary'],['input','-d','1055','keyevent','HOME']):
  refuse(lambda c=command:r.input_admission(s,c),'unreviewed target-style input '+str(command[3:]))
 bad=copy.deepcopy(s);bad['last_input']['target']['text']='开始任务'
 refuse(lambda:r.input_admission(bad,cmd),'transport cannot relabel business Start as choose')
 for kind in ('SETTINGS_LIST_SCROLL','GENERAL_APP_CATALOGUE_SCROLL','WEB_HELPER_CATALOGUE_SCROLL'):
  bad=copy.deepcopy(s);bad['last_input']={'kind':kind}
  refuse(lambda v=bad:r.input_admission(v,['input','-d','1055','swipe','1','2','3','4','250']),'foreign scroll '+kind)
 for kind in ('HEPTA_MAIN_DIAGNOSTIC_SCROLL','EXPLICIT_APP_CATALOGUE_SCROLL'):
  good=copy.deepcopy(s);good['last_input']={'kind':kind};r.input_admission(good,['input','-d','1055','swipe','1','2','3','4','250'])
  check(True,'permitted idle scroll still needs inherited token '+kind)
  good['explicit_readonly_attempt']={'synthetic':True}
  refuse(lambda v=good:r.input_admission(v,['input','-d','1055','swipe','1','2','3','4','250']),'no scroll after arm '+kind)

 check(b.Phone.__mro__[1].__name__=='Phone','Phone admission extends actual original class')
 check(b.Phone.wire is not b.Phone.__mro__[1].wire,'only fixed wireless wire adapter is added')
 check(b.ADB==r.WIRELESS_ADB and b.SERIAL==r.SERIAL,'fixed endpoint preserves original hardware serial')
 for k,v in [('hardware_serial','OTHER'),('phone_boot','00000000-1111-2222-3333-444444444444'),('wireless_endpoint','192.168.0.99:1')]:
  refuse(lambda k=k,v=v:b.readonly_check(mutate(state,k,v)),'changed fixed transport identity '+k)
 for name in ('lock_check','command','private','installed'):
  check(getattr(b.Phone,name) is getattr(b.Phone.__mro__[1],name),'inherited unmodified Phone.'+name)
 for name in ('physical','live','inspect','create','release','require_idle','precreate_busy_domain_census',
              'main_worker_census','require_tap_review_lifetime','require_final_tap_deadline','selected_button',
              'release_absence_census','operation_lock_identity','acquire_operation_lock','app_observation'):
  original=types.ModuleType('preservation_'+name);original.__file__=str(args.base)
  exec(compile(raw,str(args.base),'exec'),original.__dict__)
  check(getattr(b,name).__code__.co_code==getattr(original,name).__code__.co_code
   and getattr(b,name).__code__.co_consts==getattr(original,name).__code__.co_consts,'preserved code and constants '+name)
 inherited=r.function_source(raw,'tap');patched=r.tap_source(raw)
 for marker in ('physical(phone, out, \'before-tap\')','selected_button(actual_ob','p.observe_final(',
  'require_final_tap_deadline(state, receipt, final_ax_started)','windows(observation) == windows(actual_ob) == windows(old_ob)',
  "phone.input_deadline = final_deadline",'timeout=1.5','require_tap_review_lifetime(state, receipt)'):
  check(marker in inherited and patched.count(marker)==inherited.count(marker),'original tap gate retained '+marker)
 check('final_ax_started + 1.5' in patched and "receipt['observed_host_monotonic'] + 120" in patched
  and "state['host_started_monotonic'] + 900" in patched,'no final/input/outer deadline increase')
 refuse(lambda:b.start_refusal_api().capture_before_start(),'no Business Start consumer available')
 refuse(lambda:b.start_refusal_api().release_admission(),'no old Start can authorize readonly release')
 refuse(lambda:r.build_base(raw+b'\n',args.base,policy,entry),'modified source cannot be loaded')

 adapter=r.RecoveryAdapter(b,lambda:None,lambda _:None)
 selected={'package':state['target_package'],'user_id':10,'component':'com.motorola.cn.calculator/com.motorola.cn.calculator.Calculator'}
 adapter.selection_review(selected,state);check(True,'canonical actual launcher matches matrix component')
 for key,new in (('component','com.motorola.cn.calculator/.OtherActivity'),('package','com.motorola.camera5'),('user_id',0)):
  refuse(lambda k=key,n=new:adapter.selection_review(mutate(selected,k,n),state),'changed launcher identity '+key)
 subject=dict(action='recover',once_id='once',task_id='1'*32,generation='11111111-2222-3333-4444-555555555555',
  scope_sha256='b'*64,target_sha256='c'*64,journal_sha256='d'*64,expires_elapsed_ms=90100,boot_count=86,
  display_id=1056,baseline_recoveries=[],observed_elapsed_ms=92101,terminal_ref={'sha256':'e'*64})
 adapter.control_recheck(subject,dict(subject,observed_elapsed_ms=92110));check(True,'same original subject rechecked')
 for key,new in (('journal_sha256','e'*64),('task_id','2'*32),('display_id',0),('baseline_recoveries',['x']),
  ('boot_count',87),('observed_elapsed_ms',90000),('terminal_ref',{'sha256':'f'*64})):
  refuse(lambda k=key,n=new:adapter.control_recheck(subject,mutate(subject,k,n)),'control recheck changed '+key)
 cs=copy.deepcopy(state);cs.update(used_inspections=[inspection['sha256']],latest_inspection=None,
  last_input={'inspection':inspection,'readonly_ui_kind':'recover'})
 adapter.arm_control(cs,subject,inspection);check(cs['readonly_controls']['recover']['dispatch_attempted'] is False,'control reserved before dispatch')
 refuse(lambda:adapter.arm_control(cs,subject,inspection),'same recovery reservation cannot replay')
 adapter.mark_control_dispatch(cs,'recover');check(cs['readonly_controls']['recover']['dispatch_attempted'] is True,'one control dispatch attempt recorded')
 refuse(lambda:adapter.mark_control_dispatch(cs,'recover'),'unknown control outcome cannot replay')

 journal={'task_id':'1'*32,'generation':'11111111-2222-3333-4444-555555555555','owner_uid':10481,
  'target_sha256':'a'*64,'scope_sha256':'b'*64,'boot_count':86,'expires_elapsed_ms':90100}
 request='aaaaaaaa-bbbb-cccc-dddd-eeeeeeeeeeee';start=93000;finish=94000
 def sample(a,z,ps,pf):
  return {'started_elapsed_ms':a,'finished_elapsed_ms':z,'physical':{'0':'0'*64,'1':'1'*64},
   'processes':{'complete':True,'old_creator_absent':True,'started_elapsed_ms':ps,'finished_elapsed_ms':pf,
    'self_pid':123,'self_start_ticks':456,'process_count':100,'inspected_count':99,'inventory_sha256':'c'*64},
   'displays':{'complete':True,'include_disabled':True,'count':3,'exact_name_absent':True,'recorded_id_absent':True,'snapshot_sha256':'d'*64},
   'live':{'complete':True,'root_count':1,'leaf_count':1,'snapshot_sha256':'e'*64,'target_user_id':10,
    'target_task_ids':[],'all_task_ids':[10,11],'recorded_display_empty':True},'recents':{'target_absent':True}}
 proof=dict(schema='hepta.explicit-readonly-current-absence.v2',request_id=request,**{k:journal[k] for k in
  ('task_id','generation','owner_uid','target_sha256','scope_sha256')},journal_sha256='f'*64,current_boot_count=86,
  request_started_elapsed_ms=start,finished_elapsed_ms=finish,deadline_elapsed_ms=start+12000,
  before=sample(93000,93400,93001,93100),after=sample(93500,94000,93800,93900),
  current_controller={'schema':'hepta.recovery-controller-installation.v1','package':r.PKG,'uid':10481,
   'user_id':0,'source_sha256':r.PRODUCT['apk_sha256'],'version_code':568766032},
  current_absence_verified=True,physical_device_identity_unchanged=True,historical_cleanup_rewritten=False,
  automatic_resume=False,grants_action_authority=False,cleanup_known=True)
 state['explicit_readonly_attempt']={'boot_count':86}
 def call(pf,rec_override=None,prior_override=None,body_override=None):
  body=r.encoded(pf) if body_override is None else body_override
  receipt={'schema':'hepta.explicit-readonly-checker-client.v2','request_id':request,'journal_sha256':'f'*64,
   'exit_observed':True,'exit_code':0,'stdout_eof':True,'stdout_overflow':False,'stdout_read_failed':False,
   'stdout_sha256':r.sha(body),'current_absence_verified':True,'journal_retired':True}
  if rec_override:receipt.update(rec_override)
  prior=dict(receipt,journal_retired=False)
  if prior_override:prior.update(prior_override)
  return r.validate_recovery(pf,receipt,prior,body,journal,'f'*64,request,state,95000)
 check(call(proof)['original_recovery_verified'] is True,'synthetic matching recovery receipt accepted as fixture only')
 for key,new in (('task_id','2'*32),('journal_sha256','e'*64),('current_boot_count',87),('request_started_elapsed_ms',92100),
  ('deadline_elapsed_ms',105001),('finished_elapsed_ms',105000),('cleanup_known',False),
  ('physical_device_identity_unchanged',False),('historical_cleanup_rewritten',True),('automatic_resume',True),('grants_action_authority',True)):
  refuse(lambda k=key,n=new:call(mutate(proof,k,n)),'recovery rejects '+key)
 for key,new in (('exit_code',1),('exit_code',True),('stdout_eof',False),('stdout_overflow',True),('stdout_read_failed',True),
  ('stdout_sha256','d'*64),('journal_retired',False),('current_absence_verified',False)):
  refuse(lambda k=key,n=new:call(proof,{k:n}),'checker or publication rejects '+key)
 refuse(lambda:call(proof,prior_override={'journal_retired':True}),'retirement must follow before-retire record')
 for owner in ('source_sha256','version_code','uid','user_id'):
  bad=copy.deepcopy(proof);bad['current_controller'][owner]=('d'*64 if owner=='source_sha256' else 568766028 if owner=='version_code' else 10)
  refuse(lambda p=bad:call(p),'different actual controller '+owner)
 for part,key,new in (('processes','old_creator_absent',False),('processes','complete',False),('processes','self_pid',124),
  ('displays','recorded_id_absent',False),('displays','include_disabled',False),('live','target_task_ids',[99]),
  ('live','target_user_id',0),('live','all_task_ids',[11,10]),('recents','target_absent',False)):
  bad=copy.deepcopy(proof);bad['after'][part][key]=new
  refuse(lambda p=bad:call(p),'incomplete recovery '+part+'.'+key)
 bad=copy.deepcopy(proof);bad['after']['physical']['0']='2'*64
 refuse(lambda:call(bad),'physical identity changed between recovery samples')
 bad=copy.deepcopy(proof);bad['after']['started_elapsed_ms']=93399
 refuse(lambda:call(bad),'overlapping recovery samples')
 refused_observation={'schema':r.RECOVERY_OBSERVATION,'once_id':'once','task_id':'1'*32,
  'business_goal_verified':False,'grants_action_authority':False,'outer_release_is_inner_proof':False,
  'normal_close_failure_rewritten':False,'start_observed':True,'cleanup_known':True,'original_recovery_verified':True,
  'current_absence_verified':False,'recovery_cleanup_verified':True}
 original=types.SimpleNamespace(require_intent=lambda _: {'once_id':'once','bound':{'task_id':'1'*32}})
 adapter=r.RecoveryAdapter(b,lambda:original,lambda _:None)
 refuse(lambda:adapter.require_release({'explicit_readonly':refused_observation},state),'recovery receipt alone cannot release outer helper')
 passed=dict(refused_observation,current_absence_verified=True)
 adapter.require_release({'explicit_readonly':passed},state);check(True,'release needs original recovery plus new absence')
 for key in ('original_recovery_verified','cleanup_known','recovery_cleanup_verified','start_observed'):
  refuse(lambda k=key:adapter.require_release({'explicit_readonly':dict(passed,**{k:False})},state),'release incomplete '+key)

 result={'schema':'hepta.explicit-readonly032.host-qualification.v1','passed':True,'checks':len(checks),
  'expected_refusals':len(refusals),'phone_operations':0,'adb_operations':0,'subprocesses':0,
  'production_mutex_touched':False,'business_success_claimed':False,'phone_cleanup_proof_claimed':False,
  'synthetic_recovery_records_are_fixtures_only':True,'actual_base':r.pin(raw),'entry':r.pin((ROOT/'readonly_controller032.py').read_bytes()),
  'policy':r.POLICY_PIN,'check_names':checks,'refusal_names':refusals}
 args.output.write_bytes(r.encoded(result));print(json.dumps({k:v for k,v in result.items() if k not in ('check_names','refusal_names')}))

if __name__=='__main__':main()
