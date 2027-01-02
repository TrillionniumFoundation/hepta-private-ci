#!/usr/bin/env python3
"""Root-only test v2->v3 installation. Never reinstall or launch Hepta."""
from pathlib import Path
import argparse,fcntl,json,os,re,subprocess,sys,time
from operator_common import PKG,TEST,Phone,need,sha,encoded,put,pin,checked,absent
from qualification_contract import ROOT,MAIN,TEST_SHA,host_contract,verify_inputs
from recovery_protocol import decode as load_json
from accessibility_contract import snapshot,before_required,final_required
from wireless_transport import guarded_shell,install_command,verified_apk_input
OLD_TEST='7ae23e2f2855fdaba1fe321cb1f7ae33029ca236629641a125d2b2c98cc69ac3'

def settings(phone,label):
 result={}
 for user in [0,10]:
  for name in ['enabled_accessibility_services','accessibility_enabled']:
   raw,_=phone.call(label+'-'+str(user)+'-'+name.replace('_','-'),['settings','--user',str(user),'get','secure',name])
   result[str(user)+':'+name]=raw.decode('utf-8','strict')
 return result

def selections(phone,label):
 result={}
 for user in [0,10]:
  argv=['run-as',PKG]+(['--user','10']if user else[])
  for index,path in enumerate(('files/general-app-choice.v1.json','files/explicit-profile-choice.v2.json')):
   script='if [ -f {p} ] && [ ! -L {p} ]; then cat {p}; elif [ -e {p} ] || [ -L {p} ]; then exit 41; else exit 40; fi'.format(p=path)
   raw,rc=phone.call(label+'-'+str(user)+'-'+str(index),argv+['sh','-c',script],allowed=(0,40))
   result[str(user)+':'+path]=None if rc==40 else {'bytes':len(raw),'sha256':sha(raw)}
 return result

