"""Exact actual029 -> functional030 contract. Read only; no phone/key I/O."""
import hashlib,re,sys,types
from pathlib import Path
import xml.etree.ElementTree as ET
ROOT=Path('/home/qq/hepta-razr-daf91a-20261231/release022')
TASK=ROOT/'product030-monitor-completion-r1'
PARENT=ROOT/'product029-flight-async-r1'
UI=ROOT/'product-entry031-r1'
FIX=Path('/home/qq/hepta-razr-d1b5e200-controller029-r1/flight-monitor-deadline-r1')
VERSION=568766030
VERSION_NAME='0.568766030.0-hcsn-local-bg'
SCOPE='FUNCTIONAL_EXACT_COMPLETED_RPC_MONITOR_DISCARD'
MAIN='org/trillionnium/hepta/local/MainActivity.class'
MAIN_SHA='685bb49fe960db60db9e9dd3134ea476ddc6c46b94a73cdd22efc756ccc4dd16'
PREFIX='org/trillionnium/hepta/background/'
TARGETS={PREFIX+'ProfileTaskPolicy$MonitorRead.class',PREFIX+'BackgroundDisplayBroker$PublicPolicyFailureAudit.class',PREFIX+'BackgroundDisplayBroker.class'}
ADDED={PREFIX+'GeneralMonitorRequestCompletion.class'}
REPLACEMENTS={'AndroidManifest.xml','classes.dex','assets/hepta-build-identity.json'}
CERT='202d00f853589c753069189086e0c76cb308d11745c33e70200985e4de3129d5'
BUILDER027=ROOT/'continuation028-build-source-r7/packager/package027.py'
BUILDER027_SHA='51a6187e08a06e5f51df0b53dcc7e2ea51c7294dcb14115a2bdadd8d71e32524'
BUILD027=ROOT/'continuation028-apk-build-r5/BUILD-RESULT.json'
BUILD029=PARENT/'build-r1/BUILD-RESULT.json'
SIGNED029=ROOT/'release568766029-r1/sign-r1/hepta-local-0.568766029.0-hcsn-local-bg.apk'
SIGN029=SIGNED029.parent/'RESULT.json'
SIGNING029=SIGNED029.parent.parent/'SIGNING-INPUT.json'
PARENT_GATE=PARENT/'source-gate-r1/controller_factory_functional_gate029.py'
PARENT_GATE_SHA='74b1a8b350d5f04a9b11290885bdeda7aa6663153198f2da31b64e4a890fce80'
REGRESSION=FIX/'test-r4/RESULT.json'
PROOF=FIX/'overlay-r3/OVERLAY-PROOF.json'
DONOR=FIX/'overlay-r3/hepta030-monitor-completion-four-classes.jar'
CANDIDATE=FIX/'overlay-r3/hepta-actual029-monitor-completion-candidate.jar'
COMPILE=FIX/'compile-r1/RESULT.json'
OVERLAY_RUN=FIX/'overlay-r3/RESULT.json'
SOURCES=Path(__file__).with_name('SOURCE-PINS.json')
SOURCES_SHA='fa5d0037d176351150a8f260bd475c47a9a70d4aa5188395a060e474c0b270dc'
FIXED={
 BUILD027:(219661,'b66c2aa1f758ba786d3d820358bf2a02ab36eb09a814a17b1ae9848758350736'),
 BUILD029:(209616,'d45a5d30a23098a953bf72283194adb160efad191d9c12227e565c576cdf075b'),
 SIGN029:(4157,'9d936c7c117039d8afac5fe1053121e34f0154725de4452aea6b66ad76e0d7f8'),
 SIGNING029:(9880,'e72c7d2341dd366b17d9c8ebe5c82ff2eff2bd64d9a7ac56ad73d176c1612d6e'),
 SIGNED029:(110207648,'6ebcc7a230780d3477c1f94565c68c01d211fcb4c9077f3379d9445b355fd1f4'),
 REGRESSION:(6029,'7006cc1708cef25c311cc68581680c8552c756140999c5cafe576c1b929d6457'),
 PROOF:(2543,'0d5ba0a8f2d1cd084fc58e93e079b292d77a2e3a8616e80df44bab5dd2f8bc7d'),
 DONOR:(127388,'23f99b6339ec160bece108689e21f10ded3a82a65bbe7e0daca4f4fac3ccdbfa'),
 CANDIDATE:(8389168,'f823863667e25bb66c98ed48f1cdb1e6f407fe95118fb960614e238d259f9dcc'),
 COMPILE:(5542,'f8d3f5a3ef741cc8656c149511d9b303a1f57864e765cb9a10b99af3366b1b76'),
 OVERLAY_RUN:(10167,'13b808a4dcf8e09f065d6300159e1097fd94e4c40d0b6eb39e84f4e24bfe7a13')}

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
    need(old.get(ns+'versionCode')=='568766029' and old.get(ns+'versionName')=='0.568766029.0-hcsn-local-bg','actual029 manifest required')
    for a,b in [('android:versionCode="568766029"','android:versionCode="568766030"'),('android:versionName="0.568766029.0-hcsn-local-bg"','android:versionName="'+VERSION_NAME+'"')]:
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

