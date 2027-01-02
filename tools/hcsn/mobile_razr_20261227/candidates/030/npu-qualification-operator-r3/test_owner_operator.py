#!/usr/bin/env python3
"""HOST synthetic owner/flow checks. No phone, subprocess, model, or QNN execution."""
from pathlib import Path
import copy,json,os,re,tempfile,traceback
from unittest.mock import patch
import recovery_protocol as p
import run_qualification as q
import recover_owner as r
from operator_common import encoded,put,pin
from qualification_contract import MAIN,TEST_SHA
HERE=Path(__file__).resolve().parent
checks=0;refusals=0;names=[]
def check(value,label):
 global checks
 if not value:raise AssertionError(label)
 checks+=1;names.append(label)
def refuse(fn,label):
 global refusals
 try:fn()
 except (ValueError,RuntimeError,KeyError):refusals+=1;check(True,label);return
 raise AssertionError('accepted: '+label)
def variant(value,**changes):
 out=copy.deepcopy(value);out.update(changes);return out
def protocol():
 mode='old11';nonce='7'*32;deadline=400000000000
 inv={'phone_boot':'synthetic-boot','args':{'mode':mode,'nonce':nonce,'deadline_boottime_ns':str(deadline),'expected_uid':'10481',
  'preflight_only':'false','instrumentation_apk_sha256':TEST_SHA,'self_sha256':p.SELF[mode]}}
 owner={'schema':'hepta.numeric-resource-owner.v1','mode':mode,'uid':10481,'pid':77,'tid':88,'start_ticks':12345,'boot_id':'synthetic-boot',
  'nonce':nonce,'self_sha256':p.SELF[mode],'self_dev':os.makedev(8,3),'self_ino':789,'deadline_boottime_ns':deadline,
  'same_worker_cleanup_retry':True,'maximum_explicit_requests':32,'automatic_cleanup_retry':False,'published_before_runtime_open':True,'hard_api_return_bound_claimed':False}
 check(p.owner_matches(owner,inv)==owner,'exact original synthetic owner')
 for key,value in [('pid',88),('uid',0),('nonce','8'*32),('deadline_boottime_ns',deadline+1),('self_sha256','9'*64),('start_ticks',0),('maximum_explicit_requests',33),('automatic_cleanup_retry',True)]:
  refuse(lambda k=key,v=value:p.owner_matches(variant(owner,**{k:v}),inv),'owner rejects '+key)
 state={k:owner[k]for k in p.OWNER_FIELDS}
 state.update(schema='hepta.numeric-same-owner-cleanup.v1',stage=2,request_sequence=0,attempts=1,inflight=False,cleanup_known=False,last_code=16,
  original_cleanup_failed=True,observed_boottime_ns=450000000000,bank_present=False,control_live=True,runtime_cleanup_known=False,
  new_contexts_created=0,inference_reentered=False,original_deadline_extended=False,hard_api_return_bound_claimed=False)
 wait={k:owner[k]for k in ('mode','uid','pid','tid','nonce','deadline_boottime_ns')}
 wait.update(schema='hepta.numeric-java-owner-wait.v1',next_request_sequence=1,native_cleanup_state=0,request_budget_exhausted=False,
  cleanup_known=False,automatic_cleanup_retry=False,inference_reentered=False,original_deadline_extended=False)
 raw=p.request_bytes(owner,state,wait,1)
 check(raw.decode()=='HEPTA-CLEANUP-V1\nold11\n'+'7'*32+'\n400000000000\n10481\n77\n88\n1\nretry_cleanup\n','exact original cleanup request bytes')
 check(state['observed_boottime_ns']>deadline,'cleanup request retains expired inference deadline without restarting inference')
 for key,value in [('inflight',True),('request_sequence',1),('nonce','8'*32),('new_contexts_created',1),('inference_reentered',True),('original_deadline_extended',True)]:
  refuse(lambda k=key,v=value:p.request_bytes(owner,variant(state,**{k:v}),wait,1),'request rejects '+key)
 refuse(lambda:p.request_bytes(owner,state,wait,2),'request rejects wrong next slot')
 refuse(lambda:p.request_bytes(owner,state,variant(wait,native_cleanup_state=-1),1),'request rejects unobservable owner')
 refuse(lambda:p.request_bytes(owner,state,variant(wait,next_request_sequence=33,request_budget_exhausted=True),33),'request budget cannot extend')
 done=variant(state,stage=4,cleanup_known=True,bank_present=False,control_live=False,runtime_cleanup_known=True,last_code=0)
 check(p.state_matches(done,owner)['cleanup_known'],'complete positive original release state')
 for key,value in [('bank_present',True),('control_live',True),('runtime_cleanup_known',False),('last_code',1),('inflight',True),('stage',3)]:
  refuse(lambda k=key,v=value:p.state_matches(variant(done,**{k:v}),owner),'positive cleanup rejects '+key)
 fields=['S']+['0']*18+['12345']+['0']*4
 stat_raw=('77 (a worker) '+' '.join(fields)+'\n').encode()
 status=b'Tgid:\t77\nPid:\t88\nUid:\t10481\t10481\t10481\t10481\n'
 p.process_identity(stat_raw,status,owner);check(True,'same live process start ticks and task UID')
 refuse(lambda:p.process_identity(stat_raw.replace(b'12345',b'12346'),status,owner),'PID reuse rejected')
 refuse(lambda:p.process_identity(stat_raw,status.replace(b'Pid:\t88',b'Pid:\t89'),owner),'wrong original worker rejected')
 so='/data/app/~~abc/qual/lib/arm64/libhepta_old11_instrumentation_probe.so'
 maps=('1000-2000 r-xp 00000000 08:03 789 '+so+'\n2000-3000 r--p 00001000 08:03 789 '+so+'\n').encode()
 check(p.mapped_self(maps,owner)==so,'multiple segments bind one original DSO inode')
 refuse(lambda:p.mapped_self(maps.replace(b' 789 ',b' 790 '),owner),'different mapped inode rejected')
 refuse(lambda:p.decode('{"x":1,"x":2}'),'duplicate JSON rejected')
 refuse(lambda:p.decode('{"x":NaN}'),'nonfinite JSON rejected')
 refuse(lambda:p.decode('x'*65537),'bounded owner JSON')
 check(len(q.decode(encoded({'x':'y'*70000})))==1,'large actual HOST records allowed within separate bound')
 return owner,state,wait
