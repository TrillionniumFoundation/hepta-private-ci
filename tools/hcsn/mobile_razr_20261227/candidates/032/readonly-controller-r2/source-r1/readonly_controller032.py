"""Separate 032 initial-view domain. No model Start or target-app input exists here.

The pinned original controller remains an immutable dependency. Its transport,
physical display checks, installation binding, clocks, leases and release code
are reused. Only this new process receives the explicit UI/recovery adapters.
"""
import argparse
import ast
import contextlib
import copy
import fcntl
import hashlib
import json
import math
import os
import re
import shlex
import stat
import sys
import time
import traceback
import types
import uuid
from pathlib import Path

ROOT=Path(__file__).resolve().parent
SESSION_ROOT=ROOT/'sessions'
BASE = Path('/home/qq/hepta-razr-d1b5e200-controller032-readonly-r1/runtime-base-r1/controller/ordinary_task_driver032_functional.py')
BASE_PIN = {'bytes': 438214, 'sha256': '7b3c3492db0511e944f1040745c71e294a091797abb6877905fdd485ee5b7f51'}
PRODUCT_BINDING_SHA = 'ec2b4c260bbacab5047edbeb75c73b9d1c3a64fa31a7f6f649831106d64ff07f'
POLICY_PIN = {'bytes': 53449, 'sha256': '1a5b597df66e7523604ecda75137931d3b0efbce7f35fdd0a715228bf67cd4e0'}
PRODUCT = {'version_code': 568766032, 'version_name': '0.568766032.0-hcsn-local-bg', 'apk_sha256': '7b12bdeb85afb65175d817ae82ad7d62e8986b5562f7be5f2f943a2102721905'}
SCHEMA='hepta.ordinary-explicit-readonly032-owned-ui.v1'
PROTOCOL='hepta.explicit-readonly032.single-initial-view.cohort1.v1'
ROUTE='hepta.explicit-readonly032.no-model-no-target-input.v1'
NO_START='hepta.explicit-readonly032.business-start-forbidden.v1'
PROFILE='no-model-explicit-readonly'
COMPUTE='none'
OPEN='查看所选应用后台首页'
CHOOSE='选择其他工作资料应用'
RECOVER='清理所选应用后台空间'
TITLE='选择后台查看的应用'
HASH=r'[0-9a-f]{64}'
UUID=r'[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}'
TASK=r'[0-9a-f]{32}'
PKG='org.trillionnium.hepta.local'
MODEL_RESULT=False

def need(ok,why):
 if not ok:raise RuntimeError('READONLY032_'+why)

def sha(raw):return hashlib.sha256(raw).hexdigest()

def encoded(value):return (json.dumps(value,ensure_ascii=False,sort_keys=True,indent=2,allow_nan=False)+'\n').encode()

def regular(path,maximum=8388608):
 path=Path(path);s=path.lstat()
 need(stat.S_ISREG(s.st_mode) and s.st_nlink==1 and 0<s.st_size<=maximum,'REGULAR_COMPLETE_FILE')
 raw=path.read_bytes();after=path.lstat()
 need((s.st_dev,s.st_ino,s.st_size,s.st_mtime_ns)==(after.st_dev,after.st_ino,after.st_size,after.st_mtime_ns)
  and len(raw)==s.st_size,'FILE_CHANGED')
 return raw

def pin(raw):return {'bytes':len(raw),'sha256':sha(raw)}

def closed_json(raw):
 def pairs(rows):
  d={}
  for k,v in rows:need(k not in d,'DUPLICATE_JSON_KEY');d[k]=v
  return d
 value=json.loads(raw.decode('utf-8','strict'),object_pairs_hook=pairs,
  parse_constant=lambda _:(_ for _ in ()).throw(ValueError('nonfinite JSON')))
 need(type(value) is dict,'JSON_OBJECT');return value

def read_policy():
 raw=regular(ROOT/'APP-LAUNCH-POLICY.json',65536);need(pin(raw)==POLICY_PIN,'FROZEN_LAUNCH_POLICY')
 p=closed_json(raw)
 need(p.get('schema')=='hepta.explicit-readonly032.reviewed-launch-policy.v1'
  and p.get('product_version')==568766032 and p.get('model_inference_authorized') is False
  and p.get('target_app_input_authorized') is False and p.get('permission_grant_authorized') is False,'POLICY_DOMAIN')
 return p

def policy_row(policy,package):
 need(type(package) is str and re.fullmatch(r'[A-Za-z][A-Za-z0-9_]*(?:\.[A-Za-z][A-Za-z0-9_]*)+',package),'TARGET_PACKAGE')
 rows=[r for r in policy['rows'] if r['android_user']==10 and r['package']==package]
 need(len(rows)==1 and rows[0]['classification']=='ELIGIBLE_READONLY_INITIAL_VIEW'
  and package in policy['eligible_packages'],'TARGET_NOT_REVIEWED_FOR_INITIAL_VIEW')
 return rows[0]

def require_state(state,policy,entry_sha):
 need(type(state)is dict and state.get('hardware_serial')==SERIAL and state.get('phone_boot')==PHONE_BOOT
  and state.get('wireless_endpoint')==ENDPOINT,'FROZEN_WIRELESS_HARDWARE_BOOT')
 need(type(state) is dict and state.get('schema')==SCHEMA and state.get('controller_protocol')==PROTOCOL
  and state.get('controller_evidence_route')==ROUTE,'FRESH_READONLY_DOMAIN_NO_OLD_STATE')
 need(all(type(state.get(k)) is type(v) and state[k]==v for k,v in PRODUCT.items()),'ACTUAL_SIGNED032')
 need(state.get('readonly_entry_sha256')==entry_sha and state.get('readonly_policy_pin')==POLICY_PIN
  and state.get('readonly_original_driver_pin')==BASE_PIN
  and state.get('controller_product_binding_sha256')==PRODUCT_BINDING_SHA,'EXACT_ENTRY_POLICY_AND_BASE')
 need(state.get('selection_mode')=='general' and state.get('controller_entry_mode')=='ordinary_main_vd_v1'
  and type(state.get('target_user')) is int and state['target_user']==10,'OWNED_MAIN_WORK10_ONLY')
 need(state.get('expected_profile')==PROFILE and state.get('expected_compute')==COMPUTE
  and state.get('start_refusal_protocol')==NO_START,'NO_MODEL_DOMAIN')
 need(state.get('start_attempted') is False and state.get('business_start_observed') is False
  and state.get('business_task_id') is None and state.get('model_inference_authorized') is False
  and state.get('target_app_input_authorized') is False,'BUSINESS_START_OR_TARGET_INPUT_FORBIDDEN')
 need(not any(state.get(k) for k in ('contacts_model_read_attempt','xiaomi_home_readonly_attempt','note_target_set',
  'general_task_id','general_start_dispatch_attempted','general_start_host_quiet','general_recovery_host_quiet')),'FOREIGN_BUSINESS_STATE')
 need(state.get('readonly_instruction')==state.get('instruction')==instruction(state.get('target_package'))
  and state.get('instruction_sha256')==sha(state['instruction'].encode()),'EXACT_INITIAL_VIEW_INSTRUCTION')
 need(state.get('readonly_target_policy')==policy_row(policy,state['target_package']),'FROZEN_TARGET_LAUNCH_REVIEW')

