#!/usr/bin/env python3
"""Derive only new031 build sources from the recorded passed030 sources."""
from pathlib import Path
import hashlib,json,re,subprocess,sys
ROOT=Path('/home/qq/hepta-razr-daf91a-20261231/release022')
PARENT=ROOT/'product030-monitor-completion-r1'
TASK=ROOT/'product031-current-history-r1'
FIX=Path('/home/qq/hepta-razr-d1b5e200-controller030-r1/flight-g1-history-read-r1')
def need(ok,s):
 if not ok:raise RuntimeError(s)
def sha(b):return hashlib.sha256(b).hexdigest()
def pin(p):
 b=p.read_bytes();return {'path':str(p),'bytes':len(b),'sha256':sha(b)}
def replace(s,a,b):
 need(s.count(a)==1,'unique source anchor: '+a);return s.replace(a,b)
def put(p,s):
 p.parent.mkdir(parents=True,exist_ok=True);raw=s.encode() if isinstance(s,str) else s
 if p.exists():need(p.read_bytes()==raw,'existing source differs')
 else:p.write_bytes(raw)
build_path=PARENT/'build-r1/BUILD-RESULT.json'
need(pin(build_path)['sha256']=='89bf7757fd5004321f5de1e4f8054c13325bce2172abea6bd69398f355b2ff8c','actual030 build pin')
build=json.loads(build_path.read_bytes())
for key in ['builder','input_contract']:
 r=build[key];b=Path(r['path']).read_bytes();need(sha(b)==r['sha256'] and len(b)==r['bytes'],'actual030 source pin')
contract=Path(build['input_contract']['path']).read_text()
contract=contract[:contract.index('def functional_delivery(')]
contract=replace(contract,"TASK=ROOT/'product030-monitor-completion-r1'","TASK=ROOT/'product031-current-history-r1'")
contract=replace(contract,"PARENT=ROOT/'product029-flight-async-r1'","PARENT=ROOT/'product030-monitor-completion-r1'")
contract=replace(contract,"FIX=Path('/home/qq/hepta-razr-d1b5e200-controller029-r1/flight-monitor-deadline-r1')","FIX=Path('/home/qq/hepta-razr-d1b5e200-controller030-r1/flight-g1-history-read-r1')")
contract=replace(contract,'VERSION=568766030','VERSION=568766031')
contract=replace(contract,"VERSION_NAME='0.568766030.0-hcsn-local-bg'","VERSION_NAME='0.568766031.0-hcsn-local-bg'")
contract=replace(contract,"SCOPE='FUNCTIONAL_EXACT_COMPLETED_RPC_MONITOR_DISCARD'","SCOPE='FUNCTIONAL_SAME_CENSUS_HISTORY_PREFIX'")
contract=replace(contract,"TARGETS={PREFIX+'ProfileTaskPolicy$MonitorRead.class',PREFIX+'BackgroundDisplayBroker$PublicPolicyFailureAudit.class',PREFIX+'BackgroundDisplayBroker.class'}","TARGETS={PREFIX+'ProfileOwnedTask.class',PREFIX+'ProfileTaskPlatform.class',PREFIX+'BackgroundTaskOrganizer.class'}")
contract=replace(contract,"ADDED={PREFIX+'GeneralMonitorRequestCompletion.class'}","ADDED={PREFIX+'PublicCurrentHistoryRead.class'}")
for old,new in [('BUILD029','BUILD030'),('SIGNED029','SIGNED030'),('SIGN029','SIGN030'),('SIGNING029','SIGNING030'),('parent029','parent030')]:
 contract=re.sub(r'\b'+old+r'\b',new,contract)
