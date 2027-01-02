#!/usr/bin/env python3
"""Prepare reviewed actual034-successor035 signing inputs; no private-key or Phone I/O."""
import argparse,hashlib,json,sys,types
from pathlib import Path
PARENT=Path('/home/qq/hepta-razr-7981e29f-unified034-r1')
TASK=PARENT/'product035-r1'
RELEASE=PARENT/'release568766035-r1'
SIGNER=TASK/'source-signing-r2/sign_hcsn_candidate035.py'
SIGNER_SHA='dd0d5a36d6a7077632edd7c8f1a9d9b8bb5ceb3a5e029f4dca3a24ed1b7ff2d5'
SIGNER_BYTES=15096
SCOPE='ACTUAL034_FRAMEWORK_WINDOW_PRE_NATIVE_HCSN_RECOVERY_AND_TYPED_NULLABLE_FOREIGN_ACTIVITY'

def need(ok,why):
    if not ok:raise RuntimeError(why)

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--build-sha256',required=True)
    parser.add_argument('--verification-sha256',required=True)
    a=parser.parse_args()
    need(sys.flags.isolated==1 and sys.dont_write_bytecode and not sys.flags.optimize,'python3 -I -B required')
    raw=SIGNER.read_bytes()
    need(len(raw)==SIGNER_BYTES and hashlib.sha256(raw).hexdigest()==SIGNER_SHA,'exact035 signer source required')
    s=types.ModuleType('hepta035_signer_helpers');s.__file__=str(SIGNER)
    exec(compile(raw,str(SIGNER),'exec'),s.__dict__)
    evidence={}
    def exact(name,row):
        pin={k:row[k] for k in ('path','bytes','sha256')};s.fixed(pin);evidence[name]=pin;return pin
    def load(name,path,digest):
        pin=s.ref(path);need(pin['sha256']==digest,'reviewed input differs: '+name)
        evidence[name]=pin;return json.loads(s.fixed(pin))
    parent_sign=load('parent034_sign_result',PARENT/'release568766034-r1/sign-r1/RESULT.json',
                     '29526aaff5059de64a64b4dabd487d5cf0af0c42e6591144bbea8185632ed796')
    parent=load('parent034_signing_configuration',PARENT/'release568766034-r1/SIGNING-INPUT.json',parent_sign['input_sha256'])
    need(parent_sign['passed'] is True and parent_sign['signed'] is True
         and parent_sign['certificate_sha256']==s.CERT and parent_sign['original_payload_unchanged'] is True
         and parent_sign['signer_invocations']==1 and parent['application_id']=='org.trillionnium.hepta.local'
         and parent['version_code']==568766034 and parent['certificate_sha256']==s.CERT,
         'same verified installed034 signing lineage required')
    b=load('actual035_build',TASK/'build-r2/BUILD-RESULT.json',a.build_sha256)
    v=load('functional_verification',TASK/'verify-r2/VERIFICATION.json',a.verification_sha256)
    expected_build={'schema':'hepta035.actual034-functional-successor-build.v1','passed':True,
        'package_scope':SCOPE,'version_code':568766035,'version_name':'0.568766035.0-hcsn-local-bg',
        'unsigned_apk_built':True,'signed':False,'installed':False,'phone_operations':0,
        'source_restoration_claimed':False,'business_phone_qualified':False,
        'general_foundation_completion_claimed':False,'new_model_capability_claimed':False}
    need(all(k in b and type(b[k]) is type(x) and b[k]==x for k,x in expected_build.items()),
         'qualified actual035 unsigned build required')
    expected_verification={'schema':'hepta035.actual034-independent-verification.v1','passed':True,
        'package_scope':SCOPE,'version_code':568766035,'version_name':'0.568766035.0-hcsn-local-bg',
        'phone_operations':0,'signed':False,'installed':False,'build_result':evidence['actual035_build'],
        'source_restoration_claimed':False,'business_phone_qualified':False,
        'general_foundation_completion_claimed':False,'new_model_capability_claimed':False,
        'main_original_methods_preserved':True,'prepared_input_overlays_preserved':True,'prepared_input_overlay_count':8,
        'native_and_model_payloads_unchanged':True,'original034_hia_class_bytes_preserved':True,
        'parent034_signature_qualification_revalidated':True,'strict_abi_or_accessor_exemptions':0,
        'modified_existing_methods':11,'added_methods':30,'unchanged_existing_methods':188,
        'added_methods_existing_classes':7,'new_class_method_count':23,
        'removed_private_static_migrated_signatures':4,'public_or_protected_methods_removed':0,
        'unchanged_apk_payloads':51,'candidate_apk_payload_count':54,
        'unchanged_class_entries':2843,'changed_class_entries':7,'added_class_entries':4,'candidate_class_count':2854,
        'original_deadlines_and_watchdogs_preserved':True,'actual_method_inspection_executed_here':True,
        'compiled_manifest_only_version_changed':True,'private_key_or_credential_files_read':False}
    need(all(k in v and type(v[k]) is type(x) and v[k]==x for k,x in expected_verification.items()),
         'actual independent035 qualification required')
    for k in ('builder','input_contract','compiled_jar','production_dex','class_delta','class_abi_closure','dex_hia_closure',
              'json_abi_jar','json_abi_apk','apk_payload_delta','manifest_source','parent034_proof','functional_delivery',
              'functional_method_proof','functional_host_regression'):
        exact('actual035_'+k,b[k])
    for k in ('verifier','input_contract','method_delta'):
        exact('verification_'+k,v[k])
    need(v['candidate_jar']=={k:b['compiled_jar'][k] for k in ('path','bytes','sha256')},
         'verification compiled JAR identity differs')
    method=json.loads(s.fixed(v['method_delta']))
    need(method['schema']=='hepta035.exact-method-and-metadata-qualification.v1' and method['passed'] is True
         and method['unchanged_existing_methods']==188 and method['modified_existing_methods']==11
         and method['added_methods']==30 and method['new_class_methods']==23
         and method['added_methods_existing_classes']==7 and method['removed_private_static_migrated_signatures']==4
         and method['public_or_protected_methods_removed']==0 and method['all_other_class_metadata_preserved'] is True
         and method['phone_operations']==0,'exact inspected035 method migration required')
    apk=exact('actual035_unsigned_apk',b['apk'])
    need(apk==v['candidate_apk'],'verification APK differs')
    payload=s.inventory(apk['path'])
    need(payload==v['payload_manifest'] and len(payload)==54,'qualified unsigned payload differs')
    need(payload.get('assets/hcsn/hcsn-razr-edit1.weights.bin')=={'bytes':16432,'sha256':s.WEIGHT_SHA},
         'unchanged034 weights required')
    for pin in parent['tools'].values():s.fixed(pin)
    evidence['signer_source']=s.ref(SIGNER);evidence['signing_preparer']=s.ref(Path(__file__).resolve())
    value={k:parent[k] for k in ('application_id','certificate_sha256','key_alias','private_key','tool_roots','tools')}
    value.update(schema='hepta.hcsn035.functional-android-signing-input.v1',version_code=568766035,
        version_name='0.568766035.0-hcsn-local-bg',output_dir=str(RELEASE/'sign-r1'),unsigned_apk=apk,evidence=evidence,
        qualification_ready=True,current_qualification_scope='ACTUAL_HOST_METHOD_AND_APK_VERIFICATION_PHONE_PENDING',
        package_scope=SCOPE,source_restoration_claimed=False,general_foundation_completion_claimed=False,
        business_phone_qualified=False,new_model_capability_claimed=False,current_device_idle_not_revalidated_here=True,
        installer_original_live_idle_guards_required=True,instrumentation_unknown_cleanup_latch_must_be_absent_before_phone_mutation=True)
    need(not RELEASE.exists(),'fresh035 release directory required');RELEASE.mkdir(mode=0o700)
    s.publish(RELEASE/'APK-PAYLOAD.json',payload);value['payload_manifest']=s.ref(RELEASE/'APK-PAYLOAD.json')
    s.publish(RELEASE/'SIGNING-INPUT.json',value)
    result={'schema':'hepta035.actual034-signing-preparation.v1','passed':True,
        'signing_input':s.ref(RELEASE/'SIGNING-INPUT.json'),'signer_source':s.ref(SIGNER),
        'functional_verification':evidence['functional_verification'],'unsigned_apk':apk,
        'phone_operations':0,'private_key_read':False,'credentials_extracted':False,'signed':False,
        'business_phone_qualified':False,'current_live_idle_verified':False}
    s.publish(RELEASE/'PREPARATION-RESULT.json',result);print(json.dumps(result))
    return 0
if __name__=='__main__':raise SystemExit(main())