def instruction(package):return '只读查看工作资料应用 '+str(package)+' 的初始画面并退出。'

def ui_kind(observation,state,node,args,focused):
 need(args.start_task is False and args.owner_task_ui is False,'NO_BUSINESS_UI_FLAGS')
 need(type(args.text) is str and args.text and args.text==node.get('text'),'EXACT_TEXT_SELECTOR_REQUIRED')
 text=node['text'];attempt=state.get('explicit_readonly_attempt')
 if attempt:
  need(text in ('停止',RECOVER),'SINGLE_USE_INITIAL_VIEW_NO_MORE_SELECTION_OR_APP_INPUT')
  kind='stop' if text=='停止' else 'recover'
  need(args.stop_task==(kind=='stop'),'EXPLICIT_STOP_FLAG')
  return kind
 need(args.stop_task is False,'NO_STOP_BEFORE_ORIGINAL_REQUEST')
 if text==CHOOSE:return 'choose'
 if text==OPEN:return 'open'
 rows=focused(observation,state)
 title=[x for x in rows if x.get('text')==TITLE and x.get('visible') is True]
 need(len(title)==1 and title[0].get('window_id')==node.get('window_id'),'EXACT_EXPLICIT_APP_DIALOG')
 if text=='取消':return 'cancel'
 suffix=' · 工作资料 10\n'+state['target_package']
 need(text.endswith(suffix) and 0<len(text[:-len(suffix)])<=200 and text.count('\n')==1,'ONLY_ORIGINAL_TARGET_CATALOGUE_ROW')
 return 'select'

def input_admission(state,command):
 need(command[:3]==['input','-d',str(state.get('display_id'))]
  and type(state.get('display_id')) is int and state['display_id']>1,'PHYSICAL_OR_FOREIGN_DISPLAY_INPUT')
 row=state.get('last_input',{})
 if len(command)>3 and command[3]=='swipe':
  need(not state.get('explicit_readonly_attempt') and row.get('kind') in
   ('EXPLICIT_APP_CATALOGUE_SCROLL','HEPTA_MAIN_DIAGNOSTIC_SCROLL'),'ONLY_IDLE_EXPLICIT_LIST_OR_MAIN_SCROLL')
  return
 need(len(command)==6 and command[3]=='tap','ONLY_REVIEWED_UI_TAP')
 kind=row.get('readonly_ui_kind');text=row.get('target',{}).get('text')
 need(kind in ('choose','open','select','cancel','stop','recover'),'READONLY_UI_KIND_REQUIRED')
 if kind in ('stop','recover'):
  control=state.get('readonly_controls',{}).get(kind)
  need(type(control) is dict and control.get('dispatch_attempted') is True
   and control.get('inspection')==row.get('inspection')
   and control.get('dispatch_outcome')=='UNKNOWN_UNTIL_COMMAND_COMPLETES'
   and text==('停止' if kind=='stop' else RECOVER),'ORIGINAL_CONTROL_ONCE_TOKEN')
 elif kind=='open':
  intent=state.get('explicit_readonly_attempt')
  need(text==OPEN and type(intent) is dict and intent.get('dispatch_attempted') is True
   and intent.get('inspection_ref')==row.get('inspection')
   and intent.get('dispatch_outcome')=='UNKNOWN_UNTIL_COMMAND_COMPLETES','ORIGINAL_HOME_ONCE_TOKEN')
 else:
  need(not state.get('explicit_readonly_attempt'),'NO_SELECTION_AFTER_HOME_ARMED')
  if kind=='choose':need(text==CHOOSE,'ONLY_EXPLICIT_SELECTOR_BUTTON')
  elif kind=='cancel':need(text=='取消','ONLY_DIALOG_CANCEL')
  else:need(type(text) is str and text.endswith(' · 工作资料 10\n'+state['target_package'])
   and text.count('\n')==1,'ONLY_ORIGINAL_PACKAGE_SELECTION')

class NoBusinessStart:
 PROTOCOL=NO_START
 def __init__(self,check):self.check=check
 @contextlib.contextmanager
 def observation_window(self,phone,out,label,monotonic):
  self.check(phone.state)
  need(not hasattr(phone,'_preparation_observation_started'),'NO_NESTED_OBSERVATION')
  began=monotonic();need(type(began) in (float,int) and math.isfinite(began) and began>=0,'FINITE_OBSERVATION_CLOCK')
  phone._preparation_observation_started=began
  try:yield
  finally:del phone._preparation_observation_started
 def observe(self,phone,state,*unused):
  self.check(state)
  return {'schema':NO_START,'business_Start_forbidden':True,'grants_action_authority':False}
 def admitted_task(self,observation,state):
  self.check(state)
  need(observation=={'schema':NO_START,'business_Start_forbidden':True,'grants_action_authority':False},'NO_START_OBSERVATION')
  return None
 def capture_before_start(self,*args):raise RuntimeError('READONLY032_BUSINESS_START_FORBIDDEN')
 def release_admission(self,*args):raise RuntimeError('READONLY032_BUSINESS_START_FORBIDDEN')

def function_source(raw,name):
 text=raw.decode();lines=text.splitlines(keepends=True)
 nodes=[n for n in ast.parse(text).body if isinstance(n,ast.FunctionDef) and n.name==name]
 need(len(nodes)==1,'ONE_ORIGINAL_FUNCTION_'+name);n=nodes[0]
 return ''.join(lines[n.lineno-1:n.end_lineno])

def replacement(text,old,new):
 need(text.count(old)==1,'EXACT_REVIEWED_SOURCE_HOOK');return text.replace(old,new,1)

def tap_source(raw):
 s=function_source(raw,'tap')
 s=replacement(s,"    is_start, is_stop = original.get('text') == '开始任务', original.get('text') == '停止'",
  "    readonly_kind = readonly_ui_admission(old_ob, state, original, args)\n    is_start, is_stop = original.get('text') == '开始任务', original.get('text') == '停止'")
 s=replacement(s,"    need(not state.get('explicit_readonly_attempt'),\n         'this original readonly request is single-use; only capture/reconcile/release it')",
  "    need(not state.get('explicit_readonly_attempt') or readonly_kind in ('stop','recover'),\n         'this readonly request admits only its original Stop or cleanup after arming')")
 s=replacement(s,'    contacts_prepared = contacts_control = None','    contacts_prepared = contacts_control = None\n    readonly_control = None')
 s=replacement(s,'    elif is_start:\n        require_idle(prior)',
  "    elif readonly_kind in ('stop','recover'):\n        readonly_control = readonly_control_subject(phone,state,prior,out,'reviewed',readonly_kind)\n    elif is_start:\n        require_idle(prior)")
 s=replacement(s,'    elif is_start:\n        require_idle(latest)',
  "    elif readonly_kind in ('stop','recover'):\n        checked = readonly_control_subject(phone,state,latest,out,'final',readonly_kind)\n        readonly_control_recheck(readonly_control,checked)\n        readonly_control = checked\n    elif is_start:\n        require_idle(latest)")
 s=replacement(s,'    persist(session, state)\n    try:\n        observation_dir',
  "    state['last_input']['readonly_ui_kind'] = readonly_kind\n    if readonly_control is not None:\n        readonly_arm_control(state,readonly_control,receipt_ref)\n    persist(session, state)\n    try:\n        observation_dir")
 s=replacement(s,'    phone.general_recovery_original_dispatch = general_recovery\n    try:',
  "    phone.general_recovery_original_dispatch = general_recovery\n    if readonly_control is not None:\n        readonly_control_dispatch(state,readonly_kind)\n        persist(session,state)\n    try:")
 s=replacement(s,'        if is_explicit_readonly:\n            explicit_readonly_api().mark_ack(state)',
  "        if is_explicit_readonly:\n            explicit_readonly_api().mark_ack(state)\n        if readonly_control is not None:\n            state['readonly_controls'][readonly_kind]['dispatch_outcome']='INPUT_COMMAND_RETURNED_ZERO'")
 return s