def numerical():
 inv={'phone_boot':'synthetic-boot','observed_device_boottime_ns':100,'args':{'mode':'old11','nonce':'7'*32,'self_sha256':p.SELF['old11'],
  'target_apk_sha256':MAIN,'instrumentation_apk_sha256':TEST_SHA,'deadline_boottime_ns':'1000'}}
 native={'schema':'hepta.six-group.device-numeric.v1','invocation':'android-instrumentation-jni','self_kind':'mapped_shared_object','self_binding_verified':True,
  'boot_id':'synthetic-boot','mode':'old11','nonce':'7'*32,'self_sha256':p.SELF['old11'],'uid':10481,'pid':77,'tid':88,'selinux':'u:r:untrusted_app:s0:c1',
  'deadline_boottime_ns':1000,'cleanup_known':True,'passed':True,'events_completed':12,'selected_events':12,'events_per_case_limit':2,
  'compared_scalars':5316,'violations':0,'exact_metadata_violations':0,'atol':3e-5,'rtol':3e-5,'logical_dense_per_event':11,'physical_groups_per_event':11,
  'hmx_executed':False,'cpu_dense_fallback':False,'full_suite_passed':False,'started_boottime_ns':120,'finished_boottime_ns':400}
 for key in ('graph_execute_calls_including_affine_and_warmup','graph_execute_successes','profile_free_calls','profile_free_successes'):native[key]=144
 raw=encoded(native)
 wrapper={'schema':'hepta.numeric.instrumentation-wrapper.v1','observation_schema':'hepta.numeric.instrumentation-observation.v2','preflight_only':False,
  'phase':'native_returned','mode':'old11','nonce':'7'*32,'self_sha256':p.SELF['old11'],'target_apk_sha256':MAIN,'instrumentation_apk_sha256':TEST_SHA,
  'uid':10481,'pid':77,'tid':88,'process':q.PKG,'native_result':native,'native_result_sha256':q.sha(raw),'deadline_boottime_ns':1000,
  'same_owner_cleanup_known':True,'passed':True,'native_return_code':0,'started_boottime_ns':110,'native_returned_boottime_ns':450,'finished_boottime_ns':500}
 for key in ('probe_load_attempted','probe_loaded','native_entered','native_returned'):wrapper[key]=True
 for key in ('app_or_ui_input','ordinary_hia_admission','business_state_committed','namespace_or_selinux_policy_changed'):wrapper[key]=False
 check(q.native_binding(raw,wrapper,inv)==native,'same-owner positive native binding')
 q.numeric_qualified(native,wrapper,inv,'old11',2);check(True,'actual numeric gate accepts exact synthetic shape')
 refuse(lambda:q.native_binding(raw,variant(wrapper,same_owner_cleanup_known=False),inv),'native report alone cannot prove worker released')
 refuse(lambda:q.native_binding(raw,variant(wrapper,native_result_sha256='0'*64),inv),'wrong native raw bytes rejected')
 for key,value in [('atol',1e-3),('compared_scalars',5315),('physical_groups_per_event',6),('graph_execute_successes',143),('hmx_executed',True),('cpu_dense_fallback',True),('violations',1)]:
  refuse(lambda k=key,v=value:q.numeric_qualified(variant(native,**{k:v}),wrapper,inv,'old11',2),'numeric rejects '+key)
 refuse(lambda:q.numeric_qualified(native,variant(wrapper,finished_boottime_ns=1000),inv,'old11',2),'original inference deadline not extended')
 return native,wrapper