def run(cfg,out):
 r={'schema':'hepta.numeric-instrumentation.test-v2-to-v3-install.v1','passed':False,'test_installed':False,
  'install_attempted':False,'automatic_retry':False,'production_package_reinstalled':False,
  'production_files_modified_by_operator':False,'native_execution_started':False,
  'app_or_ui_input':False,'physical_display_inputs':0,'commands':[]}
 fd=None;phone=None
 try:
  contract=host_contract(cfg,require_installed=False);sig=load_json(checked(cfg['signed_test_result']));apk=sig['actual_signed_apk'];checked(apk)
  need(absent(ROOT/'INSTRUMENTATION-UNKNOWN-CLEANUP.json'),'global NPU cleanup latch unresolved')
  fd=os.open(cfg['lock']['path'],os.O_RDWR|os.O_NOFOLLOW|os.O_CLOEXEC);phone=Phone(cfg,out,fd,r)
  phone.lock_check();fcntl.flock(fd,fcntl.LOCK_EX|fcntl.LOCK_NB);phone.lock_check()
  r['latest_original030_emergency_release']=cfg['latest_release'];r['installed032']=cfg['main_install_result'];r['signed_test_result']=cfg['signed_test_result']
  boot,_=phone.call('boot-before',['cat','/proc/sys/kernel/random/boot_id']);need(boot.decode().strip()==cfg['phone_boot'],'same boot before test upgrade')
  phone.package(PKG,'main032-before',MAIN);phone.package(TEST,'old-test-v2-before',OLD_TEST)
  phone.load_observers();physical,prefs=phone.census('before');access=settings(phone,'accessibility-before');choice=selections(phone,'selection-before')
  r['selection_before']=choice
  binding_before,binding_ref=snapshot(phone,'service-binding-before');before_required(binding_before);r['service_binding_before']=binding_ref
  test_users={}
  for user in [0,10]:
   raw,_=phone.call('test-user-before-'+str(user),['pm','list','packages','--user',str(user),'-U',TEST]);test_users[str(user)]=raw
  verify_inputs(phone,cfg['canonical_candidate'],contract,'staged-before')
  _,prefs_now=phone.census('preinstall',physical);need(prefs_now==prefs,'preferences changed before install')
  need(settings(phone,'accessibility-preinstall')==access and selections(phone,'selection-preinstall')==choice,'settings/selection changed before install')
  phone.package(PKG,'main032-preinstall',MAIN);phone.package(TEST,'old-test-v2-preinstall',OLD_TEST);checked(apk)
  phone.lock_check();need(absent(ROOT/'INSTRUMENTATION-UNKNOWN-CLEANUP.json'),'global NPU cleanup latch before install')
  intent={'schema':'hepta.test-apk-v2-to-v3-once.v1','package':TEST,'user':0,'source_apk_sha256':OLD_TEST,
   'destination_apk':apk,'production_apk_sha256':MAIN,'maximum_install_invocations':1,'automatic_retry':False,
   'latest_original030_emergency_release':cfg['latest_release'],'ordinary_hia_admission':False,'native_execution_requested':False}
  put(out/'INSTALL-INTENT.json',encoded(intent));r.update(install_attempted=True,install_outcome='UNKNOWN_UNTIL_OBSERVED')
  command=install_command(apk);phone.lock_check();phone.admit_call('install-test-v3-stream',command)
  argv=guarded_shell(cfg,command)
  began=time.monotonic()
  with verified_apk_input(apk)as source,(out/'install.stdout').open('xb')as stdout,(out/'install.stderr').open('xb')as stderr:
   child=subprocess.Popen(argv,stdin=source,stdout=stdout,stderr=stderr,start_new_session=True);r['adb_install_transport_pid']=child.pid
   try:child.wait(timeout=150)
   except subprocess.TimeoutExpired:
    r['install_outcome']='UNKNOWN_TRANSPORT_RETAINED';r['install_timed_out']=True
    # Retain this exact original transport; no kill, retry or second install.
    raise
   stdout.flush();stderr.flush();os.fsync(stdout.fileno());os.fsync(stderr.fileno())
  r['install_command']={'argv':argv,'returncode':child.returncode,'elapsed_seconds':time.monotonic()-began,
   'stdout':pin(out/'install.stdout'),'stderr':pin(out/'install.stderr')}
  need(child.returncode==0 and sum(line.strip()==b'Success'for line in(out/'install.stdout').read_bytes().splitlines())==1,'package manager success required')
  r['install_outcome']='PACKAGE_MANAGER_SUCCESS_IDENTITY_UNVERIFIED'
  phone.package(TEST,'new-test-v3-after',TEST_SHA);phone.package(PKG,'main032-after',MAIN);checked(apk)
  for user in [0,10]:
   raw,_=phone.call('test-user-after-'+str(user),['pm','list','packages','--user',str(user),'-U',TEST]);need(raw==test_users[str(user)],'test package user/UID scope changed')
  _,prefs_after=phone.census('after',physical);need(prefs_after==prefs,'test upgrade changed production preferences')
  need(settings(phone,'accessibility-after')==access and selections(phone,'selection-after')==choice,'test upgrade changed accessibility/selection')
  r['selection_after']=choice
  binding_after,binding_ref=snapshot(phone,'service-binding-after');final_required(binding_before,binding_after);r['service_binding_after']=binding_ref
  verify_inputs(phone,cfg['canonical_candidate'],contract,'staged-after')
  boot,_=phone.call('boot-after',['cat','/proc/sys/kernel/random/boot_id']);need(boot.decode().strip()==cfg['phone_boot'],'same boot after test upgrade')
  r.update(passed=True,test_installed=True,install_outcome='TEST_V3_IDENTITY_OBSERVED_AND_COMPLETE_IDLE',
   installed_test_apk_sha256=TEST_SHA,production_apk_unchanged=True,production_preferences_preserved=True,
   accessibility_preserved=True,selection_preserved=True,physical_observation_preserved=True,
   original12_staged_inputs_preserved=True,installed_test_version_code=3,production_apk_sha256=MAIN)
 except BaseException as e:r['error']=type(e).__name__+': '+str(e)
 finally:
  if fd is not None:os.close(fd)
 return r

def main():
 p=argparse.ArgumentParser(description=__doc__);p.add_argument('--input',type=Path,required=True);p.add_argument('--input-sha256',required=True);p.add_argument('--name',required=True)
 modes=p.add_mutually_exclusive_group(required=True);modes.add_argument('--check-host',action='store_true');modes.add_argument('--install-once',action='store_true');a=p.parse_args()
 need(not sys.flags.optimize,'assertions enabled');os.umask(0o077);input_ref=pin(a.input);need(input_ref['sha256']==a.input_sha256,'reviewed exact input required')
 cfg=load_json(a.input.read_bytes());need(re.fullmatch('[a-z][a-z0-9-]{1,79}',a.name)is not None,'fresh bounded operation name')
 out=ROOT/a.name;out.mkdir(mode=0o700,exist_ok=False)
 try:
  if a.check_host:
   host_contract(cfg,require_installed=False);phone=Phone(cfg,out,None,{});phone.load_observers()
   r={'schema':'hepta.test-v3-installer-host-check.v1','passed':True,'phone_operations':0,'actual032_and_original030_emergency_exact_test_v3_bound':True,'frozen_readonly_observers_imported':True}
  else:r=run(cfg,out)
 except BaseException as e:r={'schema':'hepta.test-v3-installer-host-failure.v1','passed':False,'phone_operations':0,'error':type(e).__name__+': '+str(e)}
 r['input']=input_ref;put(out/'RESULT.json',encoded(r));print(json.dumps({'passed':r['passed'],'result':pin(out/'RESULT.json'),'install_attempted':r.get('install_attempted'),'install_outcome':r.get('install_outcome'),'error':r.get('error')}),flush=True)
 return 0 if r['passed'] else 1
if __name__=='__main__':raise SystemExit(main())