def parent029(p,inputs):
    inputs.check(p.file_id(Path(__file__).resolve()));inputs.read({'path':str(BUILDER027),'sha256':BUILDER027_SHA})
    old=p.parse(fixed(p,inputs,BUILD027));parent=p.parse(fixed(p,inputs,BUILD029))
    sign=p.parse(fixed(p,inputs,SIGN029));signing=p.parse(fixed(p,inputs,SIGNING029));signed_raw=fixed(p,inputs,SIGNED029)
    need(sign['input_sha256']==FIXED[SIGNING029][1],'actual029 signing configuration not bound')
    inputs.read({'path':str(PARENT_GATE),'bytes':18877,'sha256':PARENT_GATE_SHA})
    gate=load_module(PARENT_GATE,PARENT_GATE_SHA,'frozen029_parent_gate')
    request=dict(build_result=frozen(BUILD029),sign_result=frozen(SIGN029),signing_input=frozen(SIGNING029),signed_apk=frozen(SIGNED029))
    proof=gate.verify_actual029(request)
    need(proof['passed'] is True and proof['product']['version_code']==568766029,'qualified actual029 required')
    need(old['passed'] is True and old['version_code']==568766027,'original027 toolchain required')
    cfg=p.parse(inputs.read(old['inputs']));tc_raw=inputs.read(cfg['toolchain'])
    need(sha(tc_raw)==p.TOOLCHAIN_SHA,'original toolchain digest differs');tc=p.parse(tc_raw)
    tools={k:inputs.check(tc['pins'][k]) for k in p.REQUIRED_TOOLS}
    for pin in tc['jdk_files']+tc['dependencies']:inputs.check(pin)
    for key in p.SUPPORT_KEYS:inputs.check(tc['support'][key])
    inputs.check(cfg['legacy_builder018'])
    need(parent['compiled_jar']['bytes']==8340281 and parent['compiled_jar']['sha256']=='92da1ebad495f51325fa10a629474bb04abfd85e753b7ebf16d75eca12885183','complete actual029 JAR required')
    classes=p.zip_items(inputs.read(parent['compiled_jar'],32*1024*1024));need(len(classes)==2828 and sha(classes[MAIN])==MAIN_SHA,'actual029/Main028 identity differs')
    signed=p.zip_items(signed_raw);signatures=sorted(n for n in signed if signature_member(n));base={n:v for n,v in signed.items() if not signature_member(n)}
    need(len(base)==54 and base==p.zip_items(inputs.read(parent['apk'],512*1024*1024)),'actual029 signed/unsigned payload equality required')
    identity=p.parse(base['assets/hepta-build-identity.json'])
    need(identity['version_code']==568766029 and identity['incremental029']['scope']=='FUNCTIONAL_FLIGHT_ASYNC_READ_SCOPE_FIX','actual029 identity differs')
    return dict(parent=parent,parent027=old,signing=signing,parent_proof=proof,parent_request=request,cfg=cfg,tc=tc,tools=tools,
                classes=classes,base=base,identity=identity,manifest=updated_manifest(inputs.read(parent['manifest_source'])),signatures=signatures)

