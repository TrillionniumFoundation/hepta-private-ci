#!/usr/bin/env python3
"""Serial HOST scheduler for the frozen032 Hepta initial-view controller.

All device operations are original controller CLI calls. This module has no
ADB transport and no target-app input. A halted batch is never resumed.
"""
from pathlib import Path
import argparse,hashlib,json,os,re,stat,subprocess,sys,time,types,uuid

HERE=Path(__file__).resolve().parent
CONTROLLER={'path':'/home/qq/hepta-razr-d1b5e200-controller032-readonly-r1/source-r2/readonly_controller032.py',
 'bytes':48547,'sha256':'ca580fd76e7dbb996833292fb8793bb24a8ce35febc64ea08e7371dda612e61f'}
POLICY={'path':str(Path(CONTROLLER['path']).parent/'APP-LAUNCH-POLICY.json'),
 'bytes':53449,'sha256':'1a5b597df66e7523604ecda75137931d3b0efbce7f35fdd0a715228bf67cd4e0'}
NPU_LATCH=Path('/home/qq/hepta-razr-d1b5e200-npu-groups-r1/INSTRUMENTATION-UNKNOWN-CLEANUP.json')
PYTHON='/usr/bin/python3'
NORMAL_PHASE='ORIGINAL_INNER_CLEANUP_AND_CURRENT_ABSENCE_VERIFIED'
RECOVERY_PHASE='ORIGINAL_RECOVERY_AND_CURRENT_ABSENCE_VERIFIED'
PENDING_PHASES={'AWAITING_ORIGINAL_TASK','AWAITING_ORIGINAL_TASK_NO_RETRY','AWAITING_ORIGINAL_TERMINAL'}
MAX_CATALOGUE_SCROLLS=24
MAX_POST_OPEN_CAPTURES=8
SCHEMA='hepta.readonly032.serial-initial-view-batch.v1'

class Halt(RuntimeError):
 def __init__(self,reason,**details):super().__init__(reason);self.reason=reason;self.details=details
def need(ok,reason,**details):
 if not ok:raise Halt(reason,**details)
def encoded(value):return(json.dumps(value,ensure_ascii=False,sort_keys=True,indent=2,allow_nan=False)+'\n').encode()
def sha(raw):return hashlib.sha256(raw).hexdigest()
def absent(path):
 try:Path(path).lstat()
 except FileNotFoundError:return True
 return False
def raw_file(path,limit=8388608):
 path=Path(path);before=path.lstat()
 need(path.is_absolute()and path.resolve()==path and stat.S_ISREG(before.st_mode)and before.st_nlink==1
  and 0<before.st_size<=limit,'CANONICAL_BOUNDED_FILE_REQUIRED',path=str(path))
 raw=path.read_bytes();after=path.lstat()
 need(all(getattr(before,k)==getattr(after,k)for k in('st_dev','st_ino','st_size','st_mtime_ns','st_ctime_ns'))
  and len(raw)==before.st_size,'FILE_CHANGED',path=str(path));return raw
def ref(path):
 raw=raw_file(path);return{'path':str(path),'bytes':len(raw),'sha256':sha(raw)}
def checked(reference):
 need(type(reference)is dict and set(reference)=={'path','bytes','sha256'},'EXACT_FILE_REFERENCE_REQUIRED')
 raw=raw_file(reference['path'])
 need(len(raw)==reference['bytes']and sha(raw)==reference['sha256'],'REFERENCED_FILE_CHANGED',reference=reference);return raw
def decode(raw):
 def pairs(rows):
  obj={}
  for k,v in rows:need(k not in obj,'DUPLICATE_JSON_KEY');obj[k]=v
  return obj
 obj=json.loads(raw.decode('utf-8','strict'),object_pairs_hook=pairs,
  parse_constant=lambda _:(_ for _ in()).throw(Halt('NONFINITE_JSON')))
 need(type(obj)is dict,'JSON_OBJECT_REQUIRED');return obj
def put(path,value):
 with Path(path).open('xb')as stream:stream.write(encoded(value));stream.flush();os.fsync(stream.fileno())
def load_frozen():
 raw=checked(CONTROLLER);checked(POLICY)
 c=types.ModuleType('hepta_readonly032_batch_frozen');c.__file__=CONTROLLER['path']
 exec(compile(raw,c.__file__,'exec'),c.__dict__)
 policy=c.read_policy();b=c.load_base(policy,CONTROLLER['sha256']);b.load_protocol()
 return c,b,policy
