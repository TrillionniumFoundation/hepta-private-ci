#!/usr/bin/env python3
"""Root-only one-shot numeric qualification, with original-owner retention."""
from pathlib import Path
import argparse,decimal,fcntl,io,json,os,re,shlex,sys,tarfile,time,uuid
from operator_common import PKG,TEST,COMPONENT,Phone,need,sha,encoded,put,pin,checked,absent
from qualification_contract import ROOT,MAIN,TEST_SHA,SELF,KEYS,decode,host_contract,verify_inputs,no_outputs
from dual_root_contract import verify_aliases,bind_fresh_java_roots
from java_observation import observation
from accessibility_contract import snapshot,before_required,restore_after_finish
from install_test_v3 import selections

def am_receipt(raw,rc):
 text=raw.decode('utf-8','strict');rows=re.findall(r'^INSTRUMENTATION_RESULT: receipt=(.*)$',text,re.M)
 need(rc==0 and len(rows)==1,'one completed standard instrumentation receipt')
 value=decode(rows[0]);need(type(value.get('passed'))is bool,'boolean standard receipt')
 need(re.findall(r'^INSTRUMENTATION_CODE:\s*(-?\d+)\s*$',text,re.M)==['-1'if value['passed']else'0'] and
  re.findall(r'^INSTRUMENTATION_RESULT: passed=(.*)$',text,re.M)==['true'if value['passed']else'false'],'AM status agrees with wrapper')
 return value

def native_binding(native_raw,wrapper,inv):
 a=inv['args'];native=decode(native_raw)
 need(native['schema']=='hepta.six-group.device-numeric.v1' and native['invocation']=='android-instrumentation-jni' and
  native['self_kind']=='mapped_shared_object' and native['self_binding_verified']is True and native['boot_id']==inv['phone_boot'],'actual mapped numeric probe')
 need(wrapper['schema']=='hepta.numeric.instrumentation-wrapper.v1' and wrapper['observation_schema']=='hepta.numeric.instrumentation-observation.v2'
  and wrapper['preflight_only']is False and wrapper['phase']=='native_returned','complete numeric JNI wrapper')
 for k in ('probe_load_attempted','probe_loaded','native_entered','native_returned'):need(wrapper[k]is True,'complete JNI boundary '+k)
 for k in ('mode','nonce','self_sha256'):need(native[k]==wrapper[k]==a[k],'same original JNI identity '+k)
 for k in ('target_apk_sha256','instrumentation_apk_sha256'):need(wrapper[k]==a[k],'same installed artifact '+k)
 need(native['uid']==wrapper['uid']==10481 and native['pid']==wrapper['pid'] and native['tid']==wrapper['tid'] and
  native['pid']!=native['tid'] and wrapper['process']==PKG and
  re.fullmatch(r'u:r:untrusted_app(?:_[^:]*)?:[^\r\n]+',native['selinux'])is not None,'ordinary App worker and SELinux domain')
 need(wrapper['native_result']==native and wrapper['native_result_sha256']==sha(native_raw),'exact native receipt in original wrapper')
 need(native['deadline_boottime_ns']==wrapper['deadline_boottime_ns']==int(a['deadline_boottime_ns']),'same original absolute deadline')
 for k in ('app_or_ui_input','ordinary_hia_admission','business_state_committed','namespace_or_selinux_policy_changed'):need(wrapper[k]is False,'unchanged wrapper scope '+k)
 need(native['cleanup_known']is True and wrapper['same_owner_cleanup_known']is True,'original numeric receipt and same original worker both confirm cleanup')
 return native

