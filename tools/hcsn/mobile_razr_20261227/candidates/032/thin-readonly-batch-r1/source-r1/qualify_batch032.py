#!/usr/bin/env python3
"""Focused HOST checks; actual032 failed terminal plus synthetic selector refusals."""
from pathlib import Path
import contextlib,copy,hashlib,importlib.util,io,json,subprocess,sys,types
HERE=Path(__file__).resolve().parent
FIXTURE_ROOT=Path('/home/qq/hepta-razr-d1b5e200-controller032-readonly-r1/source-r2/sessions/readonly032-calculator-r1/entry-1798858690369040363-capture')
FIXTURES=[
 {'path':str(FIXTURE_ROOT/'STATE-AFTER.json'),'bytes':34263,'sha256':'ec3440f26973b95af93bebc7b364c4e3e34518b511ff3805f87047bad264d1d5'},
 {'path':str(FIXTURE_ROOT/'after-capture-explicit-readonly/OBSERVATION.json'),'bytes':5300,'sha256':'1078784387f356848ef6b37dbb3d4f560e4768fab8ccbae07c4aeae80ad10d11'},
 {'path':str(FIXTURE_ROOT/'after-capture-explicit-readonly/RESULT.json'),'bytes':732,'sha256':'836185a75618d65b986059b8806beef6e6827f8b661a8b6385649b5428acae8f'}]