def unknown_dispatch(state):
 last=state.get('last_input')or{}
 if last.get('dispatch_outcome')=='UNKNOWN_UNTIL_COMMAND_COMPLETES':return 'last_input'
 intent=state.get('explicit_readonly_attempt')or{}
 if intent.get('dispatch_attempted')is True and intent.get('dispatch_outcome')!='INPUT_COMMAND_RETURNED_ZERO':return 'Open'
 for action,control in state.get('readonly_controls',{}).items():
  if control.get('dispatch_attempted')is True and control.get('dispatch_outcome')!='INPUT_COMMAND_RETURNED_ZERO':return action
 return None
def original_terminal(status):
 meta=status.get('files',{}).get('RESULT.json',{})
 if not meta.get('file'):return None,None
 value=decode(checked(meta['file']))
 need(value.get('schema')=='hepta.explicit-readonly-terminal.v2'
  and type(value.get('cleanup_known'))is bool,'ORIGINAL_TERMINAL_MALFORMED',terminal=meta['file'])
 return value,meta['file']
def classify_original(state,status):
 """A real failed terminal wins even if collection still says AWAITING."""
 need(type(status)is dict and status.get('schema')in(
  'hepta.ordinary-explicit-readonly-consumer.v1.observation',
  'hepta.explicit-readonly032.recovery-observation.v1'),'ORIGINAL_READONLY_OBSERVATION_MISSING')
 intent=state.get('explicit_readonly_attempt')or{}
 need(type(intent.get('once_id'))is str and re.fullmatch('[0-9a-f]{64}',intent['once_id']),
  'ORIGINAL_ONCE_REQUIRED')
 terminal,terminal_ref=original_terminal(status)
 if terminal is not None:
  bound=intent.get('bound')or{}
  need(all(terminal.get(k)==bound.get(k)for k in('task_id','generation','scope_sha256'))
   and terminal.get('target_sha256')==(intent.get('selection')or{}).get('target_sha256'),
   'ORIGINAL_TERMINAL_IDENTITY',terminal=terminal_ref)
  need(terminal['cleanup_known']is True,'ORIGINAL_TERMINAL_CLEANUP_UNKNOWN',
   original_terminal=terminal_ref,original_error=terminal.get('error'),phase=status.get('phase'))
 need(status.get('once_id')==intent.get('once_id')and status.get('business_goal_verified')is False
  and status.get('grants_action_authority')is False and status.get('outer_release_is_inner_proof')is False,
  'ORIGINAL_OBSERVATION_IDENTITY_OR_AUTHORITY')
 need(unknown_dispatch(state)is None,'DISPATCH_UNKNOWN',source=unknown_dispatch(state))
 if status.get('cleanup_known')is True:
  phase=status.get('phase')
  need(phase in(NORMAL_PHASE,RECOVERY_PHASE)and status.get('current_absence_verified')is True
   and status.get('start_observed')is True,'INNER_RELEASE_PROOF_INCOMPLETE')
  need(status.get('original_cleanup_verified')is True if phase==NORMAL_PHASE else
   status.get('original_recovery_verified')is True and status.get('recovery_cleanup_verified')is True,
   'ORIGINAL_INNER_PROOF_REQUIRED')
  bound=intent.get('bound')or{}
  need(status.get('task_id')==bound.get('task_id')and type(bound.get('task_id'))is str,'ORIGINAL_TASK_BINDING')
  absence=decode(checked(status['current_absence']))
  need(absence.get('current_absence_verified')is True and len(absence.get('samples',[]))==2,
   'ORIGINAL_CURRENT_ABSENCE_REQUIRED')
  return 'CLOSED'
 need(status.get('phase')in PENDING_PHASES and not status.get('error'),'CLEANUP_OR_EVIDENCE_UNKNOWN',
  phase=status.get('phase'),original_error=status.get('error'))
 return 'PENDING'

def bounds(value):
 match=re.fullmatch(r'(-?\d+) (-?\d+) (-?\d+) (-?\d+)',str(value))
 need(match is not None,'REAL_AX_BOUNDS_REQUIRED');a,b,c,d=map(int,match.groups())
 need(0<=a<c<=720 and 0<=b<d<=1280 and c-a>=3 and d-b>=3,'OWNED_BOUNDS_REQUIRED')
 return a,b,c,d
