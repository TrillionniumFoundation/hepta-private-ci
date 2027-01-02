"""Exact read-only input contract for functional029; no phone or signing I/O."""
import hashlib, re, sys, types
from pathlib import Path
import xml.etree.ElementTree as ET
ROOT=Path('/home/qq/hepta-razr-daf91a-20261231/release022')
TASK=ROOT/'product029-flight-async-r1'
UI=ROOT/'product-entry031-r1'
FIX=Path('/home/qq/hepta-razr-d1b5e200-controller028-r1/flight-async-scope-r1')
VERSION=568766029
VERSION_NAME='0.568766029.0-hcsn-local-bg'
SCOPE='FUNCTIONAL_FLIGHT_ASYNC_READ_SCOPE_FIX'
MAIN='org/trillionnium/hepta/local/MainActivity.class'
MAIN_SHA='685bb49fe960db60db9e9dd3134ea476ddc6c46b94a73cdd22efc756ccc4dd16'
PREFIX='org/trillionnium/hepta/local/'
TARGETS={PREFIX+'GeneralAppHcsnSearchProposal$Proposal.class',PREFIX+'GeneralAppHcsnSearchProposal$Request.class',PREFIX+'GeneralAppSearchOrigin.class'}
REPLACEMENTS={'AndroidManifest.xml','classes.dex','assets/hepta-build-identity.json'}
CERT='202d00f853589c753069189086e0c76cb308d11745c33e70200985e4de3129d5'
BUILDER027=ROOT/'continuation028-build-source-r7/packager/package027.py'
BUILDER027_SHA='51a6187e08a06e5f51df0b53dcc7e2ea51c7294dcb14115a2bdadd8d71e32524'
PARENT_GATE=UI/'controller_factory_ui_gate028.py'
PARENT_GATE_SHA='c1380674a47c6f0dd2e6ca5797a0c55555d68a9424b576abd2950d664496e50a'
BUILD027=ROOT/'continuation028-apk-build-r5/BUILD-RESULT.json'
BUILD028=UI/'package028-verify-r2/BUILD-RESULT.json'
SIGNED028=ROOT/'release568766028-r1/sign-r1/hepta-local-0.568766028.0-hcsn-local-bg.apk'
SIGN028=SIGNED028.parent/'RESULT.json'
SIGNING028=SIGNED028.parent.parent/'SIGNING-INPUT.json'
DELIVERY=FIX/'delivery-r2/DELIVERY.json'
FIXED={BUILD027:(219661,'b66c2aa1f758ba786d3d820358bf2a02ab36eb09a814a17b1ae9848758350736'),BUILD028:(201666,'581d96f866bb6b924a9fbb4f717e6cb225959f2a4582ef2b00325801230cce46'),SIGN028:(3823,'a3455e34fd78ec27cc646d50301846d5be6668b7fcc475efe8a18cd0992d094b'),SIGNED028:(110207648,'dd2848d9c394215dfc5b36f700cd287d63047f77d4f6b2959fbffd125a15d6c8'),DELIVERY:(7642,'93cb61257e983c9da395a1da23aa111bf5e834df677644b4d9145bf9d9fa84b4')}
def need(ok,why):
    if not ok: raise RuntimeError(why)
def sha(raw): return hashlib.sha256(raw).hexdigest()
def ref(row): return {k:row[k] for k in ('path','bytes','sha256')}
def load_module(path,digest,name):
    raw=path.read_bytes();need(path.resolve(strict=True)==path and sha(raw)==digest,'pinned source differs: '+str(path))
    mod=types.ModuleType(name);mod.__file__=str(path);exec(compile(raw,str(path),'exec'),mod.__dict__)
    need(path.read_bytes()==raw,'source changed while loading');return mod

def signature_member(name):
    return re.fullmatch(r'META-INF/(?:MANIFEST\.MF|[^/]+\.(?:SF|RSA|DSA|EC))',name.upper()) is not None

def fixed(p,inputs,path):
    size,digest=FIXED[path];return inputs.read({'path':str(path),'bytes':size,'sha256':digest},512*1024*1024)