def numeric_qualified(native,wrapper,inv,mode,events):
 groups=11 if mode=='old11'else 6;n=12 if events==2 else 1344;deadline=int(inv['args']['deadline_boottime_ns'])
 need(native['passed']is True and wrapper['passed']is True and wrapper['native_return_code']==0,'actual successful numerical return')
 need(native['events_completed']==native['selected_events']==n and native['events_per_case_limit']==events and
  native['compared_scalars']==443*n and native['violations']==native['exact_metadata_violations']==0,'complete selected original numerical suite')
 need(native['atol']==native['rtol']==3e-5 and native['logical_dense_per_event']==11 and native['physical_groups_per_event']==groups,'original tolerance and physical schedule')
 for k in ('graph_execute_calls_including_affine_and_warmup','graph_execute_successes','profile_free_calls','profile_free_successes'):
  need(native[k]==1+(n+1)*groups,'actual physical/free count '+k)
 need(native['hmx_executed']is False and native['cpu_dense_fallback']is False,'scalar HTP scope; no HMX claim or CPU dense fallback')
 need(inv['observed_device_boottime_ns']<=wrapper['started_boottime_ns']<=native['started_boottime_ns']<=native['finished_boottime_ns']<=
  wrapper['native_returned_boottime_ns']<=wrapper['finished_boottime_ns']<deadline,'unchanged absolute deadline and clock order')
 need(native['full_suite_passed']is(events==0),'actual full or smoke qualification distinction')

def collect(phone,shell_output,native_raw,wrapper):
 parent,name=shell_output.rsplit('/',1)
 members=[name+'/'+x for x in ('RESULT.json','RECEIPTS.jsonl','NUMERIC.f64','INSTRUMENTATION.json')]+[name+'.native.log']
 raw,_=phone.runas('collect-original-evidence',['tar','-cf','-','-C',parent]+members,timeout=45)
 need(len(raw)<=33554432,'bounded complete evidence tar')
 folder=phone.out/'evidence';folder.mkdir(mode=0o700);seen=set();refs=[]
 with tarfile.open(fileobj=io.BytesIO(raw),mode='r:')as archive:
  rows=archive.getmembers();need(len(rows)==5,'exact five evidence files')
  for row in rows:
   need(row.name in members and row.name not in seen and row.isfile()and row.size<=16777216,'exact original regular evidence member')
   seen.add(row.name);data=archive.extractfile(row).read();need(len(data)==row.size,'complete evidence member')
   target='NATIVE.log'if row.name==name+'.native.log'else row.name.split('/')[-1]
   put(folder/target,data);refs.append(pin(folder/target))
 need((folder/'RESULT.json').read_bytes()==native_raw and decode((folder/'INSTRUMENTATION.json').read_bytes())==wrapper,'native/wrapper unchanged during collection')
 return refs

def original_exit(phone,pid):
 need(type(pid)is int and pid>0,'original instrumented PID required')
 for i in range(6):
  raw,_=phone.call('finish-processes-'+str(i),['ps','-A','-o','UID,PID,ARGS'])
  rows=[x.split(None,2)for x in raw.decode('utf-8','strict').splitlines()[1:]]
  need(all(len(x)==3 and x[1].isdigit()for x in rows),'complete process table')
  absent_pid=not any(int(x[1])==pid for x in rows)
  status,_=phone.call('finish-instrumentation-'+str(i),['dumpsys','activity','instrumentation'])
  absent_instrumentation=PKG.encode()not in status and TEST.encode()not in status
  if absent_pid and absent_instrumentation:return {'original_instrumentation_finished':True,'original_instrumentation_process_absent':True}
  if i<5:time.sleep(0.25)
 raise RuntimeError('original instrumentation still present; no settings restoration')

def predecessor(cfg,mode,events):
 expected={('old11',2):None,('grouped6',2):('old11',2),('old11',0):('grouped6',2),('grouped6',0):('old11',0)}[(mode,events)]
 if expected is None:return
 previous=decode(checked(cfg['predecessor']))
 need(previous['schema']=='hepta.numeric-instrumentation.phone-leg.v2'and previous['passed']is True and
  previous['preflight_only']is False and previous['native_cleanup_known']is True and
  previous['original_instrumentation_process_absent_after_native_cleanup']is True and
  (previous['mode'],previous['events_per_case'])==expected and previous['canonical_candidate']==cfg['canonical_candidate'] and
  previous['app_candidate']==cfg['dual_root']['app_candidate'],'preceding real smoke/full leg must have passed and released')
 inv=decode(checked(previous['invocation']))
 need(inv['args']['target_apk_sha256']==MAIN and inv['args']['instrumentation_apk_sha256']==TEST_SHA and inv['phone_boot']==cfg['phone_boot'],'preceding actual032/test-v3/boot')
 recovery=decode(checked(previous['accessibility_recovery']))
 need(recovery['passed']is True and recovery['actual_bound_service_verified']is True,'previous service actually restored')

