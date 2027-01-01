import ast,hashlib,json
from pathlib import Path
HERE=Path(__file__).resolve().parent
def sha(raw):return hashlib.sha256(raw).hexdigest()
old=HERE.parent/'product029/verify_package029.py';raw=old.read_bytes()
assert sha(raw)=='260148e5ef0220ec0f501eba602222258c0d61b2135850b79d7bb3578cb5acb4'
s=raw.decode();changes=[]
def replace(a,b,count=1):
    global s
    assert s.count(a)==count,(a,s.count(a),count);s=s.replace(a,b);changes.append({'before':a,'after':b,'matches':count})
replace('Independently read actual029 JAR/APK and inspect exact semantic method delta.','Independently inspect actual030 against signed029 and the exact tested completion donor.')
replace("CONTRACT_SHA='f2f014c96e2abbb71b66fc60c1209601aca1a90a3fa2a11ba58d40b18287f160'","CONTRACT_SHA='"+sha((HERE/'product030_contract.py').read_bytes())+"'")
replace("PACKAGER_SHA='8d9decd1603953cc325a14ef866e1c3ed0484b6bd5ee77cd0120ebf1b7f00747'","PACKAGER_SHA='"+sha((HERE/'package030.py').read_bytes())+"'")
replace("contract_path=Path(__file__).resolve().with_name('product029_contract.py')","contract_path=Path('/home/qq/hepta-razr-daf91a-20261231/release022/product030-monitor-completion-r1/source-r1/product030_contract.py')")
replace('exact029 contract required','exact030 contract required');replace('hepta029_independent_inputs','hepta030_independent_inputs')
replace("INSPECTOR=q.FIX/'ScopeBytecodeAudit.java'","INSPECTOR=q.TASK/'source-verifier-r1/MonitorBytecodeAudit030.java'")
inspector=(HERE/'MonitorBytecodeAudit030.java').read_bytes()
replace("INSPECTOR_SHA='ceacf8ebc53effdb159ee8ee6ffbc6c221aef943e685e6f03daaa13be2279479'","INSPECTOR_SHA='"+sha(inspector)+"'\nINSPECTOR_BYTES="+str(len(inspector)))
replace('q.SIGNED028','q.SIGNED029',3)
start=s.index('def inspect_methods(');end=s.index('\ndef artifacts(',start)
old_method=s[start:end];new=(HERE/'inspect_methods030.py.inc').read_text().rstrip()+'\n';replace(old_method,new)
replace('parent028_proof','parent029_proof',2)
replace('hepta-029-classes.jar','hepta-030-classes.jar')
replace("need(set(classes)==set(old) and {n for n in old if old[n]!=classes[n]}==q.TARGETS\n         and all(classes[n]==f['donor'][n] for n in q.TARGETS),'actual complete029 JAR not exact028 plus donor')",
 "need(set(classes)==set(old)|q.ADDED and {n for n in old if old[n]!=classes[n]}==q.TARGETS\n         and all(classes[n]==f['donor'][n] for n in q.TARGETS|q.ADDED),'actual complete030 JAR not exact029 plus four-entry donor')")
replace("and delta['added_entries']==delta['removed_entries']==0", "and delta['added_entries']==1 and delta['removed_entries']==0\n         and delta['additions']==[{'name':n,'candidate':p.pin(classes[n])} for n in sorted(q.ADDED)]")
replace("q.ref(p.file_id(q.DELIVERY))","q.ref(p.file_id(BUILD/'FUNCTIONAL-DELIVERY.json'))",3)
replace("source_mode='actual028_exact_three_class_method_overlay'","source_mode='actual029_exact_completed_rpc_monitor_overlay'")
replace("expected_identity['parent028']","expected_identity['parent029']")
replace('q.BUILD028','q.BUILD029')
replace("expected_identity['incremental029']","expected_identity['incremental030']")
replace("f['delivery']['sources'][:7]","f['delivery']['sources']",2)
replace("'readonly_async_scope_split_from_owner_mutations':True","'old029_async_scope_preserved':True,'exact_original_request_completion_required':True,\n        'discarded_monitor_is_not_policy_success':True,'original_deadlines_and_watchdogs_preserved':True")
replace("'incremental029/method-overlay/'","'incremental030/method-overlay/'")
replace('actual029 build identity source provenance differs','actual030 build identity source provenance differs')
replace('actual029 completion differs','actual030 completion differs')
replace('class ABI plan not bound to actual029','class ABI plan not bound to actual030')
replace('APK HIA plan not bound to actual029','APK HIA plan not bound to actual030')
replace('changed_class_entries=3,modified_existing_methods=7,added_methods=3,unchanged_existing_methods=96,',
        'changed_class_entries=3,added_class_entries=1,modified_existing_methods=5,added_methods=3,unchanged_existing_methods=316,\n        new_class_method_count=7,old029_async_scope_preserved=True,original_deadlines_and_watchdogs_preserved=True,')
replace('parent028_signature_qualification_revalidated','parent029_signature_qualification_revalidated')
replace('fresh independent029 verification directory required','fresh independent030 verification directory required')
replace('qualified functional029 HOST build required','qualified functional030 HOST build required')
replace('source-r1/package029.py','source-r1/package030.py')
replace('        f=q.preflight(p,inputs)\n',"        f=q.preflight(p,inputs)\n        need(inputs.read(b['functional_delivery'])==p.encoded(f['delivery']),'actual030 functional delivery receipt differs')\n")
replace("hepta.029.","hepta.030.",6)
replace('functional-flight-async-build','functional-monitor-completion-build')
replace('flight-async-independent-verification','monitor-completion-independent-verification')
ast.parse(s);dest=HERE/'verify_package030.py';dest.write_text(s)
report={'schema':'hepta.030.verifier-source-derivation.v1','parent':{'path':str(old),'bytes':len(raw),'sha256':sha(raw)},
        'output':{'path':str(dest),'bytes':len(s.encode()),'sha256':sha(s.encode())},'transformations':changes}
(HERE/'VERIFIER-DERIVATION.json').write_text(json.dumps(report,indent=2)+'\n');print(json.dumps(report['output']))
