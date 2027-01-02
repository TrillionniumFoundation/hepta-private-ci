"""Exact actual031 -> combined032 contract. Read-only inputs; no phone/key I/O."""
import hashlib,re,sys,types,json
from pathlib import Path
import xml.etree.ElementTree as ET
ROOT=Path('/home/qq/hepta-razr-daf91a-20261231/release022')
TASK=ROOT/'product032-readonly-lifecycle-r1'
PARENT=ROOT/'product031-current-history-r1'
UI=ROOT/'product-entry031-r1'
FIX=Path('/home/qq/hepta-razr-d1b5e200-readonly032-combined-r1')
VERSION=568766032
VERSION_NAME='0.568766032.0-hcsn-local-bg'
SCOPE='FUNCTIONAL_EXPLICIT_READONLY_CUSTODY_AND_ERROR_EVIDENCE'
MAIN='org/trillionnium/hepta/local/MainActivity.class'
MAIN_SHA='685bb49fe960db60db9e9dd3134ea476ddc6c46b94a73cdd22efc756ccc4dd16'
PREFIX='org/trillionnium/hepta/background/'
EXPECTED_METHODS=json.loads("{\"org/trillionnium/hepta/background/BackgroundDisplayBroker\":[\"<init>(Lorg/trillionnium/hepta/background/BrokerProtocol$Config;)V\",\"launchProfile(Lorg/trillionnium/hepta/background/BrokerProtocol$Request;Z)Z\",\"lambda$startRetainedCleanupServer$61()V\"],\"org/trillionnium/hepta/background/RetainedProfileCleanupAttempt\":[\"requireFailedRequest(Ljava/lang/String;)V\",\"originalEvidence()Ljava/util/Map;\"],\"org/trillionnium/hepta/background/ProfileDisplayCustody\":[\"retain()Z\",\"unknownRetained()Z\"],\"org/trillionnium/hepta/local/ExplicitReadOnlyRecoveryClient\":[\"cleanupOnce(Landroid/content/Context;Lorg/trillionnium/hepta/local/QualificationScopeConfig$FilesRoot;Ljava/io/File;Ljava/io/File;Lorg/trillionnium/hepta/local/ExplicitReadOnlySession$RecoveryPermit;)V\"],\"org/trillionnium/hepta/local/ExplicitReadOnlySession\":[\"lambda$start$1(Lorg/trillionnium/hepta/local/LocalModelEngine$ExternalRunLease;Lorg/trillionnium/hepta/local/ExplicitProfilePreferences$Selection;Ljava/lang/String;)V\"],\"org/trillionnium/hepta/local/ExplicitReadOnlySession$Run\":[\"closeAndPublish(Lorg/json/JSONObject;Ljava/lang/String;)Z\",\"lambda$start$0()V\"]}")
CLASS_PINS=json.loads("{\"org/trillionnium/hepta/background/BackgroundDisplayBroker$ExplicitUnlaunchedProbe032.class\":\"288161a0a7b4b3e65b5e558e2b282df47925f6b82aabf2adb839f8a809a5b4eb\",\"org/trillionnium/hepta/background/BackgroundDisplayBroker.class\":\"647805e6dad8f22c825615326ce82a825e9f00a4f7a9b8abd1718f94290796ae\",\"org/trillionnium/hepta/background/RetainedProfileCleanupAttempt.class\":\"e724d5aa0761179fa48cb43baf4b17f6c2984c61489aa4027b321c890265e33c\",\"org/trillionnium/hepta/background/ProfileDisplayCustody.class\":\"4b685619fbdd7c87c490438828cac24b6301628b5a5412621b57b80e1d207685\",\"org/trillionnium/hepta/local/ExplicitReadOnlyRecoveryClient.class\":\"b03c4b23e9ef132c3997c53a5772059d6ad2d4d9e952d9bc1c9b21766d669fa9\",\"org/trillionnium/hepta/background/ExplicitReadOnlyUnlaunchedDisplayCleanup$1.class\":\"d12a52cc690610c80ac324a2b3b6167e4b01cb08f7cce794dfebc978a4050010\",\"org/trillionnium/hepta/background/ExplicitReadOnlyUnlaunchedDisplayCleanup$ApiEntry.class\":\"d01a4c731f3b7252c906281aec02a41b0aeb0706053f06bb13d0dd9f3d237b79\",\"org/trillionnium/hepta/background/ExplicitReadOnlyUnlaunchedDisplayCleanup$Probe.class\":\"7c0d75b2f701a3267a5f3a04483a500828c4c61dc372254ef2528fea8f18061f\",\"org/trillionnium/hepta/background/ExplicitReadOnlyUnlaunchedDisplayCleanup$Proof.class\":\"eb1fe2093fd0b9640a9d0606369349fda7bc393917127fdf98feba06866900db\",\"org/trillionnium/hepta/background/ExplicitReadOnlyUnlaunchedDisplayCleanup$State.class\":\"dee442a494dc00e06f69e4e75dff83af94ab64ed31d87366985b51b51d6f717a\",\"org/trillionnium/hepta/background/ExplicitReadOnlyUnlaunchedDisplayCleanup.class\":\"6a53d79cc6feaf0abfe7c2aa257f794d39914a2190fd313ecf3a462d63ecec8b\",\"org/trillionnium/hepta/background/RetainedProfileCleanupAttempt$ExplicitUnlaunchedWork032.class\":\"3ed64fe1361009e8553e30bcd778c71d920d6e11931a752f5f7540f5a8f8d88e\",\"org/trillionnium/hepta/local/ExplicitReadOnlySession.class\":\"c67f0800253743b25e9f7d613d3bda8511104d8fd07d8dacb240e2659d0849ac\",\"org/trillionnium/hepta/local/ExplicitReadOnlySession$Run.class\":\"9b57e80b55c2d45f9233e67ba796d28e31f2748fa3bb4174df230b65b096b99d\",\"org/trillionnium/hepta/local/ExplicitReadOnlyErrorEvidence.class\":\"b4db171bd0db5ff1b7b68558568c78666cbfc1c116f98774efd3dbb3cb00bcc2\"}")
TARGETS={name+'.class' for name in EXPECTED_METHODS}
ADDED=set(json.loads("[\"org/trillionnium/hepta/background/BackgroundDisplayBroker$ExplicitUnlaunchedProbe032.class\",\"org/trillionnium/hepta/background/ExplicitReadOnlyUnlaunchedDisplayCleanup$1.class\",\"org/trillionnium/hepta/background/ExplicitReadOnlyUnlaunchedDisplayCleanup$ApiEntry.class\",\"org/trillionnium/hepta/background/ExplicitReadOnlyUnlaunchedDisplayCleanup$Probe.class\",\"org/trillionnium/hepta/background/ExplicitReadOnlyUnlaunchedDisplayCleanup$Proof.class\",\"org/trillionnium/hepta/background/ExplicitReadOnlyUnlaunchedDisplayCleanup$State.class\",\"org/trillionnium/hepta/background/ExplicitReadOnlyUnlaunchedDisplayCleanup.class\",\"org/trillionnium/hepta/background/RetainedProfileCleanupAttempt$ExplicitUnlaunchedWork032.class\",\"org/trillionnium/hepta/local/ExplicitReadOnlyErrorEvidence.class\"]"))
REPLACEMENTS={'AndroidManifest.xml','classes.dex','assets/hepta-build-identity.json'}
CERT='202d00f853589c753069189086e0c76cb308d11745c33e70200985e4de3129d5'
BUILDER027=ROOT/'continuation028-build-source-r7/packager/package027.py'
BUILDER027_SHA='51a6187e08a06e5f51df0b53dcc7e2ea51c7294dcb14115a2bdadd8d71e32524'
BUILD027=ROOT/'continuation028-apk-build-r5/BUILD-RESULT.json'
BUILD031=PARENT/'build-r2/BUILD-RESULT.json'
SIGNED031=ROOT/'release568766031-r1/sign-r1/hepta-local-0.568766031.0-hcsn-local-bg.apk'
SIGN031=SIGNED031.parent/'RESULT.json'
SIGNING031=SIGNED031.parent.parent/'SIGNING-INPUT.json'
PARENT_GATE=PARENT/'source-gate-r2/controller_factory_functional_gate031.py'
PARENT_GATE_SHA='ead8aaa0e7522225a68a2e2000c35bf893f30c9af68642cd40afe92c975adb90'
DELIVERY=FIX/'merge-r1/DELIVERY.json'
DONOR=FIX/'merge-r1/hepta032-combined-production-donor.jar'
CANDIDATE=FIX/'merge-r1/hepta-actual031-combined032-candidate.jar'
SOURCES=FIX/'merge-r1/SOURCE-PINS.json'
FIXED={
 BUILD027:(219661,'b66c2aa1f758ba786d3d820358bf2a02ab36eb09a814a17b1ae9848758350736'),
 BUILD031:(213012,'aead7a90059027c48c624451d812d640249ab391d655ac9ebc0bd188c024eb2a'),
 SIGN031:(4156,'e5b85b0c914d01fcc1cfae2b1fa10a5e74321daab08e5b52c1eadc7300e60bb3'),
 SIGNED031:(110215840,'bfae992185e38318809f70cf5a29f9c5eefe6339e4ca6df7c204858a8da7f6da'),
 SIGNING031:(9969,'fe9f6e03831f7eb239b16aa4ad2749ee3b950a7599dd5fb34189aeab6fb71b68'),
 DELIVERY:(19024,'7c83228fc9ea884d17cf62d1c84ac7cb3d4f0dc2f7cd64e34f71ced25e945993'),
 DONOR:(158922,'e5ebd3957e3eb387baea75d9efc7d914ad2b7d8c6acd288e0585282225326639'),
 CANDIDATE:(8368658,'185f8321ce35b252e9f5163237f61330c987753ce71f7c282b68a1efc0e97378'),
 SOURCES:(9551,'ac629d2780cd113ff3183d7c78764707f757ec52900ba02a4b32e05f03e2785d')}
