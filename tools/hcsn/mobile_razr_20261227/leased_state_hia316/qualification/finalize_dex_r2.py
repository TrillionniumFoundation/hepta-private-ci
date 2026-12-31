#!/usr/bin/env python3
"""Dex qualification and source-bound handoff; no package installation or device use."""
from pathlib import Path
import hashlib, json, subprocess, sys, zipfile
C=Path('/tmp/hepta-daf91a-hia316-integration-r1/candidate')
R=Path('/home/qq/hepta-razr-final-e20-20261229')
def pin(p):
    p=Path(p);b=p.read_bytes();return {'path':str(p),'bytes':len(b),'sha256':hashlib.sha256(b).hexdigest()}
def verify(row):
    now=pin(row['path']);assert now==row,(row,now)
report_path=C/'RESULT.json'
assert pin(report_path)['sha256']=='9248727a61488e9f41c4fee1a51237b53802961d3089c808cbe1356750ebc01c'
report=json.loads(report_path.read_text())
from collections import Counter
baseline=R/'hcsn-renewal-app-state-candidate-r2/qualification-r1/RESULT.json'
assert pin(baseline)['sha256']=='e316c90efecf960e6578e255ca8e09a74ebf7c34908489459ff3dc7e6c55186d'
old=json.loads(baseline.read_text())['behavior']['checks']
old_checks=Counter(x['name'] for x in old)
new_checks=Counter(x['name'] for x in report['behavior']['checks'])
assert len(old)==82 and not (old_checks-new_checks), 'frozen R2 regression checks missing'
assert report['pass'] and report['behavior_check_count']==149 and report['native_hia_check_count']==1655
for row in report['inputs']['inputs']+report['source']+[report['inputs']['script'],report['component'],report['android_library'],report['native_hia_build'],report['state_patch']]:
    verify(row)
out=C/'dex-r2';out.mkdir(exist_ok=False)
java=R/'app-candidate013/toolchain/jdk/bin/java'
d8=R/'app-candidate013/toolchain/d8.jar'
api=R/'app-candidate013/deps/compiler/android.jar'
base=Path('/tmp/hepta-root021-final-e20-20261231/combined021-r1/build-r1/combined-app.jar')
backend=R/'hcsn-renewal-gles-phone-head-r1/build-r1/leased-stem-gles-phone.jar'
argv=[str(java),'-Xmx384m','-cp',str(d8),'com.android.tools.r8.D8','--release','--min-api','31','--lib',str(api),
      '--classpath',str(base),'--classpath',str(backend),'--output',str(out),str(C/'leased-state-owner-hia316.jar')]
r=subprocess.run(argv,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,timeout=90)
(out/'BUILD.log').write_bytes(r.stdout);assert r.returncode==0,(r.returncode,r.stdout.decode(errors='replace'))
dex=out/'classes.dex';assert dex.read_bytes()[:8]==b'dex\n039\0',dex.read_bytes()[:8]
with zipfile.ZipFile(C/'leased-state-owner-hia316.jar') as z:
    names=z.namelist()
    assert all(n.startswith(('org/trillionnium/hepta/local/GeneralAppLeasedStemState','org/trillionnium/hepta/local/LeasedStemHiaGate')) for n in names)
    assert not any('Port' in n or 'Regression' in n for n in names)
hand={
    'schema':'hepta.hia316-native-component-handoff.v1','pass':True,
    'scope':'Compiled actual native Android HIA316 gate plus frozen R2 state owner integration. No runtime adoption or device execution.',
    'state_owner_base_sha256':'239fe0ff1eb8d3d9fae2a54b24749afc0aff90b3cf0a94b0834e0027cc7d2a9e',
    'compiler_ref':'632c7a928a762b2de842fed56f4d658ad07ff675',
    'hia_core_sha256':'8c4440202770c65f3bfa38f2eeb2054a5eefd6a40cbdb4bf3cb4cccdcae21b6e',
    'android_loaded_code_sha256':'cb5c756fca80149844093de0ffaa65fb1c8e706c2d15bcb9ecedb3e65db884ad',
    'original_authority_dispatch_evidence_and_commit_semantics_retained':True,
    'component':report['component'],'android_library':report['android_library'],'dex':pin(dex),
    'source':report['source'],'source_patch':report['state_patch'],'qualification':pin(report_path),
    'native_hia_build':report['native_hia_build'],'jni_source':pin(R/'hcsn-renewal-hia316-candidate-r1/android-source-r3/hia316_jni.c'),
    'builder':report['inputs']['script'],'finalizer':pin(__file__),
    'native_hia_checks':1655,'owner_contract_checks':149,'owner_negative_controls':report['behavior']['negative_controls'],
    'original_owner_checks_retained':82,'test_ports_absent_from_component':True,
    'dex_build':{'argv':argv,'exit_code':r.returncode,'log':pin(out/'BUILD.log'),'tool_inputs':[pin(x) for x in [java,d8,api,base,backend]]},
    'production_modified':False,'phone_operations':0,'android_executed':False,'live_authority_implemented':False,
    'runtime_profile_adopted':False,
    'remaining':report['remaining']
}
(C/'HANDOFF.json').write_text(json.dumps(hand,indent=2)+'\n')
print(json.dumps({'pass':True,'handoff':pin(C/'HANDOFF.json'),'dex':pin(dex),'phone_operations':0}))