def updated_manifest(raw):
    ns='{http://schemas.android.com/apk/res/android}';text=raw.decode('utf-8');old=ET.fromstring(text)
    need(old.get(ns+'versionCode')=='568766028' and old.get(ns+'versionName')=='0.568766028.0-hcsn-local-bg','actual028 manifest required')
    for before,after in [('android:versionCode="568766028"','android:versionCode="568766029"'),('android:versionName="0.568766028.0-hcsn-local-bg"','android:versionName="'+VERSION_NAME+'"')]:
        need(text.count(before)==1,'unique manifest literal required');text=text.replace(before,after)
    fresh=ET.fromstring(text)
    for key in ('versionCode','versionName'): fresh.set(ns+key,old.get(ns+key))
    need(ET.tostring(old)==ET.tostring(fresh),'manifest changed outside two versions')
    return text.encode('utf-8')

def normalize_manifest_tree(raw):
    counts={'versionCode':0,'versionName':0};lines=[]
    for line in raw.decode('utf-8').splitlines():
        key=next((k for k in counts if re.search(r'\bA: (?:android:|http://schemas\.android\.com/apk/res/android:)'+k+r'\(',line)),None)
        if key: counts[key]+=1;line=line.split('=',1)[0]+'=<VERSION>'
        lines.append(line)
    need(counts=={'versionCode':1,'versionName':1},'compiled manifest versions not unique')
    return '\n'.join(lines)

def parent028(p,inputs):
    inputs.check(p.file_id(Path(__file__).resolve()))
    inputs.read({'path':str(BUILDER027),'sha256':BUILDER027_SHA})
    old=p.parse(fixed(p,inputs,BUILD027));parent=p.parse(fixed(p,inputs,BUILD028))
    sign=p.parse(fixed(p,inputs,SIGN028));signed_raw=fixed(p,inputs,SIGNED028)
    signing_ref=ref(p.file_id(SIGNING028))
    need(signing_ref['sha256']==sign['input_sha256'],'parent signing input not bound to actual signed result')
    signing=p.parse(inputs.read(signing_ref))
    inputs.read({'path':str(PARENT_GATE),'bytes':19566,'sha256':PARENT_GATE_SHA})
    gate=load_module(PARENT_GATE,PARENT_GATE_SHA,'frozen028_parent_gate')
    request={'build_result':ref(p.file_id(BUILD028)),'sign_result':ref(p.file_id(SIGN028)),
             'signing_input':signing_ref,'signed_apk':ref(p.file_id(SIGNED028))}
    proof=gate.verify_actual028(request)
    need(proof['passed'] is True and proof['product']['version_code']==568766028,'qualified actual028 required')
    need(old['passed'] is True and old['version_code']==568766027,'original027 toolchain binding required')
    cfg=p.parse(inputs.read(old['inputs']));tc_raw=inputs.read(cfg['toolchain'])
    need(sha(tc_raw)==p.TOOLCHAIN_SHA,'original pinned toolchain required');tc=p.parse(tc_raw)
    tools={k:inputs.check(tc['pins'][k]) for k in p.REQUIRED_TOOLS}
    for pin in tc['jdk_files']+tc['dependencies']: inputs.check(pin)
    for k in p.SUPPORT_KEYS: inputs.check(tc['support'][k])
    inputs.check(cfg['legacy_builder018'])
    need(parent['compiled_jar']['bytes']==8340406 and parent['compiled_jar']['sha256']=='adb6870d8e958b13e21aeeb444abb83a55a722dae7784d81a99d0a20fd6f8314','complete actual028 JAR required')
    classes=p.zip_items(inputs.read(parent['compiled_jar'],32*1024*1024))
    need(len(classes)==2828 and sha(classes[MAIN])==MAIN_SHA,'Main028 class identity differs')
    signed=p.zip_items(signed_raw);signatures=sorted(n for n in signed if signature_member(n))
    base={n:v for n,v in signed.items() if not signature_member(n)}
    need(len(base)==54 and base==p.zip_items(inputs.read(parent['apk'],512*1024*1024)),'qualified signed/unsigned028 payload equality required')
    identity=p.parse(base['assets/hepta-build-identity.json'])
    need(identity['version_code']==568766028 and identity['incremental028']['scope']=='UI_GUIDANCE_ONLY','parent identity differs')
    manifest=updated_manifest(inputs.read(parent['manifest_source']))
    return dict(parent=parent,parent027=old,signing=signing,parent_proof=proof,parent_request=request,cfg=cfg,tc=tc,tools=tools,
                classes=classes,base=base,identity=identity,manifest=manifest,signatures=signatures)