def need(ok,why):
    if not ok:raise RuntimeError(why)
def sha(raw):return hashlib.sha256(raw).hexdigest()
def ref(row):return {k:row[k] for k in ('path','bytes','sha256')}
def frozen(path):
    n,h=FIXED[path];return {'path':str(path),'bytes':n,'sha256':h}
def fixed(p,inputs,path):return inputs.read(frozen(path),512*1024*1024)
def load_module(path,digest,name):
    raw=path.read_bytes();need(path.resolve(strict=True)==path and sha(raw)==digest,'pinned source differs: '+str(path))
    value=types.ModuleType(name);value.__file__=str(path);exec(compile(raw,str(path),'exec'),value.__dict__)
    need(path.read_bytes()==raw,'source changed during load');return value
def signature_member(name):return re.fullmatch(r'META-INF/(?:MANIFEST\.MF|[^/]+\.(?:SF|RSA|DSA|EC))',name.upper()) is not None
def updated_manifest(raw):
    ns='{http://schemas.android.com/apk/res/android}';text=raw.decode('utf-8');old=ET.fromstring(text)
    need(old.get(ns+'versionCode')=='568766031' and old.get(ns+'versionName')=='0.568766031.0-hcsn-local-bg','actual031 manifest required')
    for a,b in [('android:versionCode="568766031"','android:versionCode="568766032"'),('android:versionName="0.568766031.0-hcsn-local-bg"','android:versionName="'+VERSION_NAME+'"')]:
        need(text.count(a)==1,'unique manifest version literal required');text=text.replace(a,b)
    fresh=ET.fromstring(text)
    for key in ('versionCode','versionName'):fresh.set(ns+key,old.get(ns+key))
    need(ET.tostring(fresh)==ET.tostring(old),'manifest changed outside two versions');return text.encode('utf-8')
