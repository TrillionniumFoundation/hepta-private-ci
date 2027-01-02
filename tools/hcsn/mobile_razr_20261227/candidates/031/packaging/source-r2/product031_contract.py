"""Exact actual030 -> functional031 contract. Read only; no phone/key I/O."""
import hashlib,re,sys,types
from pathlib import Path
import xml.etree.ElementTree as ET
ROOT=Path('/home/qq/hepta-razr-daf91a-20261231/release022')
TASK=ROOT/'product031-current-history-r1'
PARENT=ROOT/'product030-monitor-completion-r1'
UI=ROOT/'product-entry031-r1'
FIX=Path('/home/qq/hepta-razr-d1b5e200-controller030-r1/flight-g1-history-read-r1')
VERSION=568766031
VERSION_NAME='0.568766031.0-hcsn-local-bg'
SCOPE='FUNCTIONAL_SAME_CENSUS_HISTORY_PREFIX'
MAIN='org/trillionnium/hepta/local/MainActivity.class'
MAIN_SHA='685bb49fe960db60db9e9dd3134ea476ddc6c46b94a73cdd22efc756ccc4dd16'
PREFIX='org/trillionnium/hepta/background/'
TARGETS={PREFIX+'ProfileOwnedTask.class',PREFIX+'ProfileTaskPlatform.class',PREFIX+'BackgroundTaskOrganizer.class'}
ADDED={PREFIX+'PublicCurrentHistoryRead.class'}
REPLACEMENTS={'AndroidManifest.xml','classes.dex','assets/hepta-build-identity.json'}
CERT='202d00f853589c753069189086e0c76cb308d11745c33e70200985e4de3129d5'
BUILDER027=ROOT/'continuation028-build-source-r7/packager/package027.py'
BUILDER027_SHA='51a6187e08a06e5f51df0b53dcc7e2ea51c7294dcb14115a2bdadd8d71e32524'
BUILD027=ROOT/'continuation028-apk-build-r5/BUILD-RESULT.json'
BUILD030=PARENT/'build-r1/BUILD-RESULT.json'
SIGNED030=ROOT/'release568766030-r1/sign-r1/hepta-local-0.568766030.0-hcsn-local-bg.apk'
SIGN030=SIGNED030.parent/'RESULT.json'
SIGNING030=SIGNED030.parent.parent/'SIGNING-INPUT.json'
PARENT_GATE=PARENT/'source-gate-r1/controller_factory_functional_gate030.py'
PARENT_GATE_SHA='0492576b786dcf6cf31ace95b3a0b0fe61a51dc35b1709637ebc45928b8497b8'
REGRESSION=FIX/'test-r3/RESULT.json'
PROOF=FIX/'overlay-r1/OVERLAY-PROOF.json'
DONOR=FIX/'overlay-r1/hepta031-current-history-four-classes.jar'
CANDIDATE=FIX/'overlay-r1/hepta-actual030-current-history-candidate.jar'
COMPILE=FIX/'compile-r1/RESULT.json'
OVERLAY_RUN=FIX/'overlay-r1/RESULT.json'
SOURCES=Path(__file__).with_name('SOURCE-PINS.json')
SOURCES_SHA='e51c8aeef1a02d13a223fc5da6eaadc4ef5ef476e56d0c23d855b485c385838f'
FIXED={
 BUILD027:(219661, 'b66c2aa1f758ba786d3d820358bf2a02ab36eb09a814a17b1ae9848758350736'),
 BUILD030:(214360, '89bf7757fd5004321f5de1e4f8054c13325bce2172abea6bd69398f355b2ff8c'),
 SIGN030:(4169, 'b66fe9a547fc51b7033285825748aff71a164588ac24363695ac57064421e487'),
 SIGNED030:(110211744, 'ea52b9b2f5628439a23918e371bb3275d4bce68a83a4e161bd45e1213649176e'),
 SIGNING030:(10045, 'fc8015741ec9296d040788e3444e77a0361915693db2e8ecd4e1f8a3540a6df2'),
 REGRESSION:(8650, '3da7d0db7dfc30af838792a3ed75158e257ad5bae8f1b49f4bf5593e3a2ef9b2'),
 PROOF:(2557, '182b2c5ae65bd7445f10a7a409db3657a5e20b568c445f944a304d4f3c5b445e'),
 DONOR:(80163, '4e9f78fb8ffa358dc7068ce303d712a26562758bc453edac8508e441f1957bb5'),
 CANDIDATE:(8391089, '14682adaa11c387d432e02eefb3ba00b955bca69217317e660f6cce6ae644477'),
 COMPILE:(2578, 'ef9f8025c2225b9e2be135a99bd8e07b41626c07d75f7af358ec5b8e22b531d5'),
 OVERLAY_RUN:(4811, '5106b0039da499451dcc66e9ee1ce4d379cccbc95b217f3332d58b7ce26cf66c')}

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
    need(old.get(ns+'versionCode')=='568766030' and old.get(ns+'versionName')=='0.568766030.0-hcsn-local-bg','actual030 manifest required')
    for a,b in [('android:versionCode="568766030"','android:versionCode="568766031"'),('android:versionName="0.568766030.0-hcsn-local-bg"','android:versionName="'+VERSION_NAME+'"')]:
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