def unique_button(nodes,predicate):
 rows=[n for n in nodes if predicate(n.get('text'))and n.get('visible')is True
  and n.get('enabled')is True and(n.get('clickable')is True or n.get('checkable')is True)]
 need(len(rows)<=1,'AMBIGUOUS_CURRENT_HEPTA_CONTROL')
 if not rows:return None
 need(rows[0].get('package')=='org.trillionnium.hepta.local','FOREIGN_CONTROL_PACKAGE')
 bounds(rows[0].get('bounds'));return rows[0]
def target_row(nodes,package):
 suffix=' · 工作资料 10\n'+package
 return unique_button(nodes,lambda text:type(text)is str and text.endswith(suffix)
  and text.count('\n')==1 and 0<len(text[:-len(suffix)])<=200)
def row_projection(nodes):
 return [(n.get('text'),n.get('bounds'))for n in nodes if n.get('visible')is True
  and type(n.get('text'))is str and'\n'in n['text']]

class Driver:
 def __init__(self,c,b,policy,out):
  self.c=c;self.b=b;self.policy=policy;self.out=out;self.steps=[];self.last_state={};self.sequence=0
 def call(self,session,package,command,extra=()):
  need(command in('create','capture','tap','scroll-apps','release'),'ONLY_ORIGINAL_CONTROLLER_COMMANDS')
  need(absent(NPU_LATCH),'GLOBAL_NPU_CLEANUP_UNKNOWN')
  checked(CONTROLLER);checked(POLICY)
  if str(session)in self.last_state:
   prior=self.last_state[str(session)];now=ref(session/'STATE.json')
   need((now['bytes'],now['sha256'])==(prior['bytes'],prior['sha256']),'SESSION_CHANGED_OUTSIDE_THIS_BATCH')
  self.sequence+=1;folder=self.out/('step-%04d-%s'%(self.sequence,command));folder.mkdir(mode=0o700)
  argv=[PYTHON,'-B',CONTROLLER['path'],command,'--session',str(session),*extra]
  put(folder/'INTENT.json',{'argv':argv,'session':str(session),'package':package,
   'automatic_retry':False,'direct_adb_input':False,'started_host_monotonic':time.monotonic()})
  row={'command':command,'session':str(session),'package':package,'intent':ref(folder/'INTENT.json')}
  self.steps.append(row)
  with(folder/'stdout').open('xb')as stdout,(folder/'stderr').open('xb')as stderr:
   child=subprocess.Popen(argv,stdin=subprocess.DEVNULL,stdout=stdout,stderr=stderr)
   put(folder/'CHILD.json',{'pid':child.pid,'argv':argv,'no_automatic_kill_or_retry':True})
   # The original controller owns all operation deadlines. No wrapper kill,
   # renewed lease or second invocation is introduced if its call is pending.
   code=child.wait()
   stdout.flush();stderr.flush();os.fsync(stdout.fileno());os.fsync(stderr.fileno())
  row.update(returncode=code,stdout=ref(folder/'stdout')if(folder/'stdout').stat().st_size else None,
   stderr=ref(folder/'stderr')if(folder/'stderr').stat().st_size else None)
  raw=raw_file(folder/'stdout');result=decode(raw)
  row['reported_passed']=result.get('passed');row['original_error']=result.get('error')
  state=None
  if result.get('state'):
   state=decode(checked(result['state']));path=Path(result['state']['path'])
   need(path.name=='STATE-AFTER.json'and path.parent.parent==session,'ORIGINAL_CONTROLLER_ENTRY_REQUIRED')
   original=decode(raw_file(path.parent/'RESULT.json'));need(original==result,'STDOUT_AND_ORIGINAL_RESULT_DIFFER')
   row.update(original_result=ref(path.parent/'RESULT.json'),state=result['state'])
   self.c.require_state(state,self.policy,CONTROLLER['sha256'])
   need(state.get('target_package')==package,'TARGET_SCOPE_CHANGED')
   self.last_state[str(session)]=result['state']
  put(folder/'CALL.json',row)
  print(json.dumps({'event':'controller-call','sequence':self.sequence,'command':command,
   'package':package,'returncode':code,'reported_passed':result.get('passed'),
   'original_result':row.get('original_result')},ensure_ascii=False),flush=True)
  if code!=0 or result.get('passed')is not True:
   precreate=command=='create'and(state is None or not any(state.get(k)for k in
    ('helper_launch_attempted','ui_launch_attempted','generation','display_id','pid','explicit_readonly_attempt')))
   raise Halt('NOT_EXECUTED_PRECREATE_REFUSAL'if precreate else'ORIGINAL_CONTROLLER_REFUSED',
    call=row,original_error=result.get('error'))
  need(state is not None and result.get('operation_lock_acquired')is True
   and result.get('business_goal_verified')is False and result.get('target_app_inputs')==0
   and result.get('automatic_retry')is False,'ORIGINAL_RESULT_SCOPE')
  need(unknown_dispatch(state)is None,'DISPATCH_UNKNOWN',source=unknown_dispatch(state),call=row)
  return result,state
 def fresh(self,session,package):
  result,state=self.call(session,package,'capture')
  inspection=result.get('inspection');need(inspection==state.get('latest_inspection'),'LATEST_REAL_INSPECTION_REQUIRED')
  receipt=decode(checked(inspection));root=Path(inspection['path']).parent
  need(receipt.get('schema')=='hepta.ordinary-ui-inspection.v1'
   and all(receipt.get(k)==state.get(k)for k in('session_id','generation','display_id','task','host_boot','phone_boot','apk_sha256'))
   and state.get('display_id',0)>1,'INSPECTION_IDENTITY')
  for key in('observation','frame','capture'):
   need(Path(receipt[key]['path']).parent==root,'INSPECTION_ARTIFACT_DIRECTORY')
   checked(receipt[key])
  need(Path(inspection['path']).is_relative_to(session)
   and inspection['sha256']not in state['used_inspections'],'UNCONSUMED_OWN_SESSION_INSPECTION')
  self.b.require_tap_review_lifetime(state,receipt)
  ob=decode(checked(receipt['observation']));nodes=self.b.focused(ob,state)
  return{'result':result,'state':state,'inspection':inspection,'receipt':receipt,'observation':ob,'nodes':nodes}
 def tap(self,session,package,context,node,kind):
  text=node.get('text');expected={'choose':self.c.CHOOSE,'open':self.c.OPEN,'stop':'停止'}
  need(kind in('choose','select','open','stop'),'NO_AUTOMATIC_RECOVERY_OR_OTHER_UI')
  need(text==expected[kind]if kind!='select'else node==target_row(context['nodes'],package),'ONLY_FROZEN_UI_TEXT')
  left,top,right,bottom=bounds(node['bounds']);x=(left+right)//2;y=(top+bottom)//2
  selected=self.b.selected_button(context['observation'],context['state'],text,x,y,node.get('id'))
  need(selected.get('bounds')==node['bounds'],'ORIGINAL_BUTTON_MATCH')
  self.b.require_tap_review_lifetime(context['state'],context['receipt'])
  extra=['--inspection',context['inspection']['path'],'--frame-sha256',context['receipt']['frame']['sha256'],
   '--text',text,'--x',str(x),'--y',str(y)]
  if node.get('id')is not None:extra+=['--node-id',node['id']]
  if kind=='stop':extra+=['--stop-task']
  return self.call(session,package,'tap',extra)
 def scroll_catalogue(self,session,package,context,direction):
  rows=[n for n in context['nodes']if n.get('class')=='android.widget.ListView'
   and all(n.get(k)is True for k in('visible','enabled','scrollable'))]
  need(len(rows)==1,'UNIQUE_ORIGINAL_CATALOGUE_LIST_REQUIRED');node=rows[0]
  self.b.selected_apps_list(context['observation'],context['state'],self.c.TITLE,node['bounds'],node.get('id'))
  self.b.require_tap_review_lifetime(context['state'],context['receipt'])
  extra=['--inspection',context['inspection']['path'],'--frame-sha256',context['receipt']['frame']['sha256'],
   '--dialog-title',self.c.TITLE,'--list-bounds',node['bounds'],'--direction',direction]
  if node.get('id')is not None:extra+=['--node-id',node['id']]
  return self.call(session,package,'scroll-apps',extra)