contract=replace(contract,"SIGNED030=ROOT/'release568766029-r1/sign-r1/hepta-local-0.568766029.0-hcsn-local-bg.apk'","SIGNED030=ROOT/'release568766030-r1/sign-r1/hepta-local-0.568766030.0-hcsn-local-bg.apk'")
contract=replace(contract,"PARENT_GATE=PARENT/'source-gate-r1/controller_factory_functional_gate029.py'","PARENT_GATE=PARENT/'source-gate-r1/controller_factory_functional_gate030.py'")
contract=replace(contract,"PARENT_GATE_SHA='74b1a8b350d5f04a9b11290885bdeda7aa6663153198f2da31b64e4a890fce80'","PARENT_GATE_SHA='0492576b786dcf6cf31ace95b3a0b0fe61a51dc35b1709637ebc45928b8497b8'")
for old,new in [
 ("REGRESSION=FIX/'test-r4/RESULT.json'","REGRESSION=FIX/'test-r3/RESULT.json'"),
 ("PROOF=FIX/'overlay-r3/OVERLAY-PROOF.json'","PROOF=FIX/'overlay-r1/OVERLAY-PROOF.json'"),
 ("DONOR=FIX/'overlay-r3/hepta030-monitor-completion-four-classes.jar'","DONOR=FIX/'overlay-r1/hepta031-current-history-four-classes.jar'"),
 ("CANDIDATE=FIX/'overlay-r3/hepta-actual029-monitor-completion-candidate.jar'","CANDIDATE=FIX/'overlay-r1/hepta-actual030-current-history-candidate.jar'"),
 ("OVERLAY_RUN=FIX/'overlay-r3/RESULT.json'","OVERLAY_RUN=FIX/'overlay-r1/RESULT.json'"),
 ("SOURCES_SHA='fa5d0037d176351150a8f260bd475c47a9a70d4aa5188395a060e474c0b270dc'","SOURCES_SHA='e51c8aeef1a02d13a223fc5da6eaadc4ef5ef476e56d0c23d855b485c385838f'")]:
 contract=replace(contract,old,new)
start=contract.index('FIXED={');end=contract.index('\ndef need(',start)
fixed={'BUILD027':(219661,'b66c2aa1f758ba786d3d820358bf2a02ab36eb09a814a17b1ae9848758350736'),
 'BUILD030':(214360,'89bf7757fd5004321f5de1e4f8054c13325bce2172abea6bd69398f355b2ff8c'),
 'SIGN030':(4169,'b66fe9a547fc51b7033285825748aff71a164588ac24363695ac57064421e487'),
 'SIGNED030':(110211744,'ea52b9b2f5628439a23918e371bb3275d4bce68a83a4e161bd45e1213649176e')}
# SIGNING030 is read from the actual passed030 sign result below; reject a guessed pin.
sign=json.loads((ROOT/'release568766030-r1/sign-r1/RESULT.json').read_bytes())
actual_signing=pin(ROOT/'release568766030-r1/SIGNING-INPUT.json')
need(sign['passed'] is True and sign['input_sha256']==actual_signing['sha256'],'actual parent signing source')
fixed['SIGNING030']=(actual_signing['bytes'],actual_signing['sha256'])
for var,path in [('REGRESSION','test-r3/RESULT.json'),('PROOF','overlay-r1/OVERLAY-PROOF.json'),('DONOR','overlay-r1/hepta031-current-history-four-classes.jar'),('CANDIDATE','overlay-r1/hepta-actual030-current-history-candidate.jar'),('COMPILE','compile-r1/RESULT.json'),('OVERLAY_RUN','overlay-r1/RESULT.json')]:
 r=pin(FIX/path);fixed[var]=(r['bytes'],r['sha256'])