SERIAL='ZY22LS7WZT'
PHONE_BOOT='bb5a93d4-42c9-4b5c-98fa-b56646967ade'
ENDPOINT='192.168.0.3:45001'
USB_ADB=['/usr/lib/android-sdk/platform-tools/adb','-H','127.0.0.1','-P','5037','-s',SERIAL]
WIRELESS_ADB=USB_ADB[:-1]+[ENDPOINT]
GUARD_PREFIX='[ "$(getprop ro.serialno)" = ZY22LS7WZT ] || exit 97; [ "$(cat /proc/sys/kernel/random/boot_id)" = bb5a93d4-42c9-4b5c-98fa-b56646967ade ] || exit 98; '

def fixed_wire(b,phone,original_wire,argv,label,timeout=20,allowed=(0,),deadline=None,*,input_ack_wait=False,observation_audit=False):
 """Keep original shell bytes/deadlines; bracket only the original helper push."""
 need(b.ADB==WIRELESS_ADB and b.SERIAL==SERIAL,'FIXED_ENDPOINT_AND_HARDWARE_SERIAL')
 need(phone.state.get('phone_boot')==PHONE_BOOT and phone.state.get('hardware_serial')==SERIAL
  and phone.state.get('wireless_endpoint')==ENDPOINT,'FIXED_ORIGINAL_HARDWARE_BOOT')
 need(type(argv)is list and argv and all(type(x)is str and '\x00'not in x for x in argv),'WIRE_ARGV')
 need(type(input_ack_wait)is bool and type(observation_audit)is bool,'WIRE_OPTIONS')
 if argv[:2]==['shell','-T']:
  need(len(argv)==3 and GUARD_PREFIX in argv[2],'EVERY_SHELL_RETAINS_HARDWARE_AND_BOOT_GUARDS')
  need(argv[2].startswith(GUARD_PREFIX) or (observation_audit and not input_ack_wait and
   (label=='final-ax-request-response' or label.endswith('-request-response-identity-clock'))),
   'ONLY_FROZEN_COHORT_MAY_EMBED_ITS_IDENTITY_GUARDS')
  return original_wire(argv,label,timeout,allowed,deadline,input_ack_wait=input_ack_wait,observation_audit=observation_audit)
 need(len(argv)==4 and argv[0]=='push' and label=='push-owned-helper' and allowed==(0,)
  and deadline is None and not input_ack_wait and not observation_audit,'ONLY_ORIGINAL_HELPER_PUSH')
 state=phone.state;remote=state.get('remote')
 need(type(remote)is str and re.fullmatch(r'/data/local/tmp/hepta-vdisplay-profile-[0-9a-f]{32}',remote)
  and argv[3]==remote+'/probe.dex' and not state.get('generation') and not state.get('display_id')
  and not state.get('ui_launch_attempted') and not state.get('helper_launch_attempted')
  and not state.get('start_attempted') and not state.get('explicit_readonly_attempt'),'FRESH_OWNED_HELPER_PUSH_SCOPE')
 # All three subprocesses use one original timeout budget. No lease or retry is added.
 need(type(timeout)in(int,float) and math.isfinite(timeout) and 0<timeout<=20,'ORIGINAL_PUSH_TIMEOUT')
 started=time.monotonic();until=started+timeout
 helper=regular(Path(argv[1]),111940)
 need(pin(helper)=={'bytes':111940,'sha256':b.DEX_SHA},'ORIGINAL_QUALIFIED_HELPER_BYTES')
 def call(arguments,tag,accepted):
  remaining=until-time.monotonic();need(remaining>0,'ORIGINAL_HELPER_PUSH_BUDGET_EXPIRED')
  return original_wire(arguments,tag,remaining,accepted,until,input_ack_wait=False,observation_audit=False)
 identity=['shell','-T',GUARD_PREFIX+'exec true']
 call(identity,label+'-identity-before',(0,))
 answer=call(argv,label,allowed)
 call(identity,label+'-identity-after',(0,))
 return answer

def build_base(raw,path,policy,entry_sha):
 need(pin(raw)==BASE_PIN,'ACTUAL_BASE_SOURCE_PIN')
 b=types.ModuleType('hepta_actual032_readonly_adapter');b.__file__=str(path)
 exec(compile(raw,str(path),'exec'),b.__dict__)
 need(b.HTP316_BUILD_BINDING_SHA256==PRODUCT_BINDING_SHA and b.HTP316_PRODUCT_BINDING==PRODUCT,'ACTUAL_BASE_PRODUCT_BINDING')
 need(b.ADB==USB_ADB and b.SERIAL==SERIAL,'ORIGINAL_TRANSPORT_SELECTOR')
 b.ADB=list(WIRELESS_ADB)
 b.SCHEMA=SCHEMA;b.CONTROLLER_PROTOCOL=PROTOCOL;b.CONTROLLER_EVIDENCE_ROUTE=ROUTE
 check=lambda state:require_state(state,policy,entry_sha)
 no_start=NoBusinessStart(check)
 b.start_refusal_api=lambda:no_start
 original_explicit=b.explicit_readonly_api
 original_holder=[]
 def api():
  if not original_holder:original_holder.append(original_explicit())
  return original_holder[0]
 recovery=RecoveryAdapter(b,api,check)
 b.explicit_readonly_api=lambda:recovery
 b.readonly_ui_admission=lambda observation,state,node,args:(check(state),ui_kind(observation,state,node,args,b.focused))[1]
 b.readonly_control_subject=recovery.control_subject
 b.readonly_control_recheck=recovery.control_recheck
 b.readonly_arm_control=recovery.arm_control
 b.readonly_control_dispatch=recovery.mark_control_dispatch
 exec(compile(tap_source(raw),str(path)+'#readonly-tap-adapter','exec'),b.__dict__)
 original_phone=b.Phone
 class ReadOnlyPhone(original_phone):
  def wire(self,argv,label,timeout=20,allowed=(0,),deadline=None,*,input_ack_wait=False,observation_audit=False):
   check(self.state)
   return fixed_wire(b,self,super().wire,argv,label,timeout,allowed,deadline,input_ack_wait=input_ack_wait,observation_audit=observation_audit)
  def allow(self,command):
   check(self.state)
   if command and command[0]=='input':input_admission(self.state,command)
   return super().allow(command)
 b.Phone=ReadOnlyPhone
 b.readonly_check=check
 return b

