"""Exact actual032 -> one-class033 contract; no phone or private-key I/O."""
import hashlib,re,sys,types,json
from pathlib import Path
import xml.etree.ElementTree as ET
ROOT=Path('/home/qq/hepta-razr-daf91a-20261231/release022')
TASK=ROOT/'product033-selected-history-scope-r1'
PARENT=ROOT/'product032-readonly-lifecycle-r1'
UI=ROOT/'product-entry031-r1'
FIX=Path('/home/qq/hepta-razr-d1b5e200-calculator032-recents-r1')
VERSION=568766033
VERSION_NAME='0.568766033.0-hcsn-local-bg'
SCOPE='FUNCTIONAL_SELECTED_HISTORY_SCOPE_DISCOVERY'
MAIN='org/trillionnium/hepta/local/MainActivity.class'
MAIN_SHA='685bb49fe960db60db9e9dd3134ea476ddc6c46b94a73cdd22efc756ccc4dd16'
PREFIX='org/trillionnium/hepta/background/'
OWNER=PREFIX+'PublicDormantRecentRead'
COMMON='(Ljava/lang/String;L'+PREFIX+'ProfileInstallation;L'+PREFIX+'ProfileTaskPolicy$Snapshot;JJLjava/util/function/LongSupplier;L'+PREFIX+'ProfileTaskPolicy$MonitorRead$Scope;'
EXPECTED_METHODS={OWNER:[
    'physicalScopeSelectedIfPresent'+COMMON+')L'+PREFIX+'ProfileTaskPolicy$Snapshot;',
    'taskLocationScopeSelectedIfPresent'+COMMON+'L'+PREFIX+'PublicOwnGroupTaskFence;I)L'+PREFIX+'ProfileTaskFragments$LocationRead;']}
ADDED_METHOD='detectSelectedForScope'+COMMON+')L'+PREFIX+'SelectedUnassignedRecents;'
TARGETS={OWNER+'.class'}
ADDED=set()
REPLACEMENTS={'AndroidManifest.xml','classes.dex','assets/hepta-build-identity.json'}
CERT='202d00f853589c753069189086e0c76cb308d11745c33e70200985e4de3129d5'
BUILDER027=ROOT/'continuation028-build-source-r7/packager/package027.py'
BUILDER027_SHA='51a6187e08a06e5f51df0b53dcc7e2ea51c7294dcb14115a2bdadd8d71e32524'
BUILD027=ROOT/'continuation028-apk-build-r5/BUILD-RESULT.json'
BUILD032=PARENT/'build-r1/BUILD-RESULT.json'
SIGNED032=ROOT/'release568766032-r1/sign-r1/hepta-local-0.568766032.0-hcsn-local-bg.apk'
SIGN032=SIGNED032.parent/'RESULT.json'
SIGNING032=SIGNED032.parent.parent/'SIGNING-INPUT.json'
PARENT_GATE=PARENT/'source-gate-r1/controller_factory_functional_gate032.py'
PARENT_GATE_SHA='48a64aebf3768298248e8fde05254e859ce2444165345348894a77183889c2b2'
PARENT_CONTRACT=PARENT/'source-r1/product032_contract.py'
PARENT_CONTRACT_SHA='f19a00a65a20d968c0fd613918da376d72042560cdff745b3ff0a035ccf8960c'
DELIVERY=FIX/'delivery033-r1/DELIVERY.json'
DONOR=FIX/'delivery033-r1/hepta033-scope-discovery-donor.jar'
CANDIDATE=FIX/'scope-discovery-fix-r1/hepta-032-scoped-discovery-candidate.jar'
FIXED={
 BUILD027:(219661,'b66c2aa1f758ba786d3d820358bf2a02ab36eb09a814a17b1ae9848758350736'),
 BUILD032:(219125,'96a5faec3b08391f974b9a28857e6404b9963b0da70007da6b1d1ed13dfd0350'),
 SIGN032:(4178,'325629b120aad81592f81e387b901980736344820bf144d2fcee8a575f2453cc'),
 SIGNED032:(110232224,'7b12bdeb85afb65175d817ae82ad7d62e8986b5562f7be5f2f943a2102721905'),
 SIGNING032:(10009,'35767c1cc234efaedb05a0397f587c41b2f7d3fc76eb19b2fd0f84d75e2bf07d'),
 DELIVERY:(4079,'00c7c816231de3a5fae033c91690871b13f8bca5a79d0721dc75b7292e314aee'),
 DONOR:(14110,'1cc186a2a6800b8b7f2ddd7a718eb9a8927cdc11a4ca0ecc4265509e7fc25da4'),
 CANDIDATE:(8368909,'18c1a2c9e9d44ba08058cff5de6956eb0ddccd549ae55fbf1cdf13e6942d84f8')}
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
    need(old.get(ns+'versionCode')=='568766032' and old.get(ns+'versionName')=='0.568766032.0-hcsn-local-bg','actual032 manifest required')
    for a,b in [('android:versionCode="568766032"','android:versionCode="568766033"'),('android:versionName="0.568766032.0-hcsn-local-bg"','android:versionName="'+VERSION_NAME+'"')]:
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