def parent030(p,inputs):
    inputs.check(p.file_id(Path(__file__).resolve()));inputs.read({'path':str(BUILDER027),'sha256':BUILDER027_SHA})
    old=p.parse(fixed(p,inputs,BUILD027));parent=p.parse(fixed(p,inputs,BUILD030))
    sign=p.parse(fixed(p,inputs,SIGN030));signing=p.parse(fixed(p,inputs,SIGNING030));signed_raw=fixed(p,inputs,SIGNED030)
    need(sign['input_sha256']==FIXED[SIGNING030][1],'actual030 signing configuration not bound')
    inputs.read({'path':str(PARENT_GATE),'bytes':21363,'sha256':PARENT_GATE_SHA})
    gate=load_module(PARENT_GATE,PARENT_GATE_SHA,'frozen030_parent_gate')
    request=dict(build_result=frozen(BUILD030),sign_result=frozen(SIGN030),signing_input=frozen(SIGNING030),signed_apk=frozen(SIGNED030))
    proof=gate.verify_actual030(request)
    need(proof['passed'] is True and proof['product']['version_code']==568766030,'qualified actual030 required')
    need(old['passed'] is True and old['version_code']==568766027,'original027 toolchain required')
    cfg=p.parse(inputs.read(old['inputs']));tc_raw=inputs.read(cfg['toolchain'])
    need(sha(tc_raw)==p.TOOLCHAIN_SHA,'original toolchain digest differs');tc=p.parse(tc_raw)
    tools={k:inputs.check(tc['pins'][k]) for k in p.REQUIRED_TOOLS}
    for pin in tc['jdk_files']+tc['dependencies']:inputs.check(pin)
    for key in p.SUPPORT_KEYS:inputs.check(tc['support'][key])
    inputs.check(cfg['legacy_builder018'])
    need(parent['compiled_jar']['bytes']==8343878 and parent['compiled_jar']['sha256']=='6e454673249d4dbf7fb0550e3b848a18b614c722b9846ce7fc913cbc68737dc4','complete actual030 JAR required')
    classes=p.zip_items(inputs.read(parent['compiled_jar'],32*1024*1024));need(len(classes)==2829 and sha(classes[MAIN])==MAIN_SHA,'actual030/Main028 identity differs')
    signed=p.zip_items(signed_raw);signatures=sorted(n for n in signed if signature_member(n));base={n:v for n,v in signed.items() if not signature_member(n)}
    need(len(base)==54 and base==p.zip_items(inputs.read(parent['apk'],512*1024*1024)),'actual030 signed/unsigned payload equality required')
    identity=p.parse(base['assets/hepta-build-identity.json'])
    need(identity['version_code']==568766030 and identity['incremental030']['scope']=='FUNCTIONAL_EXACT_COMPLETED_RPC_MONITOR_DISCARD','actual030 identity differs')
    return dict(parent=parent,parent027=old,signing=signing,parent_proof=proof,parent_request=request,cfg=cfg,tc=tc,tools=tools,
                classes=classes,base=base,identity=identity,manifest=updated_manifest(inputs.read(parent['manifest_source'])),signatures=signatures)