def load_base(policy,entry_sha):
 raw=regular(BASE,1048576);return build_base(raw,BASE,policy,entry_sha)

def forbidden_args(args):
 need(args.command in ('create','capture','tap','scroll-main','scroll-apps','release'),'READONLY_COMMAND')
 need(args.start_task is False and args.owner_task_ui is False,'NO_BUSINESS_FLAGS')
 if args.command not in ('tap','scroll-main','scroll-apps'):
  need(not args.stop_task and args.inspection is None and args.text is None and args.node_id is None,'NO_INPUT_ARGS_FOR_READS')

def parser():
 p=argparse.ArgumentParser(description=__doc__)
 p.add_argument('command',choices=('create','capture','tap','scroll-main','scroll-apps','release'))
 p.add_argument('--session',type=Path,required=True);p.add_argument('--dex',type=Path)
 p.add_argument('--target-package');p.add_argument('--inspection',type=Path);p.add_argument('--frame-sha256')
 p.add_argument('--text');p.add_argument('--node-id');p.add_argument('--x',type=int);p.add_argument('--y',type=int)
 p.add_argument('--direction',choices=('forward','backward'));p.add_argument('--dialog-title');p.add_argument('--list-bounds')
 p.add_argument('--viewport-bounds');p.add_argument('--anchor-text');p.add_argument('--anchor-bounds')
 p.add_argument('--stop-task',action='store_true')
 p.set_defaults(start_task=False,owner_task_ui=False,business_seconds=90,end_x=None,end_y=None)
 return p

def create_state(b,args,policy,entry_sha):
 row=policy_row(policy,args.target_package)
 need(args.dex is not None,'CREATE_EXACT_PROBE_DEX_REQUIRED')
 text=instruction(args.target_package)
 return dict(schema=SCHEMA,session_id=uuid.uuid4().hex,**PRODUCT,controller_protocol=PROTOCOL,
  controller_evidence_route=ROUTE,controller_product_binding_sha256=b.HTP316_BUILD_BINDING_SHA256,
  readonly_entry_sha256=entry_sha,readonly_policy_pin=POLICY_PIN,readonly_original_driver_pin=BASE_PIN,
  readonly_target_policy=copy.deepcopy(row),readonly_instruction=text,
  model_inference_authorized=False,target_app_input_authorized=False,
  host_boot=Path('/proc/sys/kernel/random/boot_id').read_text().strip(),phone_boot=PHONE_BOOT,
  hardware_serial=SERIAL,wireless_endpoint=ENDPOINT,
  host_started_monotonic=time.monotonic(),remote='/data/local/tmp/hepta-vdisplay-profile-'+uuid.uuid4().hex,
  instruction=text,instruction_sha256=sha(text.encode()),target_package=args.target_package,target_user=10,
  selection_mode='general',expected_profile=PROFILE,expected_compute=COMPUTE,
  controller_entry_mode=b.MAIN_VD_MODE,hepta_ui_inputs=0,used_inspections=[],physical_change_latched=False,
  physical_observation_policy=b.PHYSICAL_OBSERVATION_POLICY,start_refusal_protocol=NO_START,
  start_attempted=False,business_start_observed=False,business_task_id=None,
  status='CREATING_FRESH_ORDINARY_UI',released=False)

def main(argv=None):
 args=parser().parse_args(argv);forbidden_args(args)
 policy=read_policy();entry_sha=sha(regular(Path(__file__),262144))
 b=load_base(policy,entry_sha);b.htp316_require_build();b.load_protocol()
 session=args.session
 need(session.is_absolute() and session.resolve()==session and session.parent==SESSION_ROOT
  and re.fullmatch('[A-Za-z0-9._-]+',session.name),'FRESH_ISOLATED_READONLY_SESSION_ROOT')
 if args.command=='create':
  policy_row(policy,args.target_package);need(args.dex is not None,'EXACT_HELPER_DEX_REQUIRED')
  session.mkdir(mode=0o700,parents=False,exist_ok=False)
 else:
  need(args.target_package is None and args.dex is None,'NO_SCOPE_REBIND_AFTER_CREATE')
  need(session.is_dir() and not session.is_symlink(),'EXISTING_OWN_READONLY_SESSION')
 out=session/('entry-'+str(time.time_ns())+'-'+args.command);out.mkdir(mode=0o700)
 result={'schema':SCHEMA+'.result','command':args.command,'passed':False,'model_inference_authorized':False,
  'business_goal_verified':False,'target_app_inputs':0,'physical_input_authorized':False,'automatic_retry':False}
 state=None;phone=None;fd=None;locked=False
 try:
  a=Path(b.LOCK).lstat();b.need(stat.S_ISREG(a.st_mode) and a.st_nlink==1 and a.st_uid==a.st_gid==1000
   and stat.S_IMODE(a.st_mode)==0o600,'canonical shared lock required')
  fd=os.open(b.LOCK,os.O_RDWR|os.O_NOFOLLOW)
  until=b.operation_lock_deadline(args,session,time.monotonic());result['operation_lock_wait']={}
  b.acquire_operation_lock(fd,a,until,result['operation_lock_wait']);locked=True
  b.operation_lock_identity(fd,a)
  need(time.monotonic()<until and (a.st_dev,a.st_ino)==(os.fstat(fd).st_dev,os.fstat(fd).st_ino),'ORIGINAL_LOCK_DEADLINE_IDENTITY')
  if args.command=='create':state=create_state(b,args,policy,entry_sha)
  else:
   raw=b.regular(session/'STATE.json');b.put(out/'STATE-LOADED.json',raw);state=closed_json(raw)
  b.readonly_check(state);b.activation_api().require_product(state);b.ordinary_main_mode(state)
  if args.command!='create':b.activation_api().bound(state,b.helper_api)
  b.put(out/'STATE-BEFORE.json',b.encoded(state))
  phone=b.Phone(out,fd,state);result['installed_current']=phone.installed()
  if args.command=='create':result.update(b.create(phone,state,out,session,args.dex))
  elif args.command=='capture':
   before=b.physical(phone,out,'before-capture');b.bind_task(before['tasks'],state)
   review=out/'review';review.mkdir(mode=0o700);result['inspection']=b.inspect(phone,state,review)
   after=b.physical(phone,out,'after-capture');b.bind_task(after['tasks'],state)
   observed=b.app_observation(phone,out,'after-capture');result['app_observation']=observed
   result['readonly']=b.reconcile_business(observed,state,validate_runtime=False)
  elif args.command=='tap':
   need(args.inspection and args.frame_sha256 and args.text,'REVIEWED_INSPECTION_FRAME_TEXT_REQUIRED')
   result.update(b.tap(phone,state,out,session,args))
  elif args.command=='scroll-apps':
   need(not state.get('explicit_readonly_attempt'),'NO_SCROLL_AFTER_ORIGINAL_REQUEST')
   b.require_apps_scroll_arguments(args);result.update(b.scroll_apps(phone,state,out,session,args))
  elif args.command=='scroll-main':
   need(not state.get('explicit_readonly_attempt'),'NO_SCROLL_AFTER_ORIGINAL_REQUEST')
   need(args.inspection and args.frame_sha256 and args.viewport_bounds and args.direction
    and args.anchor_text and args.anchor_bounds,'EXACT_MAIN_SCROLL_REVIEW')
   result.update(b.scroll_main(phone,state,out,session,args))
  else:
   observed=b.app_observation(phone,out,'release-admission');b.require_idle(observed)
   result.update(b.release(phone,state,out,session))
  b.readonly_check(state);phone.installed();result['passed']=True
 except BaseException as error:
  result.update(error=type(error).__name__+': '+str(error),traceback=traceback.format_exc())
 finally:
  try:
   if locked and state is not None:
    b.persist(session,state);b.put(out/'STATE-AFTER.json',b.encoded(state));result['state']=b.reference(out/'STATE-AFTER.json')
  finally:
   if fd is not None:
    if locked:fcntl.flock(fd,fcntl.LOCK_UN)
    os.close(fd)
  result['operation_lock_acquired']=locked
  if phone is not None:result['observation_transport_diagnostics']={
   'wire_cohorts':getattr(phone,'_observation_wire_diagnostics',[]),
   'policy_admissions':getattr(phone,'_policy_admission_diagnostics',[]),'diagnostics_grant_authority':False}
  b.put(out/'RESULT.json',b.encoded(result));print(json.dumps(result,ensure_ascii=False))
 return 0 if result['passed'] else 1