def normalize_manifest_tree(raw):
    counts={'versionCode':0,'versionName':0};lines=[]
    for line in raw.decode('utf-8').splitlines():
        key=next((k for k in counts if re.search(r'\bA: (?:android:|http://schemas\.android\.com/apk/res/android:)'+k+r'\(',line)),None)
        if key:counts[key]+=1;line=line.split('=',1)[0]+'=<VERSION>'
        lines.append(line)
    need(counts=={'versionCode':1,'versionName':1},'compiled manifest versions not unique');return '\n'.join(lines)

def parent031(p,inputs):
    inputs.check(p.file_id(Path(__file__).resolve()));inputs.read({'path':str(BUILDER027),'sha256':BUILDER027_SHA})
    old=p.parse(fixed(p,inputs,BUILD027));parent=p.parse(fixed(p,inputs,BUILD031))
    sign=p.parse(fixed(p,inputs,SIGN031));signing=p.parse(fixed(p,inputs,SIGNING031));signed_raw=fixed(p,inputs,SIGNED031)
    need(sign['input_sha256']==FIXED[SIGNING031][1],'actual031 signing configuration not bound')
    inputs.read({'path':str(PARENT_GATE),'bytes':21020,'sha256':PARENT_GATE_SHA})
    gate=load_module(PARENT_GATE,PARENT_GATE_SHA,'frozen031_parent_gate')
    request=dict(build_result=frozen(BUILD031),sign_result=frozen(SIGN031),signing_input=frozen(SIGNING031),signed_apk=frozen(SIGNED031))
    proof=gate.verify_actual031(request)
    need(proof['passed'] is True and proof['product']['version_code']==568766031,'qualified actual031 required')
    need(old['passed'] is True and old['version_code']==568766027,'original027 toolchain required')
    cfg=p.parse(inputs.read(old['inputs']));tc_raw=inputs.read(cfg['toolchain'])
    need(sha(tc_raw)==p.TOOLCHAIN_SHA,'original toolchain digest differs');tc=p.parse(tc_raw)
    tools={k:inputs.check(tc['pins'][k]) for k in p.REQUIRED_TOOLS}
    for pin in tc['jdk_files']+tc['dependencies']:inputs.check(pin)
    for key in p.SUPPORT_KEYS:inputs.check(tc['support'][key])
    inputs.check(cfg['legacy_builder018'])
    need(parent['compiled_jar']['bytes']==8345783 and parent['compiled_jar']['sha256']=='0adea4181c11ad099144d8d89c34f19576ffd38dccacfb2d7f1b690067cf4ab7','complete actual031 JAR required')
    classes=p.zip_items(inputs.read(parent['compiled_jar'],32*1024*1024));need(len(classes)==2830 and sha(classes[MAIN])==MAIN_SHA,'actual031/Main028 identity differs')
    signed=p.zip_items(signed_raw);signatures=sorted(n for n in signed if signature_member(n));base={n:v for n,v in signed.items() if not signature_member(n)}
    need(len(base)==54 and base==p.zip_items(inputs.read(parent['apk'],512*1024*1024)),'actual031 signed/unsigned payload equality required')
    identity=p.parse(base['assets/hepta-build-identity.json'])
    need(identity['version_code']==568766031 and identity['incremental031']['scope']=='FUNCTIONAL_SAME_CENSUS_HISTORY_PREFIX','actual031 identity differs')
    return dict(parent=parent,parent027=old,signing=signing,parent_proof=proof,parent_request=request,cfg=cfg,tc=tc,tools=tools,
                classes=classes,base=base,identity=identity,manifest=updated_manifest(inputs.read(parent['manifest_source'])),signatures=signatures)