def functional_delivery(p,inputs,f):
    d=p.parse(fixed(p,inputs,DELIVERY))
    need(d['schema']=='hepta.hcsn-read-scope-functional-overlay-delivery.v1' and d['passed'] is True
         and d['scope']=='FUNCTIONAL_CHANGE_REQUIRES_568766029' and d['phone_qualified'] is False
         and d['signed'] is False and d['installed'] is False and d['raw_source_full_recompile_rejected'] is True,
         'qualified HOST-only three-entry donor required')
    need(d['preserved_unrelated_actual_route_methods']==8 and d['method_delta_existing_modified']==7 and d['method_delta_added']==3,'exact method-overlay scope required')
    need(ref(d['refs']['actual028'])==ref(f['parent']['compiled_jar']) and ref(d['refs']['actual027'])==ref(f['parent027']['compiled_jar']),'donor parent JAR binding differs')
    for pin in list(d['refs'].values())+d['sources']: inputs.check(pin)
    donor=p.zip_items(inputs.read(d['donor']))
    need(set(donor)==TARGETS and len(d['entries'])==3 and {r['name'] for r in d['entries']}==TARGETS,'donor must contain exactly three production classes')
    old=p.zip_items(inputs.read(d['refs']['actual027'],32*1024*1024))
    merged=p.zip_items(inputs.read(d['refs']['merged'],32*1024*1024))
    need(set(merged)==set(old) and {n for n in old if old[n]!=merged[n]}==TARGETS,'tested merged donor provenance differs')
    for row in d['entries']:
        name=row['name'];before=f['classes'][name];after=donor[name]
        need(row['actual028_before_equal_actual027'] is True and old[name]==before and merged[name]==after
             and p.pin(before)=={'bytes':row['before_bytes'],'sha256':row['before_sha256']}
             and p.pin(after)=={'bytes':row['after_bytes'],'sha256':row['after_sha256']},'donor class linkage differs: '+name)
    method=p.parse(inputs.read(d['refs']['method_proof']))
    need(method['schema']=='hepta.hcsn-read-scope-exact-method-delta.v1'
         and ref(method['actual'])==ref(d['refs']['actual027']) and ref(method['candidate'])==ref(d['refs']['merged'])
         and method['payload']=={'entries':2828,'changed':sorted(TARGETS),'unchanged':2825}
         and method['unchanged_existing_methods']==96 and method['new_methods']==3
         and method['preserves_later_prepared_input_overlay'] is True,'exact method preservation proof required')
    need(len(method['method_delta'])==10 and sum(r['before'] is True and r['after'] is True for r in method['method_delta'])==7
         and sum(r['before'] is False and r['after'] is True for r in method['method_delta'])==3,'unexpected method changes')
    regression=p.parse(inputs.read(d['refs']['host_regression']))
    need(regression['schema']=='hepta.hcsn-read-scope-host-regression.v1' and regression['passed'] is True and regression['phone_qualified'] is False
         and ref(regression['candidate'])==ref(d['refs']['merged']) and regression['outcomes']==d['host_test_outcomes'],'actual regression not bound to donor')
    inputs.check(regression['test_platform_fakes'])
    need([r['label'] for r in regression['commands']]==['compile','baseline','fixed'],'actual regression command cohort differs')
    for command in regression['commands']:
        need(command['returncode']==0,'actual regression command failed')
        stdout=inputs.read(command['stdout']);inputs.read(command['stderr'])
        if command['label'] in ('baseline','fixed'):
            variant=command['label'];index=0 if variant=='baseline' else 1
            outcome=regression['outcomes'][index]
            need(p.parse(stdout)==outcome and outcome['variant']==variant and outcome['passed'] is True
                 and outcome['checks']==(29 if index==0 else 140) and outcome['expected_refusals']==(11 if index==0 else 47)
                 and outcome['phone_operations']==0 and outcome['input_operations']==0 and outcome['gpu_npu_executed'] is False,
                 'real regression stdout/outcome mismatch')
    f.update(delivery=d,donor=donor,method_proof=method,regression=regression)
    return f

def preflight(p,inputs): return functional_delivery(p,inputs,parent028(p,inputs))
