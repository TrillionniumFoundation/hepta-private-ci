#!/usr/bin/python3
"""Public configurable template of the actual 027 signing preparer.

This template is not the byte-identical executed production source. It requires
the operator's private environment binding and the original byte-pinned evidence.
It prepares HOST files only; it does not sign, install or contact a phone.
"""
import argparse
import hashlib
import json
from pathlib import Path
import sys
import types

parser=argparse.ArgumentParser(description=__doc__)
parser.add_argument('--environment',type=Path,required=True,
    help='Absolute path to the operator-reviewed private environment JSON')
args=parser.parse_args()
if not args.environment.is_absolute():
    raise ValueError('absolute private environment path required')
environment=json.loads(args.environment.read_text(encoding='utf-8'))
required_environment={'release_root','recovery_session_relative','release_entry',
    'runtime_entry','failed_task_id'}
if type(environment) is not dict or set(environment)!=required_environment:
    raise ValueError('exact private environment fields required')
if any(type(value) is not str or not value for value in environment.values()):
    raise ValueError('nonempty private environment strings required')
ROOT=Path(environment['release_root'])
if not ROOT.is_absolute():
    raise ValueError('absolute release root required')
for field in ('recovery_session_relative','release_entry','runtime_entry'):
    relative=Path(environment[field])
    if relative.is_absolute() or '..' in relative.parts or str(relative)=='.':
        raise ValueError('relative private evidence path required: '+field)
if len(environment['failed_task_id'])!=32 or any(c not in '0123456789abcdef' for c in environment['failed_task_id']):
    raise ValueError('original hexadecimal failed task identity required')
RELEASE=ROOT/'release568766027-r1'
SIGNER=ROOT/'sign_hcsn_candidate027.py'
SIGNER_SHA='e98c03b02903d69136c4fae68fd39a4ab113ec4d7449f584db364b10aebc9b24'
SESSION=ROOT/environment['recovery_session_relative']
ENTRY=SESSION/environment['release_entry']
STATE_SHA='da38973bc7a954fce396a339ec073fc9687c8829325c0ae26b17e1ce5b8b66c2'

def need(ok,label):
    if not ok: raise RuntimeError(label)

need(sys.flags.isolated==1 and sys.dont_write_bytecode and not sys.flags.optimize,'python3 -I -B required')
raw=SIGNER.read_bytes()
need(len(raw)==12157 and hashlib.sha256(raw).hexdigest()==SIGNER_SHA,'exact signer required')
s=types.ModuleType('hepta027_signer_helpers');s.__file__=str(SIGNER)
exec(compile(raw,str(SIGNER),'exec'),s.__dict__)
need(s.ref(SIGNER)['sha256']==SIGNER_SHA,'stable canonical signer')
evidence={}

def load(name,path,digest=None,size=None):
    raw=s.read_regular(path)
    need(digest is None or s.sha(raw)==digest,'hash: '+name)
    need(size is None or len(raw)==size,'length: '+name)
    evidence[name]={'path':str(path),'bytes':len(raw),'sha256':s.sha(raw)}
    return json.loads(raw)

def exact_ref(name,row):
    pin={k:row[k] for k in ('path','bytes','sha256')}
    s.fixed(pin);evidence[name]=pin
    return pin

parent=load('parent026_signing_input',ROOT/'release568766026-r1/SIGNING-INPUT.json',
    'f9de8cfb5353b03036d2463267cfcbac2233e6afa0f2c515938a6758e05611d2',23171)
build=load('actual027_build',ROOT/'continuation028-apk-build-r5/BUILD-RESULT.json',
    'b66c2aa1f758ba786d3d820358bf2a02ab36eb09a814a17b1ae9848758350736',219661)
audit=load('actual027_audit',ROOT/'continuation028-apk-r5-audit-r2-a1/evidence/VERIFICATION.json',
    'a3eec526683ca40cdaf37f0a57c97564afd623e9d83ea5a56f5f5110589edf04',3184)
need(build['passed'] is True and build['unsigned_apk_built'] is True
    and build['version_code']==568766027 and build['version_name']=='0.568766027.0-hcsn-local-bg'
    and build['minimum_android_api']==31 and build['signed'] is False and build['installed'] is False
    and build['phone_operations']==0 and build['package_scope']=='TRANSITION_INTEGRATION_ONLY'
    and build['original_inputs_unchanged'] is True,'actual transition build')
need(audit['schema']=='hepta.027-actual-unsigned-byte-audit.v1'
    and audit['verification_passed'] is True and audit['actual_commands_with_raw_streams_verified']==9
    and audit['runtime_library_bytes_rehashed']==8 and audit['original_inputs_unchanged'] is True
    and audit['actual_linked_jni_and_packaged_jni_identical'] is True
    and audit['phone_operations']==0 and audit['htp_executed'] is False
    and audit['production_inputs_modified'] is False,'actual independent byte audit')
need(audit['successor_java_source_bytes_verified'] is True and audit['successor_java_source_count']==23
    and audit['strict_abi_or_accessor_exemptions']==0
    and audit['successor_class_delta']['changed_entries']==2
    and audit['successor_class_delta']['added_entries']==0
    and audit['successor_class_delta']['removed_entries']==0
    and audit['successor_class_delta']['unchanged_entries']==2826
    and audit['actual_unsigned_tail_verified'] is True,'actual parser/import successor')