contract=contract[:start]+'FIXED={\n'+',\n'.join(' '+k+':'+repr(v) for k,v in fixed.items())+'}\n'+contract[end:]
a=contract.index('def updated_manifest(');b=contract.index('def normalize_manifest_tree(',a)
updated="""def updated_manifest(raw):
    ns='{http://schemas.android.com/apk/res/android}';text=raw.decode('utf-8');old=ET.fromstring(text)
    need(old.get(ns+'versionCode')=='568766030' and old.get(ns+'versionName')=='0.568766030.0-hcsn-local-bg','actual030 manifest required')
    for a,b in [('android:versionCode="568766030"','android:versionCode="568766031"'),('android:versionName="0.568766030.0-hcsn-local-bg"','android:versionName="'+VERSION_NAME+'"')]:
        need(text.count(a)==1,'unique manifest version literal required');text=text.replace(a,b)
    fresh=ET.fromstring(text)
    for key in ('versionCode','versionName'):fresh.set(ns+key,old.get(ns+key))
    need(ET.tostring(fresh)==ET.tostring(old),'manifest changed outside two versions');return text.encode('utf-8')
"""
contract=contract[:a]+updated+contract[b:]
for old,new in [
 ("'bytes':18877","'bytes':21363"),('verify_actual029','verify_actual030'),("==568766029","==568766030"),
 ("==8340281","==8343878"),("'92da1ebad495f51325fa10a629474bb04abfd85e753b7ebf16d75eca12885183'","'6e454673249d4dbf7fb0550e3b848a18b614c722b9846ce7fc913cbc68737dc4'"),
 ("len(classes)==2828","len(classes)==2829"),("identity['incremental029']['scope']=='FUNCTIONAL_FLIGHT_ASYNC_READ_SCOPE_FIX'","identity['incremental030']['scope']=='FUNCTIONAL_EXACT_COMPLETED_RPC_MONITOR_DISCARD'")]:
 if old=='==568766029':
  need(contract.count(old)==2,'parent version conditions');contract=contract.replace(old,new)
 else:contract=replace(contract,old,new)
contract=contract.replace('actual029','actual030').replace('frozen029_parent_gate','frozen030_parent_gate')
contract=contract.replace('Exact actual030 -> functional030','Exact actual030 -> functional031')
contract+=(TASK/'source-r1/functional_delivery_body.py.inc').read_text()
put(TASK/'source-r1/product031_contract.py',contract)
package=Path(build['builder']['path']).read_text()
for old,new in [('BUILD029','BUILD030'),('SIGNED029','SIGNED030'),('parent029','parent030')]:
 package=re.sub(r'\b'+old+r'\b',new,package)
for old,new in [
 ("CONTRACT_SHA='224449f3b8572943a0ed497b1d47243ec74318bdda9d05a8453afa79be3b736e'","CONTRACT_SHA="+repr(sha(contract.encode()))),
 ('product030_contract.py','product031_contract.py'),('hepta030_input_contract','hepta031_input_contract'),
 ('hepta-030-classes.jar','hepta-031-classes.jar'),('hepta.030.','hepta.031.'),
 ("'unchanged_entries':2825","'unchanged_entries':2826"),
 ("source_mode='actual029_exact_completed_rpc_monitor_overlay'","source_mode='actual030_same_census_history_prefix_overlay'"),
 ("'incremental030'","'incremental031'"),("'incremental030/method-overlay/'","'incremental031/method-overlay/'"),
 ("versionCode='568766030'","versionCode='568766031'"),
 ('PARENT029-PROOF.json','PARENT030-PROOF.json'),
 ('functional-monitor-completion-build','functional-current-history-build'),
 ("'exact_original_request_completion_required':True","'original_read_begin_not_rebased':True"),
 ("'discarded_monitor_is_not_policy_success':True","'same_original_binder_and_raw_recents_only':True")]:
 need(old in package,'package anchor missing '+old);package=package.replace(old,new)
package=package.replace('functional030','functional031').replace('fresh030','fresh031').replace('030 contract source','031 contract source').replace('exact-completion donor','same-census donor').replace('from actual029','from actual030')
# Explicit parent identity fields are named by actual030, never re-label parent evidence.
package=package.replace("'parent029'","'parent030'").replace("'parent029_proof'","'parent030_proof'").replace("'parent029_build'","'parent030_build'").replace("'parent029_signed_apk'","'parent030_signed_apk'")
put(TASK/'source-r1/package031.py',package)
put(TASK/'source-r1/SOURCE-PINS.json',(FIX/'SOURCE-PINS.json').read_bytes())
derivation={'schema':'hepta.031.packager-source-derivation.v1','passed':True,'parent_sources':[build['builder'],build['input_contract']],
 'outputs':[pin(TASK/'source-r1/package031.py'),pin(TASK/'source-r1/product031_contract.py')],'scope':'FUNCTIONAL_SAME_CENSUS_HISTORY_PREFIX',
 'gate_exemptions':0,'phone_operations':0,'source_method_overlay_not_full_source_rebuild':True}
put(TASK/'source-r1/PACKAGER-DERIVATION.json',json.dumps(derivation,indent=2)+'\n')
print(json.dumps(derivation))