# RecoveryAdapter is defined below; imports perform no phone or subprocess action.

RECOVERY_OBSERVATION='hepta.explicit-readonly032.recovery-observation.v1'
RECOVERY_FILES={'original-journal.json':196608,'RESULT.json':65536,'before-retire.json':65536,
 'absence-proof.json':8388608,'checker-output.txt':8388608,'cleanup-attempt.json':196608}

def exact_keys(value,names):
 need(type(value) is dict and set(value)==set(names.split()),'EXACT_PROOF_FIELDS')

def integer(value,minimum=0,maximum=9223372036854775807):
 need(type(value) is int and minimum<=value<=maximum,'INTEGER_BOUND');return value

def validate_recovery(proof,receipt,before_receipt,checker_bytes,journal,journal_sha,request,state,now):
 """Bind the exact App-published recovery, never rewrite the failed normal close.

The pinned App's ExplicitReadOnlyContract is the complete raw live/recents
parser on both producer and retirement sides. This consumer checks its private
original receipt, clocks, process/display/task evidence and installed identity;
it additionally requires two fresh independent HOST censuses before release.
"""
 selected=proof.get('schema')=='hepta.explicit-readonly-selected-unassigned-absence.v1'
 schema='hepta.explicit-readonly-selected-unassigned-absence.v1' if selected else 'hepta.explicit-readonly-current-absence.v2'
 expected='schema request_id task_id generation owner_uid journal_sha256 target_sha256 scope_sha256 current_boot_count request_started_elapsed_ms finished_elapsed_ms deadline_elapsed_ms before after current_controller physical_device_identity_unchanged historical_cleanup_rewritten automatic_resume grants_action_authority cleanup_known '
 expected+=('current_owned_absence_verified preserved_selected_history_verified' if selected else 'current_absence_verified')
 exact_keys(proof,expected)
 need(proof['schema']==schema and re.fullmatch(UUID,request) and proof['request_id']==request,'RECOVERY_REQUEST_DOMAIN')
 for key in ('task_id','generation','owner_uid','target_sha256','scope_sha256'):
  need(type(proof[key]) is type(journal[key]) and proof[key]==journal[key],'RECOVERY_ORIGINAL_OWNER_'+key)
 need(proof['journal_sha256']==journal_sha and journal['owner_uid']==10481,'RECOVERY_ORIGINAL_BYTES')
 began=integer(proof['request_started_elapsed_ms']);end=integer(proof['finished_elapsed_ms']);deadline=integer(proof['deadline_elapsed_ms'])
 need(began<=end<=now and end<deadline==began+12000,'RECOVERY_ORIGINAL_12_SECOND_WINDOW')
 need(integer(proof['current_boot_count'])==journal['boot_count']==state['explicit_readonly_attempt']['boot_count']
  and began>journal['expires_elapsed_ms']+2000,'RECOVERY_SAME_BOOT_AFTER_ORIGINAL_EXPIRY')
 true_keys=('cleanup_known','physical_device_identity_unchanged')+(
  ('current_owned_absence_verified','preserved_selected_history_verified') if selected else ('current_absence_verified',))
 need(all(proof[k] is True for k in true_keys) and all(proof[k] is False for k in
  ('historical_cleanup_rewritten','automatic_resume','grants_action_authority')),'RECOVERY_AUTHORITY_FLAGS')
 controller=proof['current_controller']
 need(type(controller) is dict and controller.get('schema')=='hepta.recovery-controller-installation.v1'
  and controller.get('package')==PKG and type(controller.get('uid')) is int and controller['uid']==10481
  and type(controller.get('user_id')) is int and controller['user_id']==0
  and controller.get('source_sha256')==PRODUCT['apk_sha256']
  and type(controller.get('version_code')) is int and controller['version_code']==568766032,'RECOVERY_CURRENT_SIGNED032')
 samples=[]
 for name in ('before','after'):
  sample=proof[name];need(type(sample) is dict,'RECOVERY_SAMPLE')
  need(set(sample) in (set('started_elapsed_ms finished_elapsed_ms processes displays physical live recents'.split()),
    set('started_elapsed_ms finished_elapsed_ms processes displays physical live recents declared_members_absence'.split())),
    'RECOVERY_SAMPLE_FIELDS')
  a=integer(sample['started_elapsed_ms']);z=integer(sample['finished_elapsed_ms']);need(began<=a<=z<=end,'RECOVERY_SAMPLE_CLOCK')
  process=sample['processes'];display=sample['displays'];live=sample['live'];recent=sample['recents']
  need(all(type(x) is dict for x in (process,display,live,recent)),'COMPLETE_RECOVERY_SUBPROOFS')
  need(process.get('complete') is True and process.get('old_creator_absent') is True
   and a<=integer(process.get('started_elapsed_ms'))<=integer(process.get('finished_elapsed_ms'))<=z
   and integer(process.get('self_pid'),1)>0 and integer(process.get('self_start_ticks'),1)>0
   and 1<=integer(process.get('inspected_count'),1)<=integer(process.get('process_count'),1,65536)
   and type(process.get('inventory_sha256')) is str and re.fullmatch(HASH,process['inventory_sha256']),
   'RECOVERY_PROCESS_COMPLETE')
  exact_keys(display,'complete include_disabled count exact_name_absent recorded_id_absent snapshot_sha256')
  need(all(display[k] is True for k in ('complete','include_disabled','exact_name_absent','recorded_id_absent'))
   and 2<=integer(display['count'])<=256 and re.fullmatch(HASH,str(display['snapshot_sha256'])),'RECOVERY_DISPLAY_ABSENT')
  exact_keys(sample['physical'],'0 1');need(all(type(x) is str and re.fullmatch(HASH,x) for x in sample['physical'].values()),'RECOVERY_PHYSICAL_IDENTITIES')
  exact_keys(live,'complete root_count leaf_count snapshot_sha256 target_user_id target_task_ids all_task_ids recorded_display_empty')
  need(live['complete'] is True and live['recorded_display_empty'] is True and type(live['target_user_id']) is int
   and live['target_user_id']==10 and live['target_task_ids']==[]
   and 0<=integer(live['root_count'])<=256 and 0<=integer(live['leaf_count'])<=2048
   and re.fullmatch(HASH,str(live['snapshot_sha256'])),'RECOVERY_LIVE_TARGET_ABSENCE')
  ids=live['all_task_ids'];need(type(ids) is list and len(ids)<=2304 and all(type(v) is int and v>0 for v in ids)
   and ids==sorted(set(ids)),'RECOVERY_COMPLETE_LIVE_MEMBERSHIP')
  need(recent.get('target_absent') is (False if selected else True),'RECOVERY_HISTORY_SCOPE')
  samples.append(sample)
 first,last=samples
 need(first['finished_elapsed_ms']<=last['started_elapsed_ms'] and first['physical']==last['physical'],'RECOVERY_ORDERED_PHYSICAL_BRACKET')
 need(first['processes']['finished_elapsed_ms']<=last['processes']['started_elapsed_ms']
  and first['processes']['self_pid']==last['processes']['self_pid']
  and first['processes']['self_start_ticks']==last['processes']['self_start_ticks'],'RECOVERY_SAME_CHECKER_PROCESS')
 names='schema request_id journal_sha256 exit_observed exit_code stdout_eof stdout_overflow stdout_read_failed stdout_sha256 current_absence_verified journal_retired'
 exact_keys(receipt,names);exact_keys(before_receipt,names)
 need(receipt['schema']=='hepta.explicit-readonly-checker-client.v2' and receipt['request_id']==request
  and receipt['journal_sha256']==journal_sha and receipt['exit_observed'] is True
  and type(receipt['exit_code']) is int and receipt['exit_code']==0 and receipt['stdout_eof'] is True
  and receipt['stdout_overflow'] is False and receipt['stdout_read_failed'] is False
  and receipt['stdout_sha256']==sha(checker_bytes) and receipt['current_absence_verified'] is True
  and receipt['journal_retired'] is True,'RECOVERY_ACTUAL_CHECKER_AND_RETIREMENT')
 need(before_receipt==dict(receipt,journal_retired=False),'RECOVERY_ORDERED_TERMINAL_PUBLICATION')
 need(type(checker_bytes) is bytes and checker_bytes.endswith(b'\n') and closed_json(checker_bytes)==proof,
  'RECOVERY_CHECKER_ORIGINAL_PROOF_BYTES')
 return {'original_recovery_verified':True,'normal_close_failure_rewritten':False,'selected_history_preserved':selected,
  'full_raw_history_validation_source':'pinned actual032 App producer and retirement consumer',
  'host_target_input_authority':False,'model_success_claimed':False}