def functional_delivery(p,inputs,f):
    d=p.parse(fixed(p,inputs,DELIVERY));donor=p.zip_items(fixed(p,inputs,DONOR))
    merged=p.zip_items(fixed(p,inputs,CANDIDATE));old=f['classes']
    need(d['schema']=='hepta.032.combined-runtime-donor.v1' and d['passed'] is True and d['scope']==SCOPE
         and ref(d['actual031'])==ref(f['parent']['compiled_jar'])
         and ref(d['donor'])==frozen(DONOR) and ref(d['candidate'])==frozen(CANDIDATE),'exact actual031 combined donor')
    need(set(donor)==TARGETS|ADDED and set(merged)==set(old)|ADDED
         and {n for n in old if old[n]!=merged[n]}==TARGETS
         and all(merged[n]==donor[n] and sha(donor[n])==CLASS_PINS[n] for n in TARGETS|ADDED),'six changed / nine new qualified production classes only')
    need(d['unchanged_original_entries']==2824 and d['modified_old_methods']==11
         and d['unchanged_old_methods_in_changed_classes']==367 and d['added_methods_in_old_classes']==28,'qualified minimal method counts')
    for key in ('parent_and_other_entries_preserved','main028_preserved','previous_async029_monitor030_history031_and_8_prepared_overlays_preserved','general_old_policy_classes_unchanged','original_lease_rpc_and_freshness_deadlines_preserved'):
        need(d[key] is True,'preservation boundary '+key)
    need(d['old_phone_owner_resolved'] is False and d['phone_qualified'] is False and d['phone_operations']==0
         and d['fixture_jar_packaging_allowed'] is False and d['optional_error_aosp_r3']=='UNKNOWN_NOT_PASSED','HOST-only scope')
    records={}
    for key in ('custody_overlay_proof','custody_regression','retained_finally_regression','error_delivery','error_overlay_proof','error_regression','error_tested_method_identity'):
        records[key]=p.parse(inputs.read(d[key]))
        need(records[key]['passed'] is True,'qualified evidence '+key)
    cp=records['custody_overlay_proof'];ep=records['error_overlay_proof']
    need(cp['old_methods_modified']==8 and cp['unchanged_old_methods']==326 and cp['old_class_methods_added']==24
         and cp['actual031']==p.pin(inputs.read(f['parent']['compiled_jar'],32*1024*1024))
         and cp['original_broker_method_bodies_preserved_after_hook_removal'] is True
         and cp['general_policy_classes_unchanged'] is True and cp['previous_product_overlays_unchanged'] is True,'custody original-method proof')
    need(ep['modified_methods']==3 and ep['preserved_methods']==41 and ep['added_methods']==4
         and ep['additive_fields']==6 and ep['actual031_sha256']==f['parent']['compiled_jar']['sha256'],'diagnostic method proof')
    core=records['custody_regression'];flow=records['retained_finally_regression'];error=records['error_delivery']
    for test in (core,flow):
        need(test['phone_operations']==0 and all(r['exit_code']==0 for r in test['commands']),'HOST-only actual-class regression')
    outcomes={r['name']:p.parse(r['stdout'].encode()) for r in core['commands'] if r['name'] in ('baseline','fixed')}
    need(outcomes['baseline']['checks']==2 and outcomes['fixed']['checks']==141 and outcomes['fixed']['expected_refusals']==74,'actual custody regression cohort')
    fo=p.parse(flow['commands'][-1]['stdout'].encode());need(fo['passed'] is True and fo['checks']==24,'actual normal/exception finally cohort')
    need(error['checks']=={'original_failure_reproduced':7,'fixed_actual_methods':79,'tested_method_identity':7}
         and error['optional_aosp_r3']['qualification']=='UNKNOWN_NOT_PASSED','actual diagnostic cohort / unresolved optional run')
    source=p.parse(fixed(p,inputs,SOURCES))
    need(source['schema']=='hepta.032.combined-source-pins.v1' and len(source['sources'])==19 and len(source['fixtures'])==17
         and source['fixtures_are_production_payload'] is False and ref(d['source_manifest'])==frozen(SOURCES),'qualified source restoration inputs')
    for row in source['sources']+source['fixtures']:inputs.check(row)
    refs={k:ref(d[k]) for k in records}
    refs.update(method_proof=frozen(DELIVERY),host_regression=ref(d['custody_regression']))
    f.update(donor=donor,method_proof=d,regression=core,delivery={
        'schema':'hepta.032.explicit-readonly-combined-donor.v1','scope':SCOPE,'donor':frozen(DONOR),'tested_candidate':frozen(CANDIDATE),
        'refs':refs,'sources':source['sources'],'source_manifest':frozen(SOURCES),
        'phone_qualified':False,'old_phone_owner_resolved':False,'signed':False,'installed':False,
        'original_lease_rpc_and_freshness_deadlines_preserved':True,'optional_error_aosp_r3':'UNKNOWN_NOT_PASSED'})
    return f
def preflight(p,inputs):return functional_delivery(p,inputs,parent031(p,inputs))