def select_package(driver,session,package):
 context=driver.fresh(session,package)
 choose=unique_button(context['nodes'],lambda text:text==driver.c.CHOOSE)
 need(choose is not None,'MAIN_SELECTOR_NOT_VISIBLE_FROZEN_SCROLL_MAIN_UNAVAILABLE')
 driver.tap(session,package,context,choose,'choose')
 direction='forward';seen={'forward':set(),'backward':set()}
 for step in range(MAX_CATALOGUE_SCROLLS+1):
  context=driver.fresh(session,package);nodes=context['nodes']
  titles=[n for n in nodes if n.get('text')==driver.c.TITLE and n.get('visible')is True]
  need(len(titles)==1,'ORIGINAL_CATALOGUE_DIALOG_NOT_OBSERVED')
  selected=target_row(nodes,package)
  if selected is not None:
   driver.tap(session,package,context,selected,'select');return
  projection=sha(encoded({'rows':row_projection(nodes)}))
  if projection in seen[direction]:
   need(direction=='forward','TARGET_NOT_FOUND_WITHIN_CURRENT_CATALOGUE');direction='backward'
  seen[direction].add(projection)
  need(step<MAX_CATALOGUE_SCROLLS,'CATALOGUE_SCROLL_LIMIT_REACHED')
  driver.scroll_catalogue(session,package,context,direction)