def parent032(p,inputs):
    inputs.check(p.file_id(Path(__file__).resolve()));inputs.read({'path':str(BUILDER027),'sha256':BUILDER027_SHA})
    old=p.parse(fixed(p,inputs,BUILD027));parent=p.parse(fixed(p,inputs,BUILD032))
    sign=p.parse(fixed(p,inputs,SIGN032));signing=p.parse(fixed(p,inputs,SIGNING032));signed_raw=fixed(p,inputs,SIGNED032)
    need(sign['input_sha256']==FIXED[SIGNING032][1],'actual032 signing configuration not bound')
    inputs.read({'path':str(PARENT_GATE),'bytes':15299,'sha256':PARENT_GATE_SHA})
    gate=load_module(PARENT_GATE,PARENT_GATE_SHA,'frozen032_parent_gate')
    request=dict(build_result=frozen(BUILD032),sign_result=frozen(SIGN032),signing_input=frozen(SIGNING032),signed_apk=frozen(SIGNED032))
    proof=gate.verify_actual032(request)
    need(proof['passed'] is True and proof['product']['version_code']==568766032,'qualified actual032 required')
    need(old['passed'] is True and old['version_code']==568766027,'original027 toolchain required')
    cfg=p.parse(inputs.read(old['inputs']));tc_raw=inputs.read(cfg['toolchain'])
    need(sha(tc_raw)==p.TOOLCHAIN_SHA,'original toolchain digest differs');tc=p.parse(tc_raw)
    tools={k:inputs.check(tc['pins'][k]) for k in p.REQUIRED_TOOLS}
    for pin in tc['jdk_files']+tc['dependencies']:inputs.check(pin)
    for key in p.SUPPORT_KEYS:inputs.check(tc['support'][key])
    inputs.check(cfg['legacy_builder018'])
    need(parent['compiled_jar']['bytes']==8368658 and parent['compiled_jar']['sha256']=='185f8321ce35b252e9f5163237f61330c987753ce71f7c282b68a1efc0e97378','complete actual032 JAR required')
    classes=p.zip_items(inputs.read(parent['compiled_jar'],32*1024*1024));need(len(classes)==2839 and sha(classes[MAIN])==MAIN_SHA,'actual032/Main028 identity differs')
    inputs.read({'path':str(PARENT_CONTRACT),'bytes':16102,'sha256':PARENT_CONTRACT_SHA})
    old_contract=load_module(PARENT_CONTRACT,PARENT_CONTRACT_SHA,'frozen032_lineage')
    need(len(old_contract.CLASS_PINS)==15 and all(sha(classes[n])==h for n,h in old_contract.CLASS_PINS.items()),'fifteen original032 production classes required')
    need(not TARGETS.intersection(old_contract.CLASS_PINS),'033 must not overwrite032 lifecycle classes')
    signed=p.zip_items(signed_raw);signatures=sorted(n for n in signed if signature_member(n));base={n:v for n,v in signed.items() if not signature_member(n)}
    need(len(base)==54 and base==p.zip_items(inputs.read(parent['apk'],512*1024*1024)),'actual032 signed/unsigned payload equality required')
    identity=p.parse(base['assets/hepta-build-identity.json'])
    need(identity['version_code']==568766032 and identity['incremental032']['scope']=='FUNCTIONAL_EXPLICIT_READONLY_CUSTODY_AND_ERROR_EVIDENCE','actual032 identity differs')
    return dict(parent=parent,parent027=old,signing=signing,parent_proof=proof,parent_request=request,cfg=cfg,tc=tc,tools=tools,
                classes=classes,base=base,identity=identity,manifest=updated_manifest(inputs.read(parent['manifest_source'])),signatures=signatures,
                lineage032_pins=dict(old_contract.CLASS_PINS))