def flow(folder,scenario,native,wrapper):
 out=folder/scenario;out.mkdir();lock=folder/(scenario+'.lock');lock.touch(mode=0o600)
 cfg={'lock':{'path':str(lock)},'phone_boot':'synthetic-boot','numeric_budget_seconds':300,'canonical_candidate':'/synthetic/shell',
  'dual_root':{'app_candidate':'/synthetic/app'},'main_install_result':{},'latest_release':{},'signed_test_result':{},'native_build':{},'stage_result':{}}
 calls=[];active={'known':False}
 class FakePhone:
  def __init__(self,cfg,out,fd,result):self.out=out;self.result=result;self.last_pid=123
  def lock_check(self):pass
  def load_observers(self):pass
  def package(self,*args):calls.append('package')
  def census(self,*args):calls.append('census');return {},{}
  def call(self,label,args,**kw):
   calls.append(label)
   if label.startswith('selection-'):
    return (b'{"synthetic_readonly":"Calculator"}\n'if 'explicit-profile-choice.v2.json'in args[-1]else b'{"synthetic_general":"Ctrip"}\n'),0
   if label.startswith('boot-'):return b'synthetic-boot\n',0
   if label.startswith('boottime-'):return b'100.00 0.0\n',0
   if label=='am-instrument-once':
    if scenario=='transport_unknown':raise RuntimeError('synthetic unknown transport')
    return b'synthetic wrapper',0
   raise AssertionError(label)
  def runas(self,label,args,**kw):
   calls.append(label)
   if label=='actual-uid':return b'10481\n',0
   if label=='read-original-native-result':return encoded(native),0
   raise AssertionError(label)
 def bound(*args):
  if scenario=='native_cleanup_unknown':raise RuntimeError('synthetic native cleanup unknown')
  active['known']=True;return native
 def collect(*args):
  calls.append('collect')
  if scenario=='collect_failed':raise RuntimeError('synthetic collection failure')
  return []
 def qualify(*args):
  calls.append('numeric')
  if scenario=='numeric_failed':raise RuntimeError('synthetic numeric mismatch')
 def exited(*args):
  calls.append('original_exit')
  if scenario=='exit_incomplete':raise RuntimeError('original instrumentation remains')
  return {'original_instrumentation_finished':True,'original_instrumentation_process_absent':True}
 def restore(*args):
  calls.append('restore_service')
  if scenario=='restore_failed':raise RuntimeError('synthetic Binder not restored')
  check(active['known'],'restore only after positive original native binding')
  return {'synthetic_host_only':True}
 def latched(cfg,out,result,phone,error):calls.append('latch');result['unknown_cleanup_latch']={'synthetic_host_only':True}
 replacements={'ROOT':folder,'Phone':FakePhone,'host_contract':lambda cfg:{},'predecessor':lambda *args:None,
  'snapshot':lambda *args:({},{}),'before_required':lambda *args:None,'verify_inputs':lambda *args:None,
  'verify_aliases':lambda *args:{},'no_outputs':lambda *args:None,'am_receipt':lambda *args:wrapper,
  'native_binding':bound,'collect':collect,'numeric_qualified':qualify,'original_exit':exited,'restore_after_finish':restore,'latch':latched}
 with patch.multiple(q,**replacements):result=q.run(cfg,out,'old11',2,False)
 put(out/'SYNTHETIC-FLOW-RESULT.json',encoded(result))
 if scenario in ('transport_unknown','native_cleanup_unknown'):
  check('latch'in calls and 'restore_service'not in calls and 'original_exit'not in calls,'unknown never exits/restores or fabricates cleanup: '+scenario)
 elif scenario in ('collect_failed','numeric_failed'):
  check('restore_service'in calls and 'latch'not in calls and not result['passed'],'known cleanup still restores service after qualification failure: '+scenario)
 elif scenario=='exit_incomplete':
  check('restore_service'not in calls and not result['passed'],'no service restore before original exit')
 elif scenario=='restore_failed':
  check(result['service_restoration_requires_review']and not result['passed'],'failed Binder restoration cannot pass')
 else:check(result['passed']and calls.index('original_exit')<calls.index('restore_service'),'all separate postconditions required for pass')
 check(result['process_exit_used_as_qnn_cleanup_proof']is False,'process exit never native cleanup proof: '+scenario)
 return {'scenario':scenario,'passed':result['passed'],'calls':calls,'error':result.get('error'),'postcondition_error':result.get('postcondition_error')}