def stop_ready(status,state):
 if status.get('phase')!='AWAITING_ORIGINAL_TERMINAL':return False
 files=status.get('files',{})
 if files.get('RESULT.json',{}).get('file'):return False
 if not all(files.get(name,{}).get('file')for name in('initial-view.json','initial-view.png','active_before')):return False
 journal=decode(checked(files['active_before']['file']));bound=(state.get('explicit_readonly_attempt')or{}).get('bound')or{}
 return journal.get('state')in('RESERVED','STARTING','ACTIVE')and all(journal.get(k)==bound.get(k)
  for k in('task_id','generation','scope_sha256','expires_elapsed_ms','display_id'))

def observe_and_release(driver,session,package):
 stopped=False
 for _ in range(MAX_POST_OPEN_CAPTURES):
  context=driver.fresh(session,package);state=context['state'];status=state.get('explicit_readonly_last_observation')
  need(context['result'].get('readonly')==status,'CAPTURE_AND_ORIGINAL_READONLY_OBSERVATION_DIFFER')
  stage=classify_original(state,status)
  if stage=='CLOSED':
   driver.b.explicit_readonly_api().require_release({'explicit_readonly':status},state)
   result,released=driver.call(session,package,'release')
   need(result.get('owned_release_verified')is True and released.get('released')is True
    and released.get('status')=='OWN_HELPER_DISPLAY_TASK_ABSENCE_VERIFIED','OUTER_RELEASE_NOT_VERIFIED')
   return{'status':'RELEASED','original_readonly_check_passed':status.get('readonly_check_passed')is True,
    'initial_view_captured':status.get('initial_view_captured')is True,'ax_complete':status.get('ax_complete')is True,
    'inner_observation':status.get('observation_ref'),'original_terminal':status.get('files',{}).get('RESULT.json',{}).get('file'),
    'release_result':driver.steps[-1]['original_result'],'business_goal_verified':False,
    'original_stop_dispatched':stopped,'automatic_recovery_dispatched':False}
  if not stopped and stop_ready(status,state):
   stop=unique_button(context['nodes'],lambda text:text=='停止')
   need(stop is not None,'ORIGINAL_STOP_CONTROL_NOT_VISIBLE')
   driver.tap(session,package,context,stop,'stop');stopped=True
 raise Halt('ORIGINAL_TERMINAL_STILL_PENDING_NO_RETRY',session=str(session))


def one_package(driver,session,package,dex):
 driver.call(session,package,'create',['--target-package',package,'--dex',str(dex)])
 select_package(driver,session,package)
 context=driver.fresh(session,package)
 button=unique_button(context['nodes'],lambda text:text==driver.c.OPEN)
 need(button is not None,'ORIGINAL_OPEN_BUTTON_NOT_VISIBLE')
 driver.tap(session,package,context,button,'open')
 return observe_and_release(driver,session,package)

