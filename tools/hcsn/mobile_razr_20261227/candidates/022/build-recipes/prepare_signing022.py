#!/usr/bin/python3
"""Bind reviewed 022 build and independent comparisons to one signing input."""
import hashlib
import importlib.util
import json
from pathlib import Path
import sys

ROOT=Path('/home/qq/hepta-razr-daf91a-20261231/release022')
RELEASE=ROOT/'release568766022-r1'
SIGNER=ROOT/'sign_hcsn_candidate022.py'

def need(condition,message):
    if not condition: raise RuntimeError(message)

def read_pin(path,expected):
    raw=Path(path).read_bytes()
    need(hashlib.sha256(raw).hexdigest()==expected,'reviewed input changed: '+str(path))
    return json.loads(raw)

def main():
    need(sys.flags.isolated and sys.dont_write_bytecode,'python3 -I -B required')
    need(hashlib.sha256(SIGNER.read_bytes()).hexdigest()=='3de0b2a2a79f791a2e8870051c8c857759372734fc2ef91ba2a561a23d343d40','signer changed')
    spec=importlib.util.spec_from_file_location('reviewed_signer',SIGNER)
    s=importlib.util.module_from_spec(spec);spec.loader.exec_module(s)
    build=read_pin(ROOT/'build-r1/BUILD-RESULT.json','bf005e38a911ca4e0838f11cc5d614891dc52722f88cdc9118d4d8c6961940e8')
    need(build['pass'] is True and build['version_code']==568766022 and build['phone_calls']==0,'build not qualified')
    comp=json.loads(s.fixed(build['composition']))
    need(comp['pass'] is True and comp['other021_classes_byte_identical'] is True,'composition failed')
    s.fixed(comp['parent']);s.fixed(comp['jar'])
    old=s.inventory(comp['parent']['path']);new=s.inventory(comp['jar']['path'])
    need(set(old)<=set(new),'class removed')
    delta={k:v['sha256'] for k,v in new.items() if old.get(k)!=v}
    expected={k:v for c in comp['components'] for k,v in c['class_delta_sha256'].items()}
    need(delta==expected and len(delta)==8,'actual independent class delta differs')
    need(len(set(new)-set(old))==2,'added class count differs')
    s.fixed(build['parent_apk']);s.fixed(build['apk'])
    before=s.inventory(build['parent_apk']['path']);after=s.inventory(build['apk']['path'])
    need(set(before)==set(after),'APK member inventory changed')
    changed=sorted(k for k in after if before[k]!=after[k])
    need(changed==['AndroidManifest.xml','assets/hepta-build-identity.json','classes.dex'],'unexpected APK payload change')
    q=json.loads(s.fixed(build['qualification']))
    need(q['pass'] is True and (q['regression_checks'],q['boundary_checks'],q['consumer_cases'])==(75,308,125),'qualification scope differs')
    for item in build['final_qualifications']:
        need(json.loads(s.fixed(item['file']))[item['pass_key']] is True,'actual class or consumer qualification failed')
    old_input_path=Path('/tmp/hepta-root021-final-e20-20261231/release568766021-r1/SIGNING-INPUT.json')
    prior=read_pin(old_input_path,'050f7520577e663314f304a53e8a76e0db4d30bb86685f2677c7c95a388de3d9')
    need(not RELEASE.exists(),'new release directory required')
    RELEASE.mkdir(mode=0o700)
    s.publish(RELEASE/'INDEPENDENT-COMPOSITION.json',{'pass':True,'parent':comp['parent'],'current':comp['jar'],'class_delta':delta,'other_classes_byte_identical':True,'phone_calls':0})
    s.publish(RELEASE/'INDEPENDENT-APK-PAYLOAD-COMPARISON.json',{'pass':True,'parent':build['parent_apk'],'current':build['apk'],'only_changed_entries':changed,'native_models_and_dependency_dex_unchanged':True,'phone_calls':0})
    s.publish(RELEASE/'REVIEWED-APK-PAYLOAD.json',after)
    evidence={}
    for key in ('builder','composition','qualification','source_manifest','json_abi_jar','json_abi_apk','consumer_source','parent_freeze','inputs'):
        evidence[key]=build[key]
    for row in build['final_qualifications']: evidence[row['name']]=row['file']
    for name in ('STRICT-ABI-PRESERVATION.json','SYNTHETIC-ACCESSOR-CLOSURE.json','SYNTHETIC-ACCESSOR-DEX.json','APK-PAYLOAD-PRESERVATION.json'):
        path=ROOT/'build-r1'/name
        need(json.loads(s.read_regular(path))['pass'] is True,'structural qualification failed: '+name)
        evidence[name]=s.ref(path)
    for name in ('INDEPENDENT-COMPOSITION.json','INDEPENDENT-APK-PAYLOAD-COMPARISON.json'):
        evidence[name]=s.ref(RELEASE/name)
    evidence.update(build_result=s.ref(ROOT/'build-r1/BUILD-RESULT.json'),signer_source=s.ref(SIGNER),installer_source=s.ref(ROOT/'install_hcsn_candidate022.py'),parent021_signing_input=s.ref(old_input_path),source_lineage=s.ref(ROOT/'SOURCE-LINEAGE.json'),signing_preparer=s.ref(Path(__file__).resolve()))
    for pin in evidence.values(): s.fixed(pin)
    value={key:prior[key] for key in ('schema','application_id','certificate_sha256','key_alias','private_key','tools','tool_roots')}
    value.update(version_code=568766022,version_name='0.568766022.0-hcsn-local-bg',output_dir=str(RELEASE/'sign-r1'),unsigned_apk={k:build['apk'][k] for k in ('path','bytes','sha256')},payload_manifest=s.ref(RELEASE/'REVIEWED-APK-PAYLOAD.json'),evidence=evidence,qualification_ready=True,current_qualification_scope='Ctrip prepared route: 75 actual-JAR regression checks, 308 boundary checks, 125 consumer cases; all other 021 classes and native/model/dependency payloads preserved',source_complete=False,source_restoration_claimed=False,business_phone_qualified=False,general_foundation_completion_claimed=False,legacy_model_admission=False)
    s.publish(RELEASE/'SIGNING-INPUT.json',value)
    print(json.dumps({'passed':True,'signing_input':s.ref(RELEASE/'SIGNING-INPUT.json'),'independent_class_changes':len(delta),'independent_apk_changes':changed,'phone_operations':0,'signer_invocations':0}))

if __name__=='__main__': main()
