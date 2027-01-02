"""Actual032 admission and unchanged r4 native/test/staging contracts."""
import shlex
from operator_common import need,checked,PKG,TEST
from recovery_protocol import SELF,TEST_SHA,decode as _decode
from dual_root_contract import host_alias_contract
from admission032 import ROOT,MAIN032 as MAIN,admit
STAGE_MAIN='dd2848d9c394215dfc5b36f700cd287d63047f77d4f6b2959fbffd125a15d6c8'
BUILD_SHA='eb0fe3b3c49e3046d3a72be0303a1d7a85b35574547f68226d2047338ffd19e1'
SIGN_SHA='89ba8387c2601f7d22d1b30369c342b07b70937edd69bf76031a42a44ba0cc08'
CERT='202d00f853589c753069189086e0c76cb308d11745c33e70200985e4de3129d5'
KEYS=('mode','native_dir','dsp_dir','fixture','phone_reference','deadline_boottime_ns','nonce','self_sha256','output_dir','expected_uid','events_per_case','target_apk_sha256','instrumentation_apk_sha256','preflight_only')
def decode(raw):return _decode(raw,maximum=2097152)
def host_contract(cfg,require_installed=True):
 authority,original_recovery,transition=admit(cfg)
 need(cfg['native_build']['sha256']==BUILD_SHA,'actual same-owner r6 native build')
 build=decode(checked(cfg['native_build']));need(build['passed'] is True,'r6 build passed')
 outputs={x['mode']:x for x in build['outputs']if x.get('mode')in SELF}
 need(set(outputs)==set(SELF),'two original numeric modes')
 for mode,row in outputs.items():
  need(row['sha256']==SELF[mode],'same-owner probe DSO pin');checked({k:row[k]for k in ('path','bytes','sha256')})
 need(cfg['signed_test_result']['sha256']==SIGN_SHA,'actual version3 signature result')
 signed=decode(checked(cfg['signed_test_result']))
 need(signed['passed'] is True and signed['signed'] is True and signed['version_code']==3 and signed['product']==TEST and
  signed['target_package']==PKG and signed['certificate_sha256']==CERT and signed['actual_signed_apk']['sha256']==TEST_SHA and
  signed['original_payload_unchanged'] is True,'actual original-signed test-v3 identity');checked(signed['actual_signed_apk'])
 need(cfg['resolved_pre_native']['sha256']=='bbf87831091049357f9a1e5b9769caadb08586c833d7ce79980b47e085f83c46','original explicit pre-native resolution')
 checked(cfg['resolved_pre_native'])
 need(cfg['stage_result']['sha256']=='9a1176b946afed012efe603cbb4b3267f753de69b553f186b047474b4a08ccfd' and
  cfg['staged_inputs']['sha256']=='cde47b21faf4e6b796ed4be5000fa480ca59bada6860a9cd60f942c1980cea82','original twelve-input staging records')
 stage=decode(checked(cfg['stage_result']));contract=decode(checked(cfg['staged_inputs']))
 need(stage['passed'] is True and stage['canonical_candidate']==cfg['canonical_candidate'] and
  contract['expected_target_apk_sha256']==STAGE_MAIN and contract['atol']==3e-5 and contract['rtol']==3e-5 and
  contract['old_custom_is_actual_signed_027_028_baseline'] is True,'unchanged historical028 stage and exact numeric contract')
 host_alias_contract(cfg)
 need(cfg['dualroot_success_result']['sha256']=='5ed796401438fd1923ba353aaddc8ada6e26d2aa7a2174b19cfd1f10deb7a0bb' and
  cfg['dualroot_success_observation']['sha256']=='970e8621c8566bf3038260b25deda6ca70c4a1e9b38224b58da6f3d78b10e290','actual completed dual-root Java observation')
 prior=decode(checked(cfg['dualroot_success_result']));observed=decode(checked(cfg['dualroot_success_observation']))
 need(prior['passed'] is True and prior['java_observation']==cfg['dualroot_success_observation'] and observed['passed'] is True and
  observed['phase']=='preflight_complete' and observed['preflight_only'] is True and observed['numeric_suite_executed'] is False,'actual Java-only dual-root completion')
 for k in ('probe_load_attempted','probe_loaded','native_entered','native_returned'):need(observed[k] is False,'historical Java-only boundary')
 if require_installed:
  need(authority['test_v3_install_result']==cfg['test_v3_install_result'],'reviewed actual test-v3 installation')
  installed=decode(checked(cfg['test_v3_install_result']))
  need(installed['schema']=='hepta.numeric-instrumentation.test-v2-to-v3-install.v1' and installed['passed'] is True and
   installed['test_installed'] is True and installed['installed_test_version_code']==3 and installed['installed_test_apk_sha256']==TEST_SHA and
   installed['production_apk_sha256']==MAIN and installed['native_execution_started'] is False and installed['accessibility_preserved'] is True,'actual completed test-v3-only installation')
 return contract
def verify_inputs(phone,candidate,contract,label):
 rows=contract['six_vendor_libraries']+sum(contract['custom_libraries_by_mode'].values(),[])+contract['fixtures']
 need(len(rows)==12,'twelve original stage inputs');paths=[candidate+'/'+x['relative_path']for x in rows]
 raw,_=phone.runas(label+'-hashes',['sha256sum']+paths,timeout=45);lines=raw.decode().splitlines();need(len(lines)==12,'complete twelve hashes')
 for line,row,path in zip(lines,rows,paths):need(line.split()==[row['sha256'],path],'input changed: '+path)
 raw,_=phone.runas(label+'-metadata',['stat','-c','%n|%s|%u|%a|%h']+paths);lines=raw.decode().splitlines();need(len(lines)==12,'complete twelve metadata')
 for line,row,path in zip(lines,rows,paths):need(line.split('|')==[path,str(row['bytes']),'10481','444','1'],'input UID/mode/link/size')
def no_outputs(phone,output,label):
 phone.runas(label,['sh','-c','if [ -e '+shlex.quote(output)+' ] || [ -L '+shlex.quote(output)+' ] || [ -e '+shlex.quote(output+'.native.log')+' ] || [ -L '+shlex.quote(output+'.native.log')+' ]; then exit 45; fi'])
