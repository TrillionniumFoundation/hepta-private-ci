"""Produce new030 packaging source; preserve qualified029 and all old outputs."""
import hashlib,json,ast,re
from pathlib import Path
HERE=Path(__file__).resolve().parent
OLD=HERE.parent/'product029/package029.py'
SOURCE=HERE.parent/'flight030-monitor-deadline-r1'
HOST='/home/qq/hepta-razr-d1b5e200-controller029-r1/flight-monitor-deadline-r1/'
paths=['baseline/org/trillionnium/hepta/background/ProfileTaskPolicy.java',
       'candidate/org/trillionnium/hepta/background/ProfileTaskPolicy.java',
       'source/org/trillionnium/hepta/background/GeneralMonitorRequestCompletion.java',
       'source/prepare_policy_candidate.py',
       'donor_stub/org/trillionnium/hepta/background/BackgroundDisplayBroker.java',
       'source-r3/ApplyMonitorCompletionOverlay.java','source-r3/build_overlay.py',
       'tests-r4/org/trillionnium/hepta/background/MonitorCompletionTest.java','tests-r4/qualify.py']
def digest(raw):return hashlib.sha256(raw).hexdigest()
def pin(path):
    raw=(SOURCE/path).read_bytes();return {'path':HOST+path,'bytes':len(raw),'sha256':digest(raw)}
manifest={'schema':'hepta.030.production-overlay-source-pins.v1','sources':[pin(p) for p in paths],
          'fixtures':[pin('fixtures/'+p) for p in ('TARGET-WIRE.txt','SCOPE-WIRE.txt')],
          'source_restoration_claimed':False,'test_fixtures_are_live_authority':False}
raw=(json.dumps(manifest,indent=2,ensure_ascii=False)+'\n').encode();(HERE/'SOURCE-PINS.json').write_bytes(raw)
contract=HERE/'product030_contract.py';value=contract.read_text()
value,count=re.subn(r"^SOURCES_SHA='[^']*'", "SOURCES_SHA='"+digest(raw)+"'",value,flags=re.M)
assert count==1;contract.write_text(value)
contract_sha=digest(contract.read_bytes())
raw=OLD.read_bytes();assert digest(raw)=='8d9decd1603953cc325a14ef866e1c3ed0484b6bd5ee77cd0120ebf1b7f00747'
s=raw.decode();changes=[]
def replace(a,b,count=1):
    global s
    assert s.count(a)==count,(a,s.count(a),count)
    s=s.replace(a,b);changes.append({'before':a,'after':b,'matches':count})
replace('Unsigned functional029 from actual028 plus the exact qualified three-entry donor.','Unsigned functional030 from actual029 plus the qualified exact-completion donor.')
replace("CONTRACT_SHA='f2f014c96e2abbb71b66fc60c1209601aca1a90a3fa2a11ba58d40b18287f160'","CONTRACT_SHA='"+contract_sha+"'")
replace('product029_contract.py','product030_contract.py');replace('029 contract source differs','030 contract source differs')
replace('hepta029_input_contract','hepta030_input_contract')
replace("'MAIN_SHA','TARGETS'","'MAIN_SHA','TARGETS','ADDED'")
replace('BUILD028','BUILD029',3);replace('SIGNED028','SIGNED029',5)
replace('hepta-029-classes.jar','hepta-030-classes.jar')
replace("        for item in original.infolist(): dest.writestr(copy.copy(item),overlay.get(item.filename,classes[item.filename]))",
 "        for item in original.infolist(): dest.writestr(copy.copy(item),overlay.get(item.filename,classes[item.filename]))\n        for name in sorted(ADDED):\n            entry=zipfile.ZipInfo(name,(1980,1,1,0,0,0));entry.compress_type=zipfile.ZIP_DEFLATED;entry.external_attr=0o644<<16\n            dest.writestr(entry,overlay[name])")
replace("need(set(rebuilt)==set(classes) and {n for n in classes if classes[n]!=rebuilt[n]}==TARGETS,'class delta exceeds exact three donor classes')",
 "need(set(rebuilt)==set(classes)|ADDED and {n for n in classes if classes[n]!=rebuilt[n]}==TARGETS\n         and all(rebuilt[n]==overlay[n] for n in TARGETS|ADDED),'class delta exceeds three changed / one new production classes')")
replace('hepta.029.','hepta.030.',4)
replace("'added_entries':0,'removed_entries':0,\n        'unchanged_entries':2825","'added_entries':1,'removed_entries':0,\n        'additions':[{'name':n,'candidate':p.pin(rebuilt[n])} for n in sorted(ADDED)],\n        'unchanged_entries':2825")
replace("'source_restoration_claimed':False,'phone_qualified':False}","'source_restoration_claimed':False,'phone_qualified':False,'old029_async_scope_preserved':True}")
replace("source_mode='actual028_exact_three_class_method_overlay'","source_mode='actual029_exact_completed_rpc_monitor_overlay'")
replace("identity['parent028']","identity['parent029']")
replace('parent028_proof','parent029_proof',2)
replace("identity['incremental029']","identity['incremental030']")
replace("f['delivery']['sources'][:7]","f['delivery']['sources']",2)
replace("'readonly_async_scope_split_from_owner_mutations':True","'old029_async_scope_preserved':True,'exact_original_request_completion_required':True,\n        'discarded_monitor_is_not_policy_success':True,'original_deadlines_and_watchdogs_preserved':True")
replace("'incremental029/method-overlay/'","'incremental030/method-overlay/'")
replace("versionCode='568766029'","versionCode='568766030'")
replace('fixed fresh029 build output required','fixed fresh030 build output required')
replace('hepta.030.functional-flight-async-build.v1','hepta.030.functional-monitor-completion-build.v1')
replace("parent_proof=run.write('PARENT028-PROOF.json',p.encoded(f['parent_proof']))",
 "parent_proof=run.write('PARENT029-PROOF.json',p.encoded(f['parent_proof']))\n        delivery=run.write('FUNCTIONAL-DELIVERY.json',p.encoded(f['delivery']))")
replace('parent028_build','parent029_build');replace('parent028_signed_apk','parent029_signed_apk')
replace('functional_delivery=p.file_id(q.DELIVERY)','functional_delivery=p.file_id(delivery)')
ast.parse(s);dest=HERE/'package030.py';dest.write_text(s)
record={'schema':'hepta.030.packager-source-derivation.v1','parent':{'path':str(OLD),'bytes':len(raw),'sha256':digest(raw)},
        'output':{'path':str(dest),'bytes':len(s.encode()),'sha256':digest(s.encode())},'transformations':changes,
        'phone_operations':0,'unchanged_old_results':True}
(HERE/'PACKAGER-DERIVATION.json').write_text(json.dumps(record,indent=2)+'\n')
print(json.dumps({'contract_sha':contract_sha,'packager':record['output'],'source_manifest_sha':digest((HERE/'SOURCE-PINS.json').read_bytes())}))