def latch_object(folder):
 path=folder/'INSTRUMENTATION-UNKNOWN-CLEANUP.json';path.symlink_to(folder/'never-created-target')
 result={'preflight_only':False};phone=type('Fake',(),{'last_pid':123})()
 with patch.object(q,'ROOT',folder):q.latch({'phone_boot':'synthetic'},folder,result,phone,'synthetic')
 check(path.is_symlink()and not(path.parent/'never-created-target').exists(),'broken latch symlink never overwritten')
 check(result['global_phone_business_blocked']and result['unknown_cleanup_latch_path']==str(path),'unreadable existing latch still globally blocks')
 path.unlink()
def recovery_allowlist(folder):
 source=folder/'latch.json';put(source,encoded({'synthetic':True}));ref=pin(source)
 cfg={};out=folder/'recovery';out.mkdir();phone=r.RecoveryPhone(cfg,out,None,{},ref)
 actual=folder/'INSTRUMENTATION-UNKNOWN-CLEANUP.json';source.rename(actual);ref=pin(actual);phone.latch_ref=ref
 with patch.object(r,'ROOT',folder):
  refuse(lambda:phone.admit_call('ungranted',['id']),'recovery rejects ungranted command')
  phone.allowed.add(('read-only',('cat','/proc/example')))
  phone.admit_call('read-only',['cat','/proc/example']);check(not phone.allowed,'recovery capability consumed once')
  refuse(lambda:phone.admit_call('read-only',['cat','/proc/example']),'same recovery command cannot replay')
  actual.write_bytes(encoded({'synthetic':'changed'}))
  phone.allowed.add(('read-only',('cat','/proc/example')))
  refuse(lambda:phone.admit_call('read-only',['cat','/proc/example']),'changed global latch blocks scoped recovery')
 actual.unlink()
def main():
 result={'schema':'hepta.owner-operator-host-tests.v1','passed':False,'phone_operations':0,'subprocesses_launched':0,
  'actual_numeric_or_npu_qualification':False,'synthetic_original_owners':True,'scenarios':[]}
 folder=HERE/'owner-flow-tests-r3b';folder.mkdir(mode=0o700)
 try:
  protocol();native,wrapper=numerical()
  for scenario in ('success','transport_unknown','native_cleanup_unknown','collect_failed','numeric_failed','exit_incomplete','restore_failed'):
   result['scenarios'].append(flow(folder,scenario,native,wrapper))
  latch_object(folder);recovery_allowlist(folder);result['passed']=True
 except BaseException as e:result['error']=str(e);result['traceback']=traceback.format_exc()
 result.update(checks=checks,expected_refusals=refusals,check_names=names)
 put(folder/'RESULT.json',encoded(result));print(json.dumps({'passed':result['passed'],'checks':checks,'expected_refusals':refusals,'result':pin(folder/'RESULT.json'),'error':result.get('error')}))
 return 0 if result['passed']else 1
if __name__=='__main__':raise SystemExit(main())