apk=exact_ref('actual027_unsigned_apk',build['apk'])
need(apk['bytes']==110193705 and apk['sha256']=='6fccc5c59babe5c3b55ad6a895db8caafe43f238266c6c1d6ae82cdb9eb8a88a','actual APK')
need({k:audit['actual_unsigned_apk'][k] for k in ('path','bytes','sha256')}==apk,'same audited APK')
for key in ('compiled_jar','class_abi_closure','dex_hia_closure','json_abi_apk','json_abi_jar',
            'manifest_source','source_manifest','overlay_result','native_complete','jni_qnn_payloads'):
    exact_ref('actual027_'+key,build[key])
payload=s.inventory(apk['path'])
need(len(payload)==54 and all(not name.startswith('META-INF/') for name in payload),'unsigned payload')
need(payload.get('lib/arm64-v8a/libhepta_leased316_htp.so')=={'bytes':229560,
    'sha256':'5851dac0ceecef1f16d76c3607632ce5f35ddb07f128bd63794b671e724646ca'},'actual JNI')
need(payload.get('assets/hcsn/leased-stem/leased-stem-java-f64.bin')=={'bytes':151768,
    'sha256':'101fee84aec8868f4c41004f77f78ed385d3bb5a3ed3991c1ca101bc38107fc6'},'unchanged stem')
need(payload.get('assets/hcsn/leased-stem/phone-readout-edited.f32le')=={'bytes':7952,
    'sha256':'936d8e414eb284d1b53c3e85ef5f18238e7de266ce8da7f852c05f07970d0929'},'unchanged phone head')
state=load('actual026_recovery_release_state',ENTRY/'STATE-AFTER.json',STATE_SHA,32377)
released=load('actual026_recovery_release_result',ENTRY/'RESULT.json',
    '6237228f9d39769148cbc2d48fa1b7d616ef30aa15c79d0477705dc823c784aa',5324)
need(released['schema']=='hepta.ordinary-owned-ui.v1.result' and released['command']=='release'
    and released['passed'] is True and released['owned_release_verified'] is True
    and released['operation_lock_acquired'] is True and released['evidence_dir']==str(ENTRY)
    and released['state']==evidence['actual026_recovery_release_state'],'actual owned UI release')
need(state['status']=='OWN_HELPER_DISPLAY_TASK_ABSENCE_VERIFIED' and state['released'] is True,'UI release state')
for key in ('main_screen_inputs','cover_screen_inputs','business_app_inputs','host_external_model_requests','direct_private_mutations'):
    need(released[key]==0,'release boundary: '+key)
for key in ('old_history_reconstructed','missing_history_declared_pass','automatic_retry','other_tasks_modified'):
    need(released[key] is False,'release history: '+key)
business=released['business']
need(business['task_id']==environment['failed_task_id'] and business['phase']=='recovered'
    and business['active'] is False and business['cleanup_known'] is True
    and business['recovered_current_absence'] is True and business['goal_verified'] is False,'failed task recovered')
need(released['operation_lock_wait']['original_deadline_extended'] is False
    and released['operation_lock_wait']['phone_commands_retried'] is False,'unchanged release clock')
load('actual026_unchanged_runtime',SESSION/environment['runtime_entry'],
    '245ecf3417354c9897823be950272e60e4b2129146a7c900d9116c2e1e9893d7',738)
evidence['signer_source']=s.ref(SIGNER)
evidence['signing_preparer']=s.ref(Path(__file__).resolve(strict=True))
for pin in parent['tools'].values(): s.fixed(pin)
need(parent['certificate_sha256']==s.CERT and parent['application_id']=='org.trillionnium.hepta.local','same prior certificate')
need(not RELEASE.exists(),'new release root required')
value={key:parent[key] for key in ('application_id','certificate_sha256','key_alias','private_key','tool_roots','tools')}
value.update(schema='hepta.hcsn.android-signing-input.v1',version_code=568766027,
    version_name='0.568766027.0-hcsn-local-bg',output_dir=str(RELEASE/'sign-r1'),
    unsigned_apk=apk,evidence=evidence,qualification_ready=True,
    current_qualification_scope='ACTUAL_HOST_BUILD_AND_PAYLOAD_ONLY_PHONE_QUALIFICATION_PENDING',
    package_scope='TRANSITION_INTEGRATION_ONLY',source_restoration_claimed=False,
    general_foundation_completion_claimed=False,business_phone_qualified=False,
    htp_app_uid_qualified=False,old_llm_retirement_complete=False,legacy_model_admission=False,
    old_app_cleanup_known=True,outer_release_verified_before_preparation=True,
    current_device_idle_not_revalidated_here=True,installer_original_live_idle_guards_required=True)
RELEASE.mkdir(mode=0o700)
s.publish(RELEASE/'APK-PAYLOAD.json',payload)
value['payload_manifest']=s.ref(RELEASE/'APK-PAYLOAD.json')
s.publish(RELEASE/'SIGNING-INPUT.json',value)
report={'schema':'hepta.027.actual-signing-preparation.v1','passed':True,
    'signing_input':s.ref(RELEASE/'SIGNING-INPUT.json'),'signer_source':s.ref(SIGNER),
    'unsigned_apk':apk,'actual_recovery_state':evidence['actual026_recovery_release_state'],
    'actual_recovery_result':evidence['actual026_recovery_release_result'],'phone_operations':0,
    'key_read':False,'credentials_extracted':False,'signed':False,
    'business_phone_qualified':False,'current_live_idle_verified':False}
s.publish(RELEASE/'PREPARATION-RESULT.json',report)
print(json.dumps(report,ensure_ascii=False))
