#!/usr/bin/env python3
"""Narrow HOST-only source, transport and admission checks. No phone dispatch."""
from pathlib import Path
import argparse, ast, copy, hashlib, json, re, subprocess, sys
HERE=Path(__file__).resolve().parent
BASE=HERE.parent/'instrumentation-owner-operator-source-r3'
R4=HERE.parent/'instrumentation-owner-operator-source-r4'
BASE_SHA='260f63fefe2a8a80ccb4d5e6e1b5b242efe7278f9c525c2d4cd88a998fa15219'
def encoded(value):return (json.dumps(value,indent=2,sort_keys=True)+'\n').encode()
def pin(path):
 raw=path.read_bytes()
 return {'path':str(path),'bytes':len(raw),'sha256':hashlib.sha256(raw).hexdigest()}
def main():
 p=argparse.ArgumentParser(description=__doc__);p.add_argument('--name',required=True);args=p.parse_args()
 if not re.fullmatch(r'source-check-r[0-9]+',args.name):raise RuntimeError('dedicated source-check output required')
 out=HERE/args.name;out.mkdir(mode=0o700,exist_ok=False)
 checks=[];refusals=[];subprocess_calls=[]
 def check(ok,label):
  if not ok:raise RuntimeError(label)
  checks.append(label)
 def reject(label,call,fragment):
  try:call()
  except RuntimeError as error:
   check(fragment in str(error),label+': exact refusal');refusals.append({'name':label,'error':str(error)})
  else:raise RuntimeError(label+': unexpectedly accepted')
 original_popen=subprocess.Popen
 def blocked(*a,**k):
  subprocess_calls.append({'argv':repr(a),'kwargs':list(k)})
  raise RuntimeError('HOST source test forbids subprocess')
 subprocess.Popen=blocked
 result={'schema':'hepta.numeric032.wireless-source-check.v1','passed':False,'execution_ready':False,
  'phone_operations':0,'native_executions':0,'native_jni_sdk_or_test_apk_rebuilt':False,'legacy_suite_repeated':False}
 try:
  raw=(BASE/'SOURCE-MANIFEST.json').read_bytes();check(hashlib.sha256(raw).hexdigest()==BASE_SHA,'frozen r3 manifest exact')
  basis=json.loads(raw)
  for row in basis['sources']:
   if str(row.get('path','')).endswith('.py'):
    path=Path(row['path']);check(path.parent==BASE and pin(path)==row,'frozen helper: '+path.name)
  source_paths=sorted(HERE.glob('*.py'))
  for path in source_paths:compile(path.read_bytes(),str(path),'exec')
  check(bool(source_paths),'all overlay Python sources compile')
  sys.dont_write_bytecode=True;sys.path[:0]=[str(HERE),str(BASE)]
  import wireless_transport as w
  import admission032 as a
  import recovery_protocol as rp
  check(w.TEST_APK['sha256']==rp.TEST_SHA,'same signed test-v3 ABI identity')
  cfg={'schema':'hepta.same-owner-qualification-operator032-wireless.v1','root':str(HERE.parent),
   'adb':w.ADB,'serial':w.SERIAL,'phone_boot':w.BOOT,'transport':copy.deepcopy(w.TRANSPORT),'main_apk_sha256':a.MAIN032}
  original=['run-as','org.trillionnium.hepta.local','sh','-c','printf %s "a b"'];argv=w.guarded_shell(cfg,original)
  check(argv[:5]==[w.ADB,'-s',w.ENDPOINT,'shell','-T']and w.ENDPOINT!=w.SERIAL,'separate fixed endpoint and hardware serial')
  import shlex
  check(argv[5]==w.GUARD_PREFIX+shlex.join(original)and'getprop ro.serialno'in argv[5]
   and'/proc/sys/kernel/random/boot_id'in argv[5]and'; exec 'in argv[5],'same-call serial and boot before original command')
  for key,bad in [('serial',w.ENDPOINT),('phone_boot','wrong-boot'),('adb','/tmp/adb')]:
   changed=copy.deepcopy(cfg);changed[key]=bad
   reject('wrong '+key,lambda changed=changed:w.guarded_shell(changed,original),'exact wireless endpoint')
  changed=copy.deepcopy(cfg);changed['transport']['endpoint']='192.168.0.4:45001'
  reject('wrong endpoint',lambda:w.guarded_shell(changed,original),'exact wireless endpoint')
  install=w.install_command(w.TEST_APK)
  check(install==['cmd','package','install','-t','-r','--user','0','--pkg',w.TEST,'-S','541276','-'],
   'standard PackageManager stdin install limited to test-v3')
  install_argv=w.guarded_shell(cfg,install)
  check(len(install_argv[-1].encode())<2048 and install_argv[-1].startswith(w.GUARD_PREFIX),
   'test installation uses same-call identity guard and no inline APK')
  reject('production APK cannot enter test installer',lambda:w.install_command(a.SIGNED032),'only the unchanged signed test-v3')
  with w.verified_apk_input(w.TEST_APK)as stream:
   check(stream.tell()==0 and len(stream.read())==541276,'actual signed test-v3 descriptor supplies stdin')
  def function(path,name):
   found=[node for node in ast.walk(ast.parse(path.read_bytes()))if isinstance(node,(ast.FunctionDef,ast.AsyncFunctionDef))and node.name==name]
   if len(found)!=1:raise RuntimeError('unique source function required: '+path.name+':'+name)
   return ast.dump(found[0],include_attributes=False)
  for file,names in [('operator_common.py',['absent','lock_check','admit_call']),
   ('install_test_v3.py',['selections']),
   ('run_qualification.py',['native_binding','numeric_qualified','collect','original_exit','latch']),
   ('recover_owner.py',['admit_call','observe','publish'])]:
   for name in names:
    check(function(HERE/file,name)==function(BASE/file,name),'unchanged contract: '+file+':'+name)
  current=(HERE/'qualification_contract.py').read_text();old=(R4/'qualification_contract.py').read_text()
  start=" need(cfg['native_build']['sha256']==BUILD_SHA"
  check(current[current.index(start):]==old[old.index(start):],'entire original r4 native/test/twelve-input contract retained')
  check(rp.SELF=={'old11':'16da751d17ed40d60cddb6a3c0c3d7413e6447598d599c3d4a21871e26255cf3',
   'grouped6':'8954473d5002031d5f90f7298e9ce9c5a31cd44b3d6a18fdaf74a5b7e95eb8a7'},'actual same-owner r6 DSO identities unchanged')
  for path in [HERE/'operator_common.py',HERE/'install_test_v3.py']:
   check('argv=guarded_shell('in path.read_text(),'guarded Popen source: '+path.name)
  installer=(HERE/'install_test_v3.py').read_text()
  check('stdin=source'in installer and'verified_apk_input(apk)'in installer and"'install','-t'"not in installer,
   'only verified-descriptor installation path')
  reject('missing actual032 installation',lambda:a.admit(cfg),'PENDING_ACTUAL_EVIDENCE: main_install_result')
  placeholder={'path':'/not-present','bytes':1,'sha256':'0'*64}
  changed=copy.deepcopy(cfg);changed['main_install_result']=placeholder
  reject('missing actual recovery',lambda:a.admit(changed),'PENDING_ACTUAL_EVIDENCE: latest_release')
  changed=copy.deepcopy(cfg);changed['main_apk_sha256']=a.MAIN030
  reject('actual030 cannot be relabeled032',lambda:a.admit(changed),'dedicated actual032 numeric operator contract')
  for name,path in [('old general release','/home/qq/hepta-razr-d1b5e200-controller030-r1/cleanup-envelope030-r1/observation-1798848306842326880/STATE-AFTER.json'),
   ('original failed signal','/home/qq/hepta-razr-d1b5e200-controller030-readonly-r1/calculator-orphan1057-emergency-r1/SIGNAL-RESULT.json')]:
   changed=copy.deepcopy(cfg);changed['latest_release']={**placeholder,'path':path}
   reject(name,lambda changed=changed:a.emergency_proof(changed),'only the actual final original Calculator archive')
  exact=copy.deepcopy(cfg);exact.update(latest_release=a.RECOVERY_RESULT,emergency_consumer=a.RECOVERY_CONSUMER)
  proof=a.emergency_proof(exact)
  check(proof['final_result']==a.RECOVERY_RESULT and proof['verified_file_references']==78,
   'actual original r4 recovery pure consumer with 78 immutable references')
  (out/'ACTUAL-RECOVERY-PROOF.json').write_bytes(encoded(proof))
  check(not subprocess_calls,'no subprocess or phone dispatch')
  pending={'schema':'hepta.same-owner-qualification-authority032-wireless.v1','main_apk_sha256':a.MAIN032,
   'main_install_result':None,'latest_release':a.RECOVERY_RESULT,'controller':a.OBSERVER,'guard':a.GUARD,
   'transport':w.TRANSPORT,'emergency_consumer':a.RECOVERY_CONSUMER}
  (out/'PENDING-AUTHORITY.json').write_bytes(encoded(pending))
  manifest={'schema':'hepta.numeric032.wireless-overlay.v1','original_r3_manifest_sha256':BASE_SHA,
   'native_jni_sdk_or_test_apk_rebuilt':False,
   'sources':[{'name':path.name,'bytes':pin(path)['bytes'],'sha256':pin(path)['sha256']}for path in source_paths]}
  (out/'SOURCE-MANIFEST.json').write_bytes(encoded(manifest))
  result.update(passed=True,source_manifest=pin(out/'SOURCE-MANIFEST.json'),pending_authority=pin(out/'PENDING-AUTHORITY.json'),
   actual_recovery_proof=pin(out/'ACTUAL-RECOVERY-PROOF.json'))
 except BaseException as error:result['error']=type(error).__name__+': '+str(error)
 finally:subprocess.Popen=original_popen
 result.update(checks=len(checks),check_names=checks,expected_refusals=refusals,subprocess_calls=subprocess_calls)
 (out/'RESULT.json').write_bytes(encoded(result))
 print(json.dumps({'passed':result['passed'],'result':pin(out/'RESULT.json'),'source_manifest':result.get('source_manifest'),
  'checks':len(checks),'refusals':len(refusals),'error':result.get('error'),'execution_ready':False}),flush=True)
 return 0 if result['passed']else 1
if __name__=='__main__':raise SystemExit(main())