def latch(cfg,out,result,phone,error):
 value={'schema':'hepta.global-phone-unknown-cleanup.v1','global_phone_business_blocked':True,'phone_boot':cfg['phone_boot'],'target_uid':10481,
  'operation_result':str(out/'RESULT.json'),'invocation':result.get('invocation'),'reason':str(error),'last_adb_transport_pid':phone.last_pid,
  'automatic_retry':False,'same_owner_cleanup_retry_supported':not result['preflight_only'],
  'process_exit_does_not_prove_qnn_cleanup':True,'prohibited_actions':['next_numeric_leg','ordinary_phone_business','candidate_or_library_deletion','implicit_reset'],
  'root_coordinator_must_honor_before_all_phone_operations':True,'permitted_recovery_scope':'bounded original-owner status and one explicit original cleanup request'}
 path=ROOT/'INSTRUMENTATION-UNKNOWN-CLEANUP.json'
 if absent(path):put(path,encoded(value))
 directory=os.open(ROOT,os.O_RDONLY|os.O_DIRECTORY)
 try:os.fsync(directory)
 finally:os.close(directory)
 result['global_phone_business_blocked']=True
 try:result['unknown_cleanup_latch']=pin(path)
 except BaseException as e:
  result['unknown_cleanup_latch_path']=str(path);result['unknown_cleanup_latch_unreadable']=type(e).__name__+': '+str(e)