def functional_delivery(p,inputs,f):
    proof=p.parse(fixed(p,inputs,PROOF));regression=p.parse(fixed(p,inputs,REGRESSION))
    donor=p.zip_items(fixed(p,inputs,DONOR));merged=p.zip_items(fixed(p,inputs,CANDIDATE));old=f['classes']
    need(proof['schema']=='hepta.030.monitor-completion-method-overlay.v1' and proof['passed'] is True
         and proof['actual029']==p.pin(inputs.read(f['parent']['compiled_jar'],32*1024*1024))
         and proof['candidate']=={k:frozen(CANDIDATE)[k] for k in ('bytes','sha256')}
         and proof['donor']=={k:frozen(DONOR)[k] for k in ('bytes','sha256')},'exact actual029 overlay proof required')
    need(set(donor)==TARGETS|ADDED and set(merged)==set(old)|ADDED
         and {n for n in old if old[n]!=merged[n]}==TARGETS
         and all(merged[n]==donor[n] for n in TARGETS|ADDED),'four production classes and no other delta required')
    need(len(proof['modified_classes'])==3 and {r['entry'] for r in proof['modified_classes']}==TARGETS
         and proof['new_class'] in ADDED and proof['new_class_pin']==p.pin(donor[proof['new_class']]),'exact three changed / one new class required')
    methods={PREFIX+'ProfileTaskPolicy$MonitorRead.class':['requireFresh(JJJZ)V','evidence()Ljava/util/Map;'],
             PREFIX+'BackgroundDisplayBroker$PublicPolicyFailureAudit.class':['evidence()Ljava/util/Map;'],
             PREFIX+'BackgroundDisplayBroker.class':['listen()V','requireUnlockedRead(Z)V']}
    for row in proof['modified_classes']:
        name=row['entry'];need(row['before']==p.pin(old[name]) and row['after']==p.pin(donor[name])
             and row['modified_existing_methods']==methods[name],'class/method donor linkage differs: '+name)
    need(proof['unchanged_original_entries']==2825 and proof['unchanged_old_methods_in_changed_classes']==316
         and proof['scope_and_gate_class_bytes_unchanged'] is True and proof['constructor_deadlines_unchanged'] is True
         and proof['old029_async_fix_and_main028_bytes_preserved'] is True and proof['phone_operations']==0
         and proof['business_goal_verified'] is False,'method preservation boundary differs')
    need(proof['weave']=={'authentication_sites':1,'original_socket_finally_sites':4,'monitor_snapshot_before_request_deadline_read':True,
         'monitor_bindings':1,'original_instructions_preserved_in_order':True,'last_successful_check_write_unchanged':True,
         'request_and_lease_deadlines_unchanged':True},'original request / monitor lifecycle insertion differs')
    need(proof['recomputed_frame_metadata']==[
      {'method':'listen()V','before_max_stack':9,'after_max_stack':10,'before_max_locals':11,'after_max_locals':11,'instructions_unchanged':True},
      {'method':'requireUnlockedRead(Z)V','before_max_stack':11,'after_max_stack':12,'before_max_locals':10,'after_max_locals':10,'instructions_unchanged':True}],
      'frame-only derivation boundary differs')
    need(regression['schema']=='hepta.030.monitor-completion-actual-regression.v1' and regression['passed'] is True
         and regression['phone_operations']==0 and regression['production_recompiled'] is False
         and ref(regression['actual029'])==ref(f['parent']['compiled_jar']) and ref(regression['candidate'])==frozen(CANDIDATE)
         and ref(regression['donor'])==frozen(DONOR) and ref(regression['overlay_proof'])==frozen(PROOF),'passed actual regression required')
    need([r['name'] for r in regression['commands']]==['compile-tests','baseline-f1','fixed-regression'],'actual regression command cohort differs')
    for row in regression['commands']:
        need(row['returncode']==0 and row['timed_out'] is False,'regression command failed')
        out=inputs.read(row['stdout']);need(inputs.read(row['stderr'])==b'','unexpected regression error output')
        if row['name']!='compile-tests':
            variant='baseline' if row['name']=='baseline-f1' else 'fixed';outcome=p.parse(out)
            need(outcome==regression[variant] and outcome=={'schema':'hepta.030.actual-monitor-host-test.v1','mode':variant,'passed':True,
                'checks':4 if variant=='baseline' else 140,'expected_refusals':1 if variant=='baseline' else 35,'phone_operations':0},'actual regression output differs')
            need('-Xverify:all' in row['argv'] and row['argv'][0]==str(f['tools']['java']),'actual verifier mode required')
    inputs.check(regression['test_source'])
    source_raw=inputs.read({'path':str(SOURCES),'sha256':SOURCES_SHA});sources=p.parse(source_raw)
    need(sources['schema']=='hepta.030.production-overlay-source-pins.v1' and len(sources['sources'])==9,'exact source manifest required')
    need(len(sources['fixtures'])==2 and sources['test_fixtures_are_live_authority'] is False,'HOST fixtures must not be live authority')
    for row in sources['sources']+sources['fixtures']:inputs.check(row)
    compiled=p.parse(fixed(p,inputs,COMPILE));history=p.parse(fixed(p,inputs,OVERLAY_RUN))
    need(compiled['schema']=='hepta.030.monitor-source-compile.v1' and compiled['passed'] is True and compiled['phone_operations']==0
         and all(row['returncode']==0 and row['stderr']=='' for row in compiled['commands']),'actual production frontend compilation required')
    need(history['schema']=='hepta.030.monitor-completion-overlay-host-build.v1' and history['passed'] is False
         and 'PROFILE_SCOPE_MISMATCH' in history['error'] and len(history['commands'])==6,'original failed test fixture history must remain explicit')
    for index,row in enumerate(history['commands']):
        need(row['returncode']==(1 if index==5 else 0) and row['timed_out'] is False,'historical production commands differ')
        out=inputs.read(row['stdout']);inputs.read(row['stderr'])
        if row['name']=='apply-exact-029-overlay':need(out==fixed(p,inputs,PROOF),'actual overlay stdout differs')
    f.update(donor=donor,method_proof=proof,regression=regression,
        delivery={'schema':'hepta.030.exact-completion-donor.v1','scope':SCOPE,'donor':frozen(DONOR),'tested_candidate':frozen(CANDIDATE),
          'refs':{'method_proof':frozen(PROOF),'host_regression':frozen(REGRESSION),'source_compile':frozen(COMPILE),'original_fixture_failure':frozen(OVERLAY_RUN)},
          'sources':sources['sources'],'source_manifest':ref(p.file_id(SOURCES)),'phone_qualified':False,'signed':False,'installed':False})
    return f
def preflight(p,inputs):return functional_delivery(p,inputs,parent029(p,inputs))
