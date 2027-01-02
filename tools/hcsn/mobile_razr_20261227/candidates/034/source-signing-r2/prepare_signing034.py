#!/usr/bin/env python3
"""Prepare exact functional034 signing inputs; no credential extraction or device I/O."""
import argparse,hashlib,json,sys,types
from pathlib import Path
ROOT=Path('/home/qq/hepta-razr-daf91a-20261231/release022')
TASK=Path('/home/qq/hepta-razr-7981e29f-unified034-r1')
RELEASE=TASK/'release568766034-r1'
SIGNER=TASK/'source-signing-r1/sign_hcsn_candidate034.py'
SIGNER_SHA='161a89487c3d618db3db63b94b69ed6666808575b0aeefe858ffae4b7356022a'
SCOPE='FUNCTIONAL_SELECTED_HISTORY_SCOPE_AND_HIA_OWNER'

def need(ok,why):
    if not ok:raise RuntimeError(why)

def main():
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--build-sha256',required=True);parser.add_argument('--verification-sha256',required=True);a=parser.parse_args()
    need(sys.flags.isolated==1 and sys.dont_write_bytecode and not sys.flags.optimize,'python3 -I -B required')
    raw=SIGNER.read_bytes();need(len(raw)==13990 and hashlib.sha256(raw).hexdigest()==SIGNER_SHA,'exact034 signer required')
    s=types.ModuleType('hepta034_original_signer_helpers');s.__file__=str(SIGNER);exec(compile(raw,str(SIGNER),'exec'),s.__dict__)
    evidence={}
    def exact(name,row):
        pin={k:row[k] for k in ('path','bytes','sha256')};s.fixed(pin);evidence[name]=pin;return pin
    def load(name,path,digest):
        pin=s.ref(path);need(pin['sha256']==digest,'reviewed input differs: '+name)
        evidence[name]=pin;return json.loads(s.fixed(pin))
    parent_sign=load('parent032_sign_result',ROOT/'release568766032-r1/sign-r1/RESULT.json','325629b120aad81592f81e387b901980736344820bf144d2fcee8a575f2453cc')
    parent=load('parent032_signing_configuration',ROOT/'release568766032-r1/SIGNING-INPUT.json',parent_sign['input_sha256'])
    b=load('actual034_build',TASK/'build-r1/BUILD-RESULT.json',a.build_sha256)
    v=load('functional_verification',TASK/'verify-r2/VERIFICATION.json',a.verification_sha256)
    need(b['schema']=='hepta.034.functional-selected-history-scope-build.v1' and b['passed'] is True and b['package_scope']==SCOPE
         and b['version_code']==568766034 and b['unsigned_apk_built'] is True and b['signed'] is False and b['installed'] is False
         and b['phone_operations']==0 and b['source_restoration_claimed'] is False and b['business_phone_qualified'] is False,'qualified functional034 build required')
    need(v['schema']=='hepta.034.selected-history-scope-independent-verification.v1' and v['passed'] is True
         and v['package_scope']==SCOPE and v['version_code']==568766034 and v['phone_operations']==0
         and v['build_result']==evidence['actual034_build'] and v['source_restoration_claimed'] is False
         and v['business_phone_qualified'] is False and v['general_foundation_completion_claimed'] is False
         and v['main_original_methods_preserved'] is True and v['prepared_input_overlays_preserved'] is True
         and v['prepared_input_overlay_count']==8 and v['native_and_model_payloads_unchanged'] is True
         and v['strict_abi_or_accessor_exemptions']==0 and v['modified_existing_methods']==3 and v['added_methods']==1
         and v['unchanged_existing_methods']==331 and v['unchanged_apk_payloads']==51
         and v['unchanged_class_entries']==2837 and v['changed_class_entries']==2
         and v['added_class_entries']==11 and v['new_class_method_count']>0 and v['old032_readonly_lifecycle_preserved'] is True
         and v['old029_async_scope_preserved'] is True and v['original_deadlines_and_watchdogs_preserved'] is True
         and v['actual_method_inspection_executed_here'] is True and v['compiled_manifest_only_version_changed'] is True,
         'actual independent functional034 verification required')
    for k in ('builder','input_contract','compiled_jar','production_dex','class_delta','class_abi_closure','dex_hia_closure',
              'json_abi_jar','json_abi_apk','apk_payload_delta','manifest_source','parent032_proof','functional_delivery',
              'functional_method_proof','functional_host_regression'):
        exact('actual034_'+k,b[k])
    for k in ('verifier','input_contract','method_delta','hia_method_audit'):
        exact('verification_'+k,v[k])
    method_delta=json.loads(s.fixed(v['method_delta']))
    need(method_delta['passed'] is True and method_delta['new_class_count']==11 and method_delta['new_class_method_count']==v['new_class_method_count'], 'new-class inspection count differs')
    apk=exact('actual034_unsigned_apk',b['apk']);need(apk==v['candidate_apk'],'verification APK differs')
    payload=s.inventory(apk['path']);need(payload==v['payload_manifest'] and len(payload)==54,'qualified unsigned payload differs')
    need(parent['application_id']=='org.trillionnium.hepta.local' and parent['certificate_sha256']==s.CERT
         and parent_sign['passed'] is True and parent_sign['certificate_sha256']==s.CERT,'same original certificate lineage required')
    for pin in parent['tools'].values():s.fixed(pin)
    evidence['signer_source']=s.ref(SIGNER);evidence['signing_preparer']=s.ref(Path(__file__).resolve())
    value={k:parent[k] for k in ('application_id','certificate_sha256','key_alias','private_key','tool_roots','tools')}
    value.update(schema='hepta.hcsn034.functional-android-signing-input.v1',version_code=568766034,
        version_name='0.568766034.0-hcsn-local-bg',output_dir=str(RELEASE/'sign-r1'),unsigned_apk=apk,evidence=evidence,
        qualification_ready=True,current_qualification_scope='ACTUAL_HOST_FUNCTIONAL_METHOD_AND_APK_VERIFICATION_PHONE_PENDING',
        package_scope=SCOPE,source_restoration_claimed=False,general_foundation_completion_claimed=False,
        business_phone_qualified=False,current_device_idle_not_revalidated_here=True,
        installer_original_live_idle_guards_required=True,instrumentation_unknown_cleanup_latch_must_be_absent_before_phone_mutation=True)
    need(not RELEASE.exists(),'fresh034 release directory required');RELEASE.mkdir(mode=0o700)
    s.publish(RELEASE/'APK-PAYLOAD.json',payload);value['payload_manifest']=s.ref(RELEASE/'APK-PAYLOAD.json')
    s.publish(RELEASE/'SIGNING-INPUT.json',value)
    result={'schema':'hepta.034.functional-signing-preparation.v1','passed':True,'signing_input':s.ref(RELEASE/'SIGNING-INPUT.json'),
        'signer_source':s.ref(SIGNER),'functional_verification':evidence['functional_verification'],'unsigned_apk':apk,
        'phone_operations':0,'private_key_read':False,'credentials_extracted':False,'signed':False,
        'business_phone_qualified':False,'current_live_idle_verified':False}
    s.publish(RELEASE/'PREPARATION-RESULT.json',result);print(json.dumps(result))
    return 0
if __name__=='__main__':raise SystemExit(main())