def functional_delivery(p,inputs,f):
    d=p.parse(fixed(p,inputs,DELIVERY));donor=p.zip_items(fixed(p,inputs,DONOR))
    merged=p.zip_items(fixed(p,inputs,CANDIDATE));old=f['classes']
    need(d['schema']=='hepta.functional033.selected-history-scope-donor.v1' and d['passed'] is True and d['scope']==SCOPE
         and d['candidate_version_code']==VERSION and d['candidate_version_name']==VERSION_NAME
         and ref(d['parent_jar'])==ref(f['parent']['compiled_jar'])
         and ref(d['donor_jar'])==frozen(DONOR) and ref(d['candidate_jar'])==frozen(CANDIDATE),'exact actual032 donor required')
    need(set(donor)==TARGETS and set(merged)==set(old) and {n for n in old if old[n]!=merged[n]}==TARGETS
         and all(merged[n]==donor[n] and p.pin(donor[n])==d['class_pin'] for n in TARGETS),'one exact qualified production class only')
    need(d['class_entry']==OWNER+'.class' and d['changed_entries']==[OWNER+'.class']
         and d['unchanged_jar_entries']==2838 and d['modified_existing_methods']==2
         and d['unchanged_existing_methods']==39 and d['added_private_methods']==1,'qualified minimal method counts')
    for key in ('strict_home_history_and_final_fence_unchanged','original_deadlines_preserved'):
        need(d[key] is True,'preservation boundary '+key)
    need(d['phone_qualification'] is False and d['installed'] is False and d['phone_operations']==0
         and d['new_owner_or_action_or_cleanup_authority'] is False
         and d['complete_retained_reader_inputs_fabricated'] is False,'HOST-only scope; no fabricated ownership or retained read')
    names=('method_proof','host_regression','caller_binding','source_patch','helper_source','reproduction_result','dependencies')
    refs={k:ref(d[k]) for k in names};records={}
    for key in names:
        raw=inputs.read(refs[key]);records[key]=p.parse(raw) if key not in ('source_patch','helper_source') else raw
    mp=records['method_proof'];reg=records['host_regression'];rr=records['reproduction_result'];deps=records['dependencies']
    need(mp['unchanged_old_methods']==39 and mp['added_method']=='detectSelectedForScope'
         and {r['method'] for r in mp['changed_methods']}=={'physicalScopeSelectedIfPresent','taskLocationScopeSelectedIfPresent'}
         and len(mp['changed_methods'])==2 and mp['exact_reverse_of_two_call_redirects'] is True
         and mp['parent_other_methods_preserved'] is True,'exact reverse-of-two-call-redirect proof')
    need(reg['passed'] is True and reg['summary']['checks']==29 and reg['summary']['expected_refusals']==20
         and reg['summary']['phone_operations']==0
         and reg['summary']['complete_phone_or_retained_reader_qualification'] is False,'actual bounded 29-check HOST cohort')
    need(rr['passed'] is True and rr['phone_operations']==0 and ref(rr['parent_jar'])==ref(f['parent']['compiled_jar'])
         and rr['method_proof']==mp and rr['summary']==reg['summary']
         and all(rr['donor_jar'][k]==frozen(DONOR)[k] for k in ('bytes','sha256'))
         and all(rr['merged_class'][k]==d['class_pin'][k] for k in ('bytes','sha256')),'independent source reproduction required')
    need(all(c['exit_code']==0 for c in rr['commands']),'reproduction commands failed')
    for c in rr['commands']:
        for key in ('stdout','stderr'):inputs.check(c[key])
    need(ref(deps['parent_jar'])==ref(f['parent']['compiled_jar']) and ref(deps['donor_jar'])==frozen(DONOR)
         and deps['merged_class']==d['class_pin'],'source reproduction pinned production inputs')
    source=[]
    for row in deps['bundle_inputs']:
        path=Path(row['path']);relative=Path(row['relative_path'])
        need(not relative.is_absolute() and '..' not in relative.parts
             and path==FIX/'delivery033-r1'/relative,'exact frozen source or fixture path required')
        inputs.check(row)
        if relative.parts[0]=='source':source.append(ref(row))
    source.extend([refs['helper_source'],refs['source_patch']])
    need(len(source)==4 and len({r['path'] for r in source})==4,'two Java sources plus exact helper and patch provenance')
    need(records['helper_source'] and sha(records['helper_source'])=='814a315db37a428582209754cff1f6531d1fd9e073cfda21fa57948cfa5ee7d0'
         and sha(records['source_patch'])=='88e0b08804f6c21d5ecaea60842c0ee4a37eb6cee081ee232e2f98e043b37f40','reviewed minimal source delta required')
    need(all(sha(merged[n])==h for n,h in f['lineage032_pins'].items()),'all fifteen original032 classes preserved')
    refs['donor_delivery']=frozen(DELIVERY)
    f.update(donor=donor,method_proof=mp,regression=reg,delivery={
        'schema':'hepta.033.selected-history-scope-donor.v1','scope':SCOPE,'donor':frozen(DONOR),'tested_candidate':frozen(CANDIDATE),
        'refs':refs,'sources':source,'source_manifest':refs['dependencies'],
        'phone_qualified':False,'old_phone_owner_resolved':False,'signed':False,'installed':False,
        'original_lease_rpc_and_freshness_deadlines_preserved':True,'strict_home_history_and_final_fence_unchanged':True,
        'new_owner_or_action_or_cleanup_authority':False,'complete_retained_reader_inputs_fabricated':False,
        'original032_fifteen_class_pins':f['lineage032_pins']})
    return f
def preflight(p,inputs):return functional_delivery(p,inputs,parent032(p,inputs))