def run_batch(driver,plan):
 rows=[{'package':r['package'],'session':r['session'],'status':'NOT_EXECUTED','business_goal_verified':False}for r in plan['rows']]
 result={'schema':SCHEMA,'passed':False,'phone_execution_requested':True,'business_goal_verified':False,
  'direct_phone_commands':0,'target_app_input_authorized':False,'physical_input_authorized':False,
  'automatic_retry':False,'automatic_recovery':False,
  'batch_resumable':False,'rows':rows,'halt':None}
 for index,row in enumerate(rows):
  try:
   value=one_package(driver,Path(row['session']),row['package'],Path(plan['dex']['path']))
   row.update(value)
  except BaseException as error:
   row.update(status='HALTED',error=type(error).__name__+': '+str(error))
   if isinstance(error,Halt):row.update(reason=error.reason,details=error.details)
   result['halt']={'index':index,'package':row['package'],'session':row['session'],'reason':row.get('reason',type(error).__name__),
    'subsequent_packages_not_executed':True,'original_owner_and_logs_preserved':True,
    'normal_recovery_requires_separate_root_decision':True}
   for later in rows[index+1:]:later['status']='NOT_EXECUTED_BATCH_HALTED'
   break
 result['all_owned_sessions_released']=all(row['status']=='RELEASED'for row in rows)
 result['all_original_initial_view_checks_passed']=all(row.get('original_readonly_check_passed')is True for row in rows)
 result['passed']=result['all_owned_sessions_released']and result['all_original_initial_view_checks_passed']
 result['controller_calls']=driver.steps
 return result

def main():
 p=argparse.ArgumentParser(description=__doc__)
 p.add_argument('--source-sha256',required=True);p.add_argument('--name',required=True);p.add_argument('--dex',type=Path,required=True)
 p.add_argument('--package',action='append',default=[])
 mode=p.add_mutually_exclusive_group(required=True);mode.add_argument('--check-host',action='store_true');mode.add_argument('--execute-once',action='store_true')
 args=p.parse_args();os.umask(0o077);sys.dont_write_bytecode=True
 need(sha(raw_file(Path(__file__).resolve()))==args.source_sha256,'REVIEWED_BATCH_SOURCE_REQUIRED')
 need(re.fullmatch('[a-z][a-z0-9-]{2,48}',args.name),'FRESH_BATCH_NAME_REQUIRED')
 c,b,policy=load_frozen();packages=args.package or policy['eligible_packages']
 need(type(packages)is list and 0<len(packages)<=14 and len(packages)==len(set(packages)),'DISTINCT_BOUNDED_POLICY_PACKAGES')
 for package in packages:c.policy_row(policy,package)
 dex=ref(args.dex);need(dex['bytes']==111940 and dex['sha256']==b.DEX_SHA,'ORIGINAL_QUALIFIED_DEX_REQUIRED')
 out=HERE/'runs'/args.name;out.parent.mkdir(mode=0o700,exist_ok=True);out.mkdir(mode=0o700,exist_ok=False)
 rows=[{'package':package,'session':str(c.SESSION_ROOT/(args.name+'-%02d-'%(i+1)+uuid.uuid4().hex[:10]))}for i,package in enumerate(packages)]
 need(all(absent(Path(row['session']))for row in rows),'EVERY_CONTROLLER_SESSION_MUST_BE_FRESH')
 plan={'schema':SCHEMA+'.plan','controller':CONTROLLER,'policy':POLICY,'source_sha256':args.source_sha256,
  'dex':dex,'rows':rows,'input_scope':'original Hepta UI only','no_target_app_input':True,
  'no_inference':True,'no_permission_grants':True,'no_deadline_extensions':True}
 put(out/'PLAN.json',plan)
 if args.check_host:
  result={'schema':SCHEMA+'.host-check','passed':True,'phone_operations':0,'controller_invocations':0,
   'planned_packages':packages,'plan':ref(out/'PLAN.json'),'actual_initial_view_results_claimed':False}
 else:result=run_batch(Driver(c,b,policy,out),plan);result['plan']=ref(out/'PLAN.json')
 put(out/'RESULT.json',result)
 print(json.dumps({'passed':result['passed'],'result':ref(out/'RESULT.json'),'halt':result.get('halt'),
  'business_goal_verified':False,'rows':[{k:r.get(k)for k in('package','status','original_readonly_check_passed')}for r in result.get('rows',[])]},
  ensure_ascii=False),flush=True)
 return 0 if result['passed']else 1
if __name__=='__main__':raise SystemExit(main())