def main():
 out=HERE.parent/'qualification-r1';out.mkdir(mode=0o700,exist_ok=False)
 checks=[];refusals=[];process_calls=[]
 original_popen=subprocess.Popen
 def blocked(*args,**kwargs):
  process_calls.append(repr(args));raise RuntimeError('HOST qualification forbids subprocess')
 subprocess.Popen=blocked
 result={'schema':'hepta.readonly032.batch-host-qualification.v1','passed':False,
  'phone_operations':0,'controller_invocations':0,'real_app_tests_performed':0,
  'actual_failure_fixture_used':True,'synthetic_selectors_are_not_device_evidence':True}
 try:
  spec=importlib.util.spec_from_file_location('readonly_batch_under_review',HERE/'readonly_batch032.py')
  m=importlib.util.module_from_spec(spec);sys.modules[spec.name]=m;spec.loader.exec_module(m)
  def check(ok,label):
   if not ok:raise RuntimeError(label)
   checks.append(label)
  def reject(label,fn,reason):
   try:fn()
   except m.Halt as error:
    check(error.reason==reason,label+': exact refusal')
    refusals.append({'name':label,'reason':error.reason})
   else:raise RuntimeError(label+': unexpectedly accepted')
  rows=[m.checked(r)for r in FIXTURES]
  state=m.decode(rows[0]);original=m.decode(rows[1]);terminal=m.decode(rows[2])
  status=state['explicit_readonly_last_observation']
  check({k:v for k,v in status.items()if k!='observation_ref'}==original,'actual STATE and immutable observation agree')
  check(original['phase']=='AWAITING_ORIGINAL_TERMINAL'and original['files']['final-journal.json']['missing']is True
   and terminal['cleanup_known']is False,'actual misleading AWAITING plus existing failed terminal reproduced')
  reject('actual032 failed terminal wins before final-journal',lambda:m.classify_original(state,status),
   'ORIGINAL_TERMINAL_CLEANUP_UNKNOWN')
  check(m.stop_ready(status,state)is False,'no automatic Stop for actual failed terminal')
  class FailedDriver:
   def __init__(self):self.steps=[];self.mutations=[];self.captures=0
   def fresh(self,*args):
    self.captures+=1
    return{'state':copy.deepcopy(state),'result':{'passed':True,'readonly':copy.deepcopy(status)},'nodes':[]}
   def call(self,*args,**kwargs):
    self.mutations.append(args[2]);raise RuntimeError('unexpected mutation after failed terminal')
   def tap(self,*args,**kwargs):
    self.mutations.append('tap');raise RuntimeError('unexpected tap after failed terminal')
  failed=FailedDriver()
  reject('passed capture never means initial-view success',
   lambda:m.observe_and_release(failed,Path('/unused-session'),'com.motorola.cn.calculator'),
   'ORIGINAL_TERMINAL_CLEANUP_UNKNOWN')
  check(failed.captures==1 and failed.mutations==[],'no Stop/recovery/release follows failed terminal')
  old_one=m.one_package
  attempted=[]
  def only_observe(driver,session,package,dex):
   attempted.append(package);return m.observe_and_release(driver,session,package)
  m.one_package=only_observe
  try:
   batch=m.run_batch(FailedDriver(),{'dex':{'path':'/unused-dex'},'rows':[
    {'package':'com.motorola.cn.calculator','session':'/synthetic-one'},
    {'package':'com.philkes.notallyx','session':'/synthetic-two'}]})
  finally:m.one_package=old_one
  check(attempted==['com.motorola.cn.calculator']and batch['rows'][0]['status']=='HALTED'
   and batch['rows'][1]['status']=='NOT_EXECUTED_BATCH_HALTED'
   and batch['business_goal_verified']is False and batch['passed']is False,
   'entire simulated batch stops without next package or false business success')
  (out/'SIMULATED-BATCH-FAILURE.json').write_bytes(m.encoded(batch))
  pending=copy.deepcopy(status);pending['files'].pop('RESULT.json')
  fake=copy.deepcopy(state);fake['last_input']['dispatch_outcome']='UNKNOWN_UNTIL_COMMAND_COMPLETES'
  reject('unknown input acknowledgement halts',lambda:m.classify_original(fake,pending),'DISPATCH_UNKNOWN')
  wrong=copy.deepcopy(pending);wrong['once_id']='0'*64
  reject('wrong original once cannot be adopted',lambda:m.classify_original(state,wrong),'ORIGINAL_OBSERVATION_IDENTITY_OR_AUTHORITY')
  incomplete=copy.deepcopy(pending);incomplete.update(phase=m.NORMAL_PHASE,cleanup_known=True,original_cleanup_verified=True,current_absence_verified=False)
  reject('outer release cannot replace current inner absence',lambda:m.classify_original(state,incomplete),'INNER_RELEASE_PROOF_INCOMPLETE')
  refused=copy.deepcopy(pending);refused.update(phase='EVIDENCE_INCOMPLETE_OR_REFUSED',error='retained original failure')
  reject('non-successful original evidence halts',lambda:m.classify_original(state,refused),'CLEANUP_OR_EVIDENCE_UNKNOWN')
  node=copy.deepcopy(state['last_input']['target'])
  check(m.unique_button([node],lambda text:text==node['text'])==node,'recorded Hepta control geometry selected uniquely')
  reject('duplicate visible control',lambda:m.unique_button([node,copy.deepcopy(node)],lambda text:text==node['text']),
   'AMBIGUOUS_CURRENT_HEPTA_CONTROL')
  foreign=dict(node,package='com.motorola.cn.calculator')
  reject('target-app node cannot become Hepta control',lambda:m.unique_button([foreign],lambda text:True),'FOREIGN_CONTROL_PACKAGE')
  outside=dict(node,bounds='0 0 721 1280')
  reject('out-of-display geometry',lambda:m.unique_button([outside],lambda text:True),'OWNED_BOUNDS_REQUIRED')
  disabled=dict(node,enabled=False);check(m.unique_button([disabled],lambda text:True)is None,'disabled control is never guessed')
  label=dict(node,text='计算器 · 工作资料 10\ncom.motorola.cn.calculator')
  check(m.target_row([label],'com.motorola.cn.calculator')==label
   and m.target_row([label],'com.tencent.mm')is None
   and m.target_row([dict(label,text='计算器 · 个人资料 0\ncom.motorola.cn.calculator')],'com.motorola.cn.calculator')is None,
   'synthetic catalogue match requires exact current policy package and work-profile suffix')
  c,b,policy=m.load_frozen()
  check(len(policy['eligible_packages'])==14 and all(policy[k]is False for k in
   ('model_inference_authorized','target_app_input_authorized','permission_grant_authorized')),
   'actual frozen fourteen-package policy loaded without expansion')
  try:c.policy_row(policy,'com.example.unreviewed')
  except RuntimeError as error:
   check('TARGET_NOT_REVIEWED_FOR_INITIAL_VIEW'in str(error),'unreviewed package refused by original policy')
  else:raise RuntimeError('unreviewed package accepted')
  driver=m.Driver(c,b,policy,out)
  reject('wrong UI kind cannot reuse another allowed label',
   lambda:driver.tap(Path('/unused-session'),'com.motorola.cn.calculator',{},node,'choose'),'ONLY_FROZEN_UI_TEXT')
  args=c.parser().parse_args(['scroll-main','--session','/unused-session'])
  check(args.end_x is None and args.end_y is None
   and '--end-x'not in c.parser()._option_string_actions and'--end-y'not in c.parser()._option_string_actions,
   'frozen scroll-main CLI limitation remains explicit; no bypass added')
  check(process_calls==[],'no subprocess/controller/phone operation')
  source=m.ref(HERE/'readonly_batch032.py')
  result.update(passed=True,source=source,controller=m.CONTROLLER,policy=m.POLICY,
   actual_failure_fixtures=FIXTURES,tests=len(checks),checks=checks,expected_refusals=refusals,
   original_shared_controller_or_sdk_changed=False)
 except BaseException as error:
  result.update(error=type(error).__name__+': '+str(error),tests=len(checks),checks=checks,expected_refusals=refusals)
 finally:subprocess.Popen=original_popen
 result['subprocess_attempts']=process_calls
 raw=(json.dumps(result,ensure_ascii=False,indent=2,sort_keys=True)+'\n').encode()
 (out/'RESULT.json').write_bytes(raw)
 print(json.dumps({'passed':result['passed'],'result':{'path':str(out/'RESULT.json'),'bytes':len(raw),
  'sha256':hashlib.sha256(raw).hexdigest()},'tests':len(checks),'refusals':len(refusals),'error':result.get('error')},ensure_ascii=False),flush=True)
 return 0 if result['passed']else 1
if __name__=='__main__':raise SystemExit(main())