def run(cfg,out,mode,events,preflight_only):
 result={'schema':'hepta.numeric-instrumentation.phone-leg.v2','passed':False,'mode':mode,'events_per_case':events,
  'preflight_only':preflight_only,'numeric_qualification_passed':False,'app_or_ui_input':False,'physical_display_inputs':0,
  'production_files_written':False,'automatic_retry':False,'same_owner_cleanup_retry_supported':not preflight_only,
  'process_exit_used_as_qnn_cleanup_proof':False,'commands':[]}
 fd=None;phone=None;started=False;known=False;qualified=False;post=False;wrapper=None
 try:
  need(absent(ROOT/'INSTRUMENTATION-UNKNOWN-CLEANUP.json'),'global cleanup latch unresolved')
  contract=host_contract(cfg)
  if not preflight_only:predecessor(cfg,mode,events)
  fd=os.open(cfg['lock']['path'],os.O_RDWR|os.O_NOFOLLOW|os.O_CLOEXEC);phone=Phone(cfg,out,fd,result)
  phone.lock_check();fcntl.flock(fd,fcntl.LOCK_EX|fcntl.LOCK_NB);phone.lock_check()
  result.update(main_install_result=cfg['main_install_result'],latest_release=cfg['latest_release'],signed_test_result=cfg['signed_test_result'],native_build=cfg['native_build'])
  boot,_=phone.call('boot-before',['cat','/proc/sys/kernel/random/boot_id']);need(boot.decode().strip()==cfg['phone_boot'],'same original boot')
  phone.package(PKG,'main032-before',MAIN);phone.package(TEST,'test-v3-before',TEST_SHA)
  phone.load_observers();physical,prefs=phone.census('before')
  service_before,service_ref=snapshot(phone,'accessibility-before');before_required(service_before);result['accessibility_before']=service_ref
  choice=selections(phone,'selection-before');result['selection_before']=choice
  uid,_=phone.runas('actual-uid',['id','-u']);need(uid.strip()==b'10481','same original target UID')
  candidate=cfg['canonical_candidate'];app_candidate=cfg['dual_root']['app_candidate'];output=candidate+'/'+out.name;app_output=app_candidate+'/'+out.name
  result.update(canonical_candidate=candidate,app_candidate=app_candidate)
  verify_inputs(phone,candidate,contract,'inputs-before');result['dual_root_before']=verify_aliases(phone,cfg,contract,'alias-before')
  no_outputs(phone,output,'outputs-absent-before');no_outputs(phone,app_output,'app-outputs-absent-before')
  uptime,_=phone.call('boottime-before',['cat','/proc/uptime']);observed=int(decimal.Decimal(uptime.decode().split()[0])*1000000000)
  budget=cfg['numeric_budget_seconds'];need(type(budget)is int and 30<=budget<=600,'bounded original deadline budget')
  deadline=observed+budget*1000000000;nonce=uuid.uuid4().hex
  values={'mode':mode,'native_dir':app_candidate+'/native','dsp_dir':app_candidate+'/dsp','fixture':app_candidate+'/fixtures/hcsn-reference.bin',
   'phone_reference':app_candidate+'/fixtures/phone-head-reference.bin','deadline_boottime_ns':str(deadline),'nonce':nonce,'self_sha256':SELF[mode],
   'output_dir':app_output,'expected_uid':'10481','events_per_case':str(events),'target_apk_sha256':MAIN,'instrumentation_apk_sha256':TEST_SHA,
   'preflight_only':'true'if preflight_only else'false'}
  argv=['am','instrument','--user','0','-w','-r']
  for k in KEYS:argv+=['-e',k,values[k]]
  argv.append(COMPONENT)
  inv={'schema':'hepta.numeric.instrumentation-invocation.v1','android_user':0,'component':COMPONENT,'args':values,'command_argv':argv,
   'phone_boot':cfg['phone_boot'],'observed_device_boottime_ns':observed,'single_attempt':True,'ordinary_hia_admission':False,
   'numeric_execution_requested':not preflight_only,'dual_root':cfg['dual_root'],'unchanged_shell_stage':cfg['stage_result']}
  put(out/'INVOCATION.json',encoded(inv));result['invocation']=pin(out/'INVOCATION.json');result['original_deadline_boottime_ns']=deadline
  started=True;raw,rc=phone.call('am-instrument-once',argv,timeout=budget+20,allowed=None)
  if preflight_only:
   wrapper=observation(raw,rc,inv);known=True;bind_fresh_java_roots(wrapper,cfg)
   put(out/'JAVA-OBSERVATION.json',encoded(wrapper));result['java_observation']=pin(out/'JAVA-OBSERVATION.json')
   result['probe_entry_excluded_by_observation']=True;result['positive_qnn_cleanup_receipt']=False
   no_outputs(phone,output,'outputs-absent-after');no_outputs(phone,app_output,'app-outputs-absent-after')
   qualified=wrapper['passed']
   if not qualified:result['error']='JAVA_PREFLIGHT_REFUSAL: '+str(wrapper.get('error'))
  else:
   wrapper=am_receipt(raw,rc)
   native_raw,_=phone.runas('read-original-native-result',['head','-c','65537',output+'/RESULT.json'])
   need(len(native_raw)<=65536,'bounded native result')
   native=native_binding(native_raw,wrapper,inv);known=True
   put(out/'NATIVE-RESULT.json',native_raw);result.update(native_result=native,instrumentation_wrapper=wrapper,native_cleanup_known=True)
   result['evidence_files']=collect(phone,output,native_raw,wrapper)
   numeric_qualified(native,wrapper,inv,mode,events);qualified=True
 except BaseException as e:result['error']=type(e).__name__+': '+str(e)
 finally:
  if started and known:
   try:
    completion=original_exit(phone,wrapper['pid']);completion.update(native_cleanup_known=not preflight_only,probe_entry_excluded=preflight_only)
    phone.package(PKG,'main032-after',MAIN);phone.package(TEST,'test-v3-after',TEST_SHA)
    _,prefs_after=phone.census('post-finish',physical);need(prefs_after==prefs,'production preferences changed')
    need(selections(phone,'selection-post-finish')==choice,'original current app selection changed')
    result['accessibility_recovery']=restore_after_finish(phone,service_before,completion)
    _,prefs_final=phone.census('after',physical);need(prefs_final==prefs,'production preferences changed after restore')
    choice_after=selections(phone,'selection-after');need(choice_after==choice,'original current app selection changed after restore')
    result.update(selection_after=choice_after,original_selection_preserved=True)
    verify_inputs(phone,candidate,contract,'inputs-after');result['dual_root_after']=verify_aliases(phone,cfg,contract,'alias-after')
    boot,_=phone.call('boot-after',['cat','/proc/sys/kernel/random/boot_id']);need(boot.decode().strip()==cfg['phone_boot'],'same boot after test')
    uptime,_=phone.call('boottime-after',['cat','/proc/uptime']);need(int(decimal.Decimal(uptime.decode().split()[0])*1000000000)<deadline,'original absolute deadline expired')
    result.update(physical_census_qualified=True,production_configuration_unchanged=True,actual_accessibility_binding_restored=True,
     original_instrumentation_process_absent_after_native_cleanup=not preflight_only)
    post=True
   except BaseException as e:
    result['postcondition_error']=type(e).__name__+': '+str(e)
    result['service_restoration_requires_review']='accessibility_recovery'not in result
  elif started and not known:
   try:latch(cfg,out,result,phone,result.get('error','native owner cleanup not known'))
   except BaseException as e:
    result['global_phone_business_blocked']=True;result['unknown_cleanup_latch_write_error']=type(e).__name__+': '+str(e)
    result['unknown_cleanup_latch_path']=str(ROOT/'INSTRUMENTATION-UNKNOWN-CLEANUP.json')
  if fd is not None:os.close(fd)
 result['passed']=bool(qualified and post and 'error'not in result)
 result['numeric_qualification_passed']=result['passed']and not preflight_only
 return result