class RecoveryAdapter:
 def __init__(self,b,original,check):self.b=b;self.original=original;self.check=check
 def __getattr__(self,name):return getattr(self.original(),name)

 def selection_review(self,selection,state):
  def component(value):
   need(type(value) is str and value.count('/')==1,'REVIEWED_LAUNCH_COMPONENT')
   package,name=value.split('/');return package+'/'+(package+name if name.startswith('.') else name)
  allowed={component(v) for v in state['readonly_target_policy']['launcher_components']}
  need(selection.get('package')==state['target_package'] and selection.get('user_id')==10
   and component(selection.get('component')) in allowed,'CURRENT_INSTALLATION_HAS_REVIEWED_LAUNCH_COMPONENT')

 def prepare(self,phone,state,out,label,api):
  self.check(state);value=self.original().prepare(phone,state,out,label,api)
  self.selection_review(value['selection'],state);return value

 def recheck(self,phone,state,out,prepared,api):
  self.check(state);self.selection_review(prepared['selection'],state)
  value=self.original().recheck(phone,state,out,prepared,api)
  self.selection_review(value['selection'],state);return value

 def list_recoveries(self,phone,directory,task):
  need(type(task) is str and re.fullmatch(TASK,task),'SAME_TASK_RECOVERY_LIST')
  base=self.original().TASK_ROOT+'/'+task;q=shlex.quote(base)
  script=('set -eu; [ "$(id -u)" = 10481 ] || exit 41; '
   '[ -d files ] && [ ! -L files ] && [ "$(stat -c %u files)" = 10481 ] || exit 41; '
   '[ -d files/explicit-readonly-v2 ] && [ ! -L files/explicit-readonly-v2 ] '
   '&& [ "$(stat -c %u files/explicit-readonly-v2)" = 10481 ] || exit 41; '
   '[ -d '+q+' ] && [ ! -L '+q+' ] && [ "$(stat -c %u '+q+')" = 10481 ] || exit 41; '
   'before=$(stat -c "%d:%i:%u:%f" '+q+'); printf "RRL1\\n%s\\n" "$before"; n=0; '
   'for entry in '+q+'/recovery-*; do [ -e "$entry" ] || [ -L "$entry" ] || continue; '
   'n=$((n+1)); [ "$n" -le 16 ] || exit 42; [ -d "$entry" ] && [ ! -L "$entry" ] '
   '&& [ "$(stat -c %u "$entry")" = 10481 ] || exit 41; printf "%s\\n" "$entry"; done; '
   'after=$(stat -c "%d:%i:%u:%f" '+q+'); [ "$before" = "$after" ] || exit 43; printf "RRL2\\n%s\\n" "$after"')
  phone.scripts.add(script);_,raw=phone.command(['run-as',PKG,'sh','-c',script],'readonly-recovery-names')
  need(len(raw)<=16384 and raw.endswith(b'\n'),'BOUNDED_RECOVERY_NAMES')
  lines=raw.decode('ascii').splitlines();need(len(lines)>=4 and lines[0]=='RRL1' and lines[-2]=='RRL2'
   and lines[1]==lines[-1],'STABLE_RECOVERY_PARENT')
  parts=lines[1].split(':');need(len(parts)==4 and all(re.fullmatch(r'[0-9]+',x) for x in parts[:3])
   and re.fullmatch(r'[0-9a-fA-F]+',parts[3]) and int(parts[2])==10481 and stat.S_ISDIR(int(parts[3],16)),
   'RECOVERY_PARENT_OWNER_MODE')
  ids=[]
  for path in lines[2:-2]:
   match=re.fullmatch(re.escape(base+'/recovery-')+'('+UUID+')',path);need(match is not None,'EXACT_RECOVERY_CHILD')
   ids.append(match.group(1))
  need(len(ids)<=16 and len(ids)==len(set(ids)),'DISTINCT_BOUNDED_RECOVERIES')
  dest=directory/'recovery-names.txt';self.b.put(dest,raw)
  return sorted(ids),self.b.reference(dest)

 def recovery_file(self,phone,directory,task,request,name):
  need(re.fullmatch(TASK,task) and re.fullmatch(UUID,request) and name in RECOVERY_FILES,'FIXED_RECOVERY_READ')
  path=self.original().TASK_ROOT+'/'+task+'/recovery-'+request+'/'+name
  script=self.original().private_script(path,RECOVERY_FILES[name],False);phone.scripts.add(script)
  code,raw=phone.command(['run-as',PKG,'sh','-c',script],'readonly-recovery-'+name.replace('.','-'),allowed=(0,40))
  meta={'relative_path':path,'exit_code':code,'grants_action_authority':False}
  if code==40:
   need(raw==b'','EXACT_RECOVERY_ABSENCE');meta['missing']=True;return None,meta
  body,info=self.original().parse_private(raw,RECOVERY_FILES[name],False)
  dest=directory/name;self.b.put(dest,body);meta.update(file=self.b.reference(dest),stat=info)
  return body,meta

 def control_subject(self,phone,state,observation,out,label,action):
  self.check(state);a=self.original();intent=a.require_intent(state)
  need(action in ('stop','recover') and type(intent.get('bound')) is dict,'BOUND_ORIGINAL_CONTROL_TASK')
  need(action not in state.get('readonly_controls',{}),'CONTROL_IS_SINGLE_USE_NO_RETRY')
  need(set(observation.get('markers',{}))<= {'explicit_readonly_v2'},'NO_FOREIGN_LEASE_OR_TASK_FOR_CONTROL')
  need(observation.get('explicit_readonly',{}).get('cleanup_known') is not True,'NO_CONTROL_AFTER_VERIFIED_EXIT')
  directory=out/('readonly-control-'+label);directory.mkdir(mode=0o700)
  raw,meta=a.read_private(phone,a.JOURNAL,directory,'active-original.json',self.b.explicit_readonly_context())
  clock=a.device_clock(phone,directory,'control',self.b.explicit_readonly_context())
  need(clock['boot_count']==intent['boot_count'],'CONTROL_BOOT_CHANGED')
  journal=a.lease(raw,intent,clock['elapsed_ms']);bound=intent['bound']
  need(all(journal[k]==bound[k] for k in ('task_id','generation','scope_sha256','retained_nonce_sha256',
   'created_elapsed_ms','expires_elapsed_ms','display_id')),'ORIGINAL_CONTROL_LEASE_BINDING')
  terminal_raw,terminal_meta=a.read_private(phone,a.TASK_ROOT+'/'+journal['task_id']+'/RESULT.json',directory,
   'original-terminal.json',self.b.explicit_readonly_context(),optional=True,task_id=journal['task_id'])
  terminal=a.strict_json(terminal_raw) if terminal_raw is not None else None
  if terminal is not None:
   a.keys(terminal,a.TERMINAL_KEYS)
   need(terminal.get('schema')=='hepta.explicit-readonly-terminal.v2' and all(terminal.get(k)==journal[k]for k in
    ('task_id','generation','target_sha256','scope_sha256')) and terminal.get('model_inference_performed') is False
    and terminal.get('business_goal_verified') is False and type(terminal.get('physical_input_count')) is int
    and terminal['physical_input_count']==0,'ORIGINAL_READONLY_TERMINAL')
  if action=='stop':
   need(journal['state'] in ('RESERVED','STARTING','ACTIVE') and terminal is None,'STOP_ONLY_ORIGINAL_ACTIVE_RUN')
  else:
   need(journal['state'] in ('CLOSING','CLEANUP_UNKNOWN','RELEASED') and terminal is not None
    and terminal.get('cleanup_known') is False and clock['elapsed_ms']>journal['expires_elapsed_ms']+2000,
    'RECOVERY_ONLY_ORIGINAL_TERMINAL_AFTER_EXPIRY')
  recoveries,names_ref=self.list_recoveries(phone,directory,journal['task_id'])
  need(not recoveries,'NO_UNOWNED_PRIOR_RECOVERY_ATTEMPT')
  subject={'schema':'hepta.explicit-readonly032.control-subject.v1','action':action,
   'once_id':intent['once_id'],'task_id':journal['task_id'],'generation':journal['generation'],
   'scope_sha256':journal['scope_sha256'],'target_sha256':journal['target_sha256'],
   'journal_sha256':sha(raw),'journal_ref':meta['file'],'expires_elapsed_ms':journal['expires_elapsed_ms'],
   'boot_count':journal['boot_count'],'display_id':journal['display_id'],'terminal_ref':terminal_meta.get('file'),
   'baseline_recoveries':recoveries,'baseline_recoveries_ref':names_ref,'observed_elapsed_ms':clock['elapsed_ms'],
   'business_resume_authorized':False,'automatic_retry':False}
  self.b.put(directory/'SUBJECT.json',self.b.encoded(subject));return subject

 @staticmethod
 def control_recheck(before,after):
  fields=('action','once_id','task_id','generation','scope_sha256','target_sha256','journal_sha256',
   'expires_elapsed_ms','boot_count','display_id','baseline_recoveries')
  need(all(before.get(k)==after.get(k) for k in fields),'CONTROL_SUBJECT_CHANGED_BEFORE_INPUT')
  need(after['observed_elapsed_ms']>=before['observed_elapsed_ms'],'CONTROL_CLOCK_REVERSED')
  need((before.get('terminal_ref') or {}).get('sha256')==(after.get('terminal_ref') or {}).get('sha256'),
   'CONTROL_ORIGINAL_TERMINAL_CHANGED')

 @staticmethod
 def arm_control(state,subject,inspection):
  action=subject['action'];controls=state.setdefault('readonly_controls',{})
  need(action not in controls and inspection==state.get('last_input',{}).get('inspection')
   and inspection['sha256'] in state['used_inspections'] and state['latest_inspection'] is None
   and state['last_input'].get('readonly_ui_kind')==action,'CONTROL_ORIGINAL_CONSUMED_INSPECTION')
  controls[action]=dict(subject,inspection=copy.deepcopy(inspection),dispatch_attempted=False,
   dispatch_outcome='NOT_DISPATCHED',original_subject_is_not_cleanup_proof=True)

 @staticmethod
 def mark_control_dispatch(state,action):
  value=state.get('readonly_controls',{}).get(action)
  need(type(value) is dict and value.get('dispatch_attempted') is False,'NO_REPLAY_CONTROL_DISPATCH')
  value['dispatch_attempted']=True;value['dispatch_outcome']='UNKNOWN_UNTIL_COMMAND_COMPLETES'

 def collect(self,phone,state,out,label,api):
  status=self.original().collect(phone,state,out,label,api)
  if not state.get('explicit_readonly_attempt') or status.get('cleanup_known') is True:return status
  control=state.get('readonly_controls',{}).get('recover')
  if not control or control.get('dispatch_attempted') is not True:return status
  directory=out/(label+'-explicit-recovery032');directory.mkdir(mode=0o700)
  result={'schema':RECOVERY_OBSERVATION,'phase':'AWAITING_ORIGINAL_RECOVERY','once_id':control['once_id'],
   'task_id':control['task_id'],'start_observed':True,'cleanup_known':False,'original_cleanup_verified':False,
   'original_recovery_verified':False,'current_absence_verified':False,'readonly_check_passed':False,
   'business_goal_verified':False,'model_inference_performed':False,'host_target_app_inputs':0,
   'grants_action_authority':False,'outer_release_is_inner_proof':False,'normal_close_failure_rewritten':False,
   'automatic_retry':False,'original_normal_observation':status.get('observation_ref'),'files':{}}
  try:
   self.check(state);a=self.original();intent=a.require_intent(state)
   need(control['once_id']==intent['once_id'] and control['task_id']==intent['bound']['task_id'],'RECOVERY_CONTROL_OWNER')
   ids,names_ref=self.list_recoveries(phone,directory,control['task_id']);result['recovery_names']=names_ref
   new=sorted(set(ids)-set(control['baseline_recoveries']))
   need(set(control['baseline_recoveries']).issubset(ids) and len(new)<=1,'ONE_ORIGINAL_RECOVERY_DIRECTORY')
   if new:
    request=new[0];files={}
    for name in RECOVERY_FILES:
     body,meta=self.recovery_file(phone,directory,control['task_id'],request,name);result['files'][name]=meta
     if body is not None:files[name]=body
    if all(n in files for n in ('original-journal.json','RESULT.json','before-retire.json','absence-proof.json','checker-output.txt')):
     now=a.device_clock(phone,directory,'recovery-after',api);need(now['boot_count']==intent['boot_count'],'RECOVERY_READ_BOOT')
     journal=a.lease(files['original-journal.json'],intent,now['elapsed_ms'])
     need(sha(files['original-journal.json'])==control['journal_sha256'] and all(journal[k]==control[k] for k in
      ('task_id','generation','scope_sha256','target_sha256','expires_elapsed_ms','boot_count','display_id')),'ORIGINAL_RECOVERY_JOURNAL')
     proof=closed_json(files['absence-proof.json']);receipt=closed_json(files['RESULT.json']);before=closed_json(files['before-retire.json'])
     validated=validate_recovery(proof,receipt,before,files['checker-output.txt'],journal,control['journal_sha256'],request,state,now['elapsed_ms'])
     # The old terminal remains a failure, bound to exactly the bytes reviewed
     # before the ordinary recovery button. Never substitute the new receipt.
     terminal_raw,terminal_meta=a.read_private(phone,a.TASK_ROOT+'/'+control['task_id']+'/RESULT.json',directory,
      'original-failed-terminal.json',api,task_id=control['task_id'])
     need(sha(terminal_raw)==control['terminal_ref']['sha256'],'FAILED_NORMAL_TERMINAL_UNCHANGED')
     terminal=a.strict_json(terminal_raw);result['original_failure']=terminal.get('error')
     active,active_meta=a.read_private(phone,a.JOURNAL,directory,'active-after-recovery.json',api,optional=True)
     need(active is None,'RECOVERY_JOURNAL_NOT_RETIRED');result['active_absence']=active_meta
     view=None
     if terminal.get('initial_view_captured') is True:
      view_raw,view_meta=a.read_private(phone,a.TASK_ROOT+'/'+control['task_id']+'/initial-view.json',directory,
       'initial-view.json',api,task_id=control['task_id'])
      png,png_meta=a.read_private(phone,a.TASK_ROOT+'/'+control['task_id']+'/initial-view.png',directory,
       'initial-view.png',api,task_id=control['task_id'])
      view=a.initial_view(view_raw,png,journal,intent['selection'])
      need(view['ax_complete']==terminal['ax_complete'],'ORIGINAL_CAPTURE_TERMINAL_MATCH')
      result['files']['initial-view.json']=view_meta;result['files']['initial-view.png']=png_meta
     owned=set()
     last=journal.get('last_response') or {}
     for obj in (last.get('public_task_location') or {},last.get('public_profile_recent_history') or {}):
      for key in ('observed_owned_task_ids','owned_task_ids'):
       values=obj.get(key,[]);need(type(values) is list and all(type(v) is int and v>0 for v in values),'ORIGINAL_OWNED_ID_LIST')
       owned.update(values)
     for row in (last.get('profile_cleanup') or {}).get('owned_tasks',[]):
      need(type(row) is dict,'ORIGINAL_OWNED_TASK_RECORD')
      for key in ('task_id','parent_task_id'):
       if key in row:owned.add(integer(row[key],1))
     original={'journal':journal,'owned_task_ids':sorted(owned)}
     absence=a.current_absence(phone,state,directory,original,api)
     self.b.put(directory/'CURRENT-ABSENCE.json',self.b.encoded(absence))
     self.b.put(directory/'RECOVERY-VALIDATION.json',self.b.encoded(validated))
     result.update(phase='ORIGINAL_RECOVERY_AND_CURRENT_ABSENCE_VERIFIED',cleanup_known=True,
      original_recovery_verified=True,current_absence_verified=True,recovery_request_id=request,
      recovery_validation=self.b.reference(directory/'RECOVERY-VALIDATION.json'),
      current_absence=self.b.reference(directory/'CURRENT-ABSENCE.json'),initial_view_captured=view is not None,
      ax_complete=view is not None and view['ax_complete'],readonly_check_passed=view is not None and view['ax_complete'],
      normal_close_succeeded=False,recovery_cleanup_verified=True,physical_input_count=0,
      captured_initial_view_after_recovery_reclassified_as_business_success=False)
  except Exception as error:
   result.update(phase='RECOVERY_EVIDENCE_INCOMPLETE_OR_REFUSED',error=type(error).__name__+': '+str(error),cleanup_known=False)
  self.b.put(directory/'OBSERVATION.json',self.b.encoded(result));result['observation_ref']=self.b.reference(directory/'OBSERVATION.json')
  state['explicit_readonly_last_observation']=result;return result

 def reconcile(self,observation,state):
  value=observation.get('explicit_readonly')
  if not (type(value) is dict and value.get('schema')==RECOVERY_OBSERVATION):return self.original().reconcile(observation,state)
  intent=self.original().require_intent(state)
  need(value.get('once_id')==intent['once_id'] and value.get('task_id')==intent['bound']['task_id']
   and value.get('business_goal_verified') is False and value.get('grants_action_authority') is False
   and value.get('outer_release_is_inner_proof') is False and value.get('normal_close_failure_rewritten') is False,'RECOVERY_RECONCILE_DOMAIN')
  return value

 def require_release(self,observation,state):
  value=observation.get('explicit_readonly')
  if not (type(value) is dict and value.get('schema')==RECOVERY_OBSERVATION):return self.original().require_release(observation,state)
  value=self.reconcile(observation,state)
  need(value.get('start_observed') is True and value.get('cleanup_known') is True
   and value.get('original_recovery_verified') is True and value.get('current_absence_verified') is True
   and value.get('recovery_cleanup_verified') is True,'RELEASE_REQUIRES_ORIGINAL_RECOVERY_AND_FRESH_ABSENCE')

if __name__=='__main__':raise SystemExit(main())
