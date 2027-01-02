#!/usr/bin/env python3
"""HOST-only actual032 binding and input preparation. No phone/subprocess."""
from pathlib import Path
import hashlib,json,subprocess,sys
HERE=Path(__file__).resolve().parent
BASE=HERE.parent/'instrumentation-owner-operator-source-r3'
def encoded(value):return(json.dumps(value,indent=2,sort_keys=True)+'\n').encode()
def pin(path):
 raw=path.read_bytes();return{'path':str(path),'bytes':len(raw),'sha256':hashlib.sha256(raw).hexdigest()}
def main():
 out=HERE/'actual-binding-r1';out.mkdir(mode=0o700,exist_ok=False)
 sys.dont_write_bytecode=True;sys.path[:0]=[str(HERE),str(BASE)]
 calls=[];checks=[];refusals=[]
 old_popen=subprocess.Popen;old_argv=sys.argv
 def blocked(*args,**kwargs):
  calls.append(repr(args));raise RuntimeError('HOST binding forbids subprocess')
 subprocess.Popen=blocked
 result={'schema':'hepta.numeric032.actual-install-binding.v1','passed':False,'phone_operations':0,
  'native_executions':0,'test_v3_installed_by_this_job':False,'numeric_execution_ready':False,
  'original_numeric_contract_changed':False,'scope':'HOST binding only; root retains all phone scheduling'}
 try:
  import admission032 as a
  import wireless_transport as w
  import prepare_operator_input as prepare
  import operator_common as common
  def need(ok,name):
   if not ok:raise RuntimeError(name)
   checks.append(name)
  def reject(name,fn,text):
   try:fn()
   except RuntimeError as error:
    need(text in str(error),name+': exact refusal');refusals.append({'name':name,'error':str(error)})
   else:raise RuntimeError(name+': accepted')
  prior=json.loads((HERE/'source-check-r1/RESULT.json').read_bytes())
  need(pin(HERE/'source-check-r1/RESULT.json')['sha256']=='4d646b1586509cc2cf768064e6c37d09e72df10d9110b031fb13f5b953dde121'
   and prior['passed']is True and prior['subprocess_calls']==[],'actual prior narrow transport/source checks retained')
  before=(HERE/'source-check-r1/admission032.py').read_text()
  expected=before.replace("MAIN032 = '7b12bdeb85afb65175d817ae82ad7d62e8986b5562f7be5f2f943a2102721905'\n",
   "MAIN032 = '7b12bdeb85afb65175d817ae82ad7d62e8986b5562f7be5f2f943a2102721905'\nINSTALL_RESULT = {\n    'path': '/home/qq/hepta-razr-daf91a-20261231/release022/release568766032-r1/install-functional032-r1/RESULT.json',\n    'bytes': 207423, 'sha256': 'acafe974f91587f92654cf65a064f5d01cb861e15692cfcfd6e5608bb98a5293'}\n")
  expected=expected.replace("    ref = required_reference(cfg, 'main_install_result')\n    transition",
   "    ref = required_reference(cfg, 'main_install_result')\n    need(ref == INSTALL_RESULT, 'exact actual completed032 installation receipt')\n    transition")
  need((HERE/'admission032.py').read_text()==expected,'only actual032 reference and exact-ref requirement changed')
  reject('sign receipt is not installed032',lambda:a.install032({'main_install_result':a.SIGN032}),
   'exact actual completed032 installation receipt')
  wrong=dict(a.INSTALL_RESULT);wrong['sha256']='0'*64
  reject('changed installed032 bytes',lambda:a.install032({'main_install_result':wrong}),
   'exact actual completed032 installation receipt')
  wrong_release=dict(a.RECOVERY_RESULT);wrong_release['sha256']='0'*64
  reject('changed original recovery bytes',lambda:a.emergency_proof({'latest_release':wrong_release}),
   'only the actual final original Calculator archive')
  authority={'schema':'hepta.same-owner-qualification-authority032-wireless.v1',
   'main_apk_sha256':a.MAIN032,'main_install_result':a.INSTALL_RESULT,'latest_release':a.RECOVERY_RESULT,
   'controller':a.OBSERVER,'guard':a.GUARD,'transport':w.TRANSPORT,'emergency_consumer':a.RECOVERY_CONSUMER}
  authority_path=out/'ACTUAL032-INSTALL-AUTHORITY.json';authority_path.write_bytes(encoded(authority))
  target=HERE.parent/'OWNER-OPERATOR032-WIRELESS.INSTALL.private.json'
  sys.argv=[str(HERE/'prepare_operator_input.py'),'--authority',str(authority_path),'--authority-sha256',pin(authority_path)['sha256'],
   '--out',str(target),'--for-install']
  need(prepare.main()==0,'full unchanged native/test/staging and actual032/recovery HOST contract accepted')
  cfg=json.loads(target.read_bytes())
  need(cfg['main_install_result']==a.INSTALL_RESULT and cfg['latest_release']==a.RECOVERY_RESULT
   and cfg['transport']==w.TRANSPORT and cfg['serial']==w.SERIAL,'prepared input retains exact real authority and transport')
  transition=json.loads(common.checked(a.INSTALL_RESULT))
  summary={key:transition[key]for key in('schema','passed','installed','install_attempted','mode','install_outcome',
   'identity_before','identity_after','main_screen_observation_preserved','other_preferences_preserved',
   'accessibility_settings_preserved','accessibility_binding_verified','runtime_config_preserved','selection_preserved',
   'runtime_migrated','runtime_migration_attempted','automatic_retry','package_data_cleared','signed_apk')}
  summary['original_result']=a.INSTALL_RESULT
  (out/'ACTUAL032-INSTALL-SUMMARY.json').write_bytes(encoded(summary))
  need(not calls,'no subprocess or phone dispatch')
  rows=[]
  for path in sorted(HERE.glob('*.py')):
   compile(path.read_bytes(),str(path),'exec');r=pin(path);rows.append({'name':path.name,'bytes':r['bytes'],'sha256':r['sha256']})
  manifest={'schema':'hepta.numeric032.wireless-overlay.v1',
   'original_r3_manifest_sha256':'260f63fefe2a8a80ccb4d5e6e1b5b242efe7278f9c525c2d4cd88a998fa15219',
   'native_jni_sdk_or_test_apk_rebuilt':False,'sources':rows}
  (out/'SOURCE-MANIFEST.json').write_bytes(encoded(manifest))
  result.update(passed=True,actual032_install_bound=True,actual_original030_recovery_bound=True,
   install_authority=pin(authority_path),install_input=pin(target),source_manifest=pin(out/'SOURCE-MANIFEST.json'),
   original_installer_result=a.INSTALL_RESULT,original_recovery_result=a.RECOVERY_RESULT,
   installer_only_input=True,installed_test_v3_result_still_required=True)
 except BaseException as error:result['error']=type(error).__name__+': '+str(error)
 finally:subprocess.Popen=old_popen;sys.argv=old_argv
 result.update(checks=checks,expected_refusals=refusals,subprocess_calls=calls)
 (out/'RESULT.json').write_bytes(encoded(result))
 print(json.dumps({'passed':result['passed'],'result':pin(out/'RESULT.json'),'source_manifest':result.get('source_manifest'),
  'install_input':result.get('install_input'),'error':result.get('error')}),flush=True)
 return 0 if result['passed']else 1
if __name__=='__main__':raise SystemExit(main())