def functional_delivery(p,inputs,f):
    proof=p.parse(fixed(p,inputs,PROOF));regression=p.parse(fixed(p,inputs,REGRESSION))
    donor=p.zip_items(fixed(p,inputs,DONOR));merged=p.zip_items(fixed(p,inputs,CANDIDATE));old=f['classes']
    need(proof['schema']=='hepta.031.current-history-method-overlay.v1' and proof['passed'] is True
         and proof['actual030']==p.pin(inputs.read(f['parent']['compiled_jar'],32*1024*1024))
         and proof['candidate']=={k:frozen(CANDIDATE)[k] for k in ('bytes','sha256')}
         and proof['donor']=={k:frozen(DONOR)[k] for k in ('bytes','sha256')},'exact actual030 overlay proof required')
    need(set(donor)==TARGETS|ADDED and set(merged)==set(old)|ADDED
         and {n for n in old if old[n]!=merged[n]}==TARGETS
         and all(merged[n]==donor[n] for n in TARGETS|ADDED),'four production classes only')
    need(len(proof['classes'])==3 and {r['entry'] for r in proof['classes']}==TARGETS
         and proof['new_class'] in ADDED and proof['new_class_pin']==p.pin(donor[proof['new_class']]),'exact helper class proof')
    methods={
      PREFIX+'ProfileOwnedTask.class':('currentRecentsOnce(Lorg/trillionnium/hepta/background/BackgroundOwnedSingleTask$Task;Lorg/trillionnium/hepta/background/BackgroundOwnedSingleTask$Task;Lorg/trillionnium/hepta/background/ProfilePermissionTransient$Proof;ZJJ)Lorg/trillionnium/hepta/background/ProfileTaskPolicy$Recents;',1,False,209),
      PREFIX+'ProfileTaskPlatform.class':('openCurrentHistoryRead(JJ)Lorg/trillionnium/hepta/background/PublicCurrentHistoryRead;',0,True,59),
      PREFIX+'BackgroundTaskOrganizer.class':('currentHistoryTaskRead(Ljava/lang/Object;JJLjava/util/function/LongSupplier;)Lorg/trillionnium/hepta/background/BackgroundTaskOrganizer$PublicTaskRead;',0,True,54)}
    for row in proof['classes']:
        name=row['entry'];method,changed,added,unchanged=methods[name]
        need(row['before']==p.pin(old[name]) and row['after']==p.pin(donor[name])
             and row['method']==method and row['modified_old_methods']==changed
             and row['new_method'] is added and row['unchanged_old_methods']==unchanged,'exact method donor linkage: '+name)
    need(proof['unchanged_original_entries']==2826 and proof['unchanged_old_methods']==322
         and proof['old_methods_modified']==1 and proof['old_class_methods_added']==2
         and proof['original_read_started_not_rebased'] is True
         and proof['original_1500ms_and_rpc_bounds_preserved'] is True
         and proof['reader_schedule_and_validator_bytecode_unchanged'] is True
         and proof['main028_async029_monitor030_and_prepared_input_overlays_preserved'] is True
         and proof['phone_operations']==0 and proof['business_goal_verified'] is False,'preservation boundary differs')
    need(regression['schema']=='hepta.031.history-test-build.v1' and regression['passed'] is True
         and regression['phone_operations']==0,'actual production-class regression required')
    commands=regression['commands'];need([r['name'] for r in commands]==['compile','baseline','fixed'],'regression cohort differs')
    for row in commands:need(row['exit_code']==0,'regression command failed')
    need(commands[0]['argv'][0]==str(f['tools']['javac']) if 'javac' in f['tools'] else
         commands[0]['argv'][0]==str(f['tools']['java'].with_name('javac')),'original javac required')
    expected_scope='actual merged routing/prefix lifecycle/deadline and unchanged schedule; Android/PM fixtures; no device or full foreign-census acceptance'
    for row in commands[1:]:
        name=row['name'];jar=f['parent']['compiled_jar']['path'] if name=='baseline' else str(CANDIDATE)
        need(row['argv']==[str(f['tools']['java']),'-Xverify:all','-cp',str(FIX/'test-r3/classes')+':'+jar+':'+str(f['tools']['android_jar']),
             'org.trillionnium.hepta.background.CurrentHistoryReadTest',name] and row['stderr']=='','actual verifier execution differs')
        outcome=p.parse(row['stdout'].splitlines()[0].encode())
        need(outcome=={'schema':'hepta.031.actual-class-history-tests.v1','passed':True,'revision':name,
             'checks':8 if name=='baseline' else 61,'expected_refusals':0 if name=='baseline' else 29,
             'phone_operations':0,'scope':expected_scope},'actual regression outcome differs')
    source_raw=inputs.read({'path':str(SOURCES),'bytes':8472,'sha256':SOURCES_SHA});sources=p.parse(source_raw)
    need(sources['schema']=='hepta.031.production-overlay-source-pins.v1' and len(sources['sources'])==14
         and len(sources['fixtures'])==11 and sources['test_fixtures_are_live_authority'] is False,'exact source manifest')
    for row in sources['sources']+sources['fixtures']:inputs.check(row)
    compiled=p.parse(fixed(p,inputs,COMPILE));overlay_run=p.parse(fixed(p,inputs,OVERLAY_RUN))
    need(compiled['schema']=='hepta.031.current-history-compile.v1' and compiled['passed'] is True
         and compiled['phone_operations']==0 and [r['name'] for r in compiled['commands']]==['baseline','candidate']
         and all(r['exit_code']==0 and r['stderr']=='' for r in compiled['commands']),'actual frontend compile')
    need(overlay_run['schema']=='hepta.031.current-history-overlay-build.v1' and overlay_run['passed'] is True
         and overlay_run['phone_operations']==0 and [r['name'] for r in overlay_run['commands']]==['compile-overlay','overlay']
         and all(r['exit_code']==0 and r['stderr']=='' for r in overlay_run['commands'])
         and p.parse(overlay_run['commands'][1]['stdout'].encode())==proof,'actual ASM output required')
    f.update(donor=donor,method_proof=proof,regression=regression,
        delivery={'schema':'hepta.031.same-census-history-donor.v1','scope':SCOPE,'donor':frozen(DONOR),'tested_candidate':frozen(CANDIDATE),
          'refs':{'method_proof':frozen(PROOF),'host_regression':frozen(REGRESSION),'source_compile':frozen(COMPILE),'overlay_build':frozen(OVERLAY_RUN)},
          'sources':sources['sources'],'source_manifest':ref(p.file_id(SOURCES)),'phone_qualified':False,'signed':False,'installed':False,
          'original_1500ms_deadline_preserved':True,'same_original_binder_and_raw_recents_only':True})
    return f
def preflight(p,inputs):return functional_delivery(p,inputs,parent030(p,inputs))