def main():
 p=argparse.ArgumentParser(description=__doc__);p.add_argument('--input',type=Path,required=True);p.add_argument('--input-sha256',required=True)
 p.add_argument('--name',required=True);p.add_argument('--mode',choices=tuple(SELF),required=True);p.add_argument('--events-per-case',type=int,choices=(0,2),required=True)
 modes=p.add_mutually_exclusive_group(required=True);modes.add_argument('--check-host',action='store_true');modes.add_argument('--preflight-only',action='store_true');modes.add_argument('--numeric-once',action='store_true')
 a=p.parse_args();need(not sys.flags.optimize,'assertions enabled');os.umask(0o077)
 ref=pin(a.input);need(ref['sha256']==a.input_sha256,'reviewed exact operator input')
 cfg=decode(a.input.read_bytes());need(re.fullmatch('[a-z][a-z0-9-]{1,79}',a.name),'fresh bounded operation name')
 out=ROOT/a.name;out.mkdir(mode=0o700,exist_ok=False)
 try:
  if a.check_host:
   host_contract(cfg);phone=Phone(cfg,out,None,{});phone.load_observers()
   result={'schema':'hepta.same-owner-qualification-host-check.v1','passed':True,'phone_operations':0,'same_owner_r6_and_actual032_bound':True}
  else:result=run(cfg,out,a.mode,a.events_per_case,a.preflight_only)
 except BaseException as e:result={'schema':'hepta.same-owner-qualification-host-failure.v1','passed':False,'phone_operations':0,'error':type(e).__name__+': '+str(e)}
 result['operator_input']=ref;put(out/'RESULT.json',encoded(result));print(json.dumps({'passed':result['passed'],'result':pin(out/'RESULT.json'),
  'error':result.get('error'),'postcondition_error':result.get('postcondition_error'),'unknown_cleanup_latch':result.get('unknown_cleanup_latch')}),flush=True)
 return 0 if result['passed']else 1
if __name__=='__main__':raise SystemExit(main())
