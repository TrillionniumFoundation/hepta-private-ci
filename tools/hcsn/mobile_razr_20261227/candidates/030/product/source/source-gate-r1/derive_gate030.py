import ast,hashlib,json,re
from pathlib import Path
HERE=Path(__file__).resolve().parent
OLD=HERE.parent/'product029/controller_factory_functional_gate029.py'
def sha(raw):return hashlib.sha256(raw).hexdigest()
raw=OLD.read_bytes();assert sha(raw)=='74b1a8b350d5f04a9b11290885bdeda7aa6663153198f2da31b64e4a890fce80'
s=''.join(t if re.fullmatch('[0-9a-f]{64}',t) else t.replace('029','030') for t in re.split('([0-9a-f]{64})',raw.decode()))
changes=[]
def replace(a,b,count=1):
    global s
    assert s.count(a)==count,(a,s.count(a),count);s=s.replace(a,b);changes.append({'before':a,'after':b,'matches':count})
replace('product030-flight-async-r1','product030-monitor-completion-r1')
replace('FUNCTIONAL_FLIGHT_ASYNC_READ_SCOPE_FIX','FUNCTIONAL_EXACT_COMPLETED_RPC_MONITOR_DISCARD')
start=s.index('EXPECTED={');end=s.index('\ndef need(',start)
sources={
 'contract':('source-r1/product030_contract.py','product030_contract.py'),
 'packager':('source-r1/package030.py','package030.py'),
 'verifier':('source-verifier-r1/verify_package030.py','verify_package030.py'),
 'signer':('source-signing-r1/sign_hcsn_candidate030.py','sign_hcsn_candidate030.py'),
 'preparer':('source-signing-r1/prepare_signing030.py','prepare_signing030.py')}
head="""EXPECTED={
 'build_result':(TASK/'build-r1/BUILD-RESULT.json',214360,'89bf7757fd5004321f5de1e4f8054c13325bce2172abea6bd69398f355b2ff8c'),
 'sign_result':(RELEASE/'sign-r1/RESULT.json',4169,'b66fe9a547fc51b7033285825748aff71a164588ac24363695ac57064421e487'),
 'signing_input':(RELEASE/'SIGNING-INPUT.json',10045,'fc8015741ec9296d040788e3444e77a0361915693db2e8ecd4e1f8a3540a6df2'),
 'signed_apk':(RELEASE/'sign-r1/hepta-local-0.568766030.0-hcsn-local-bg.apk',110211744,'ea52b9b2f5628439a23918e371bb3275d4bce68a83a4e161bd45e1213649176e')}
VERIFICATION={'path':str(TASK/'verify-r1/VERIFICATION.json'),'bytes':224986,'sha256':'cebf639e35b27247b5b53eb5c16dbd1c3e39cbab7100874de03cfd315ae425e7'}
SOURCES={
"""
head+=',\n'.join(" "+repr(k)+":(TASK/"+repr(path)+","+repr(sha((HERE/local).read_bytes()))+")" for k,(path,local) in sources.items())+'}\n'
replace(s[start:end],head)
replace('functional-flight-async-build','functional-monitor-completion-build')
replace('flight-async-independent-verification','monitor-completion-independent-verification')
replace('parent028_proof','parent029_proof')
replace('q.SIGNED028','q.SIGNED029')
replace("fingerprint(p.file_id(q.DELIVERY))","fingerprint(p.file_id(TASK/'build-r1/FUNCTIONAL-DELIVERY.json'))")
replace("    f=q.preflight(p,inputs)\n","    f=q.preflight(p,inputs)\n    need(inputs.read(b['functional_delivery'])==p.encoded(f['delivery']),'actual030 delivery differs')\n")
replace("qualification['unchanged_existing_methods']==96 and qualification['modified_existing_methods']==7",
        "qualification['unchanged_existing_methods']==316 and qualification['modified_existing_methods']==5")
replace("and qualification['added_methods']==3 and qualification['unchanged_class_entries']==2825",
        "and qualification['added_methods']==3 and qualification['unchanged_class_entries']==2825\n         and qualification['added_class_entries']==1 and qualification['new_class_method_count']==7\n         and qualification['old029_async_scope_preserved'] is True and qualification['original_deadlines_and_watchdogs_preserved'] is True")
replace('inspect-actual028','inspect-actual029')
replace("'ScopeBytecodeAudit'","'MonitorBytecodeAudit030'",2)
start=s.index('    before,after=v.methods(');end=s.index("    classes=p.zip_items(",start)
replacement="""    before,after_all=v.methods(cached[labels[1]]),v.methods(cached[labels[2]])
    ticket=q.PREFIX+'GeneralMonitorRequestCompletion'
    new_ticket={k:x for k,x in after_all.items() if k[0]==ticket};after={k:x for k,x in after_all.items() if k[0]!=ticket}
    need(len(new_ticket)==7 and not any(k[0]==ticket for k in before),'new completion class method cohort differs')
    changed=[{'class':k[0],'method':k[1],'before':k in before,'after':k in after} for k in sorted(set(before)|set(after)) if before.get(k)!=after.get(k)]
    expected=[]
    for row in f['method_proof']['modified_classes']:
        expected.extend({'class':row['entry'][:-6],'method':m,'before':True,'after':True} for m in row['modified_existing_methods'])
    m=q.PREFIX+'ProfileTaskPolicy$MonitorRead';a=q.PREFIX+'BackgroundDisplayBroker$PublicPolicyFailureAudit';t='L'+ticket+';'
    expected += [
      {'class':m,'method':'bindRequestCompletion(Ljava/lang/Object;'+t+')V','before':False,'after':True},
      {'class':m,'method':'discardCompletedRequestDeadline(Ljava/lang/Exception;Ljava/lang/Object;'+t+'JJJZ)Z','before':False,'after':True},
      {'class':a,'method':'recordCompletedRequestMonitorDiscard(Ljava/util/Map;)V','before':False,'after':True}]
    expected.sort(key=lambda row:(row['class'],row['method']))
    need(changed==expected and sum(k in after and after[k]==x for k,x in before.items())==316
         and len(set(after)-set(before))==3 and not set(before)-set(after),'actual semantic method delta differs')
    method=p.parse(inputs.read(qualification['method_delta']));actual['method_delta']=fingerprint(qualification['method_delta'])
    need(method['passed'] is True and method['method_delta']==changed and method['unchanged_existing_methods']==316
         and method['modified_existing_methods']==5 and method['added_methods_in_existing_classes']==3 and method['new_class_method_count']==7
         and method['preserved_prepared_input_overlay_count']==8 and fingerprint(method['candidate'])==fingerprint(b['compiled_jar'])
         and fingerprint(method['parent'])==fingerprint(f['parent']['compiled_jar']),'actual method delta receipt differs')
"""
replace(s[start:end],replacement)
replace("need(set(classes)==set(old) and {n for n in old if old[n]!=classes[n]}==q.TARGETS\n         and all(classes[n]==f['donor'][n] for n in q.TARGETS) and classes[q.MAIN]==old[q.MAIN],\n         'actual complete030 must equal028 plus exact donor')",
 "need(set(classes)==set(old)|q.ADDED and {n for n in old if old[n]!=classes[n]}==q.TARGETS\n         and all(classes[n]==f['donor'][n] for n in q.TARGETS|q.ADDED) and classes[q.MAIN]==old[q.MAIN],\n         'actual complete030 must equal029 plus exact four-entry donor')")
replace("and delta['added_entries']==delta['removed_entries']==0",
        "and delta['added_entries']==1 and delta['removed_entries']==0\n         and delta['additions']==[{'name':n,'candidate':p.pin(classes[n])} for n in sorted(q.ADDED)]")
replace("    delta=p.parse(inputs.read(b['class_delta']))\n",
        "    readonly_names=sorted(n for n in old if 'ExplicitReadOnly' in n and n.endswith('.class'))\n    need(readonly_names and all(classes[n]==old[n] for n in readonly_names),'existing ExplicitReadOnly classes differ')\n    readonly_class_pins={n:p.pin(classes[n]) for n in readonly_names}\n    delta=p.parse(inputs.read(b['class_delta']))\n")
replace("identity['source_mode']=='actual028_exact_three_class_method_overlay'","identity['source_mode']=='actual029_exact_completed_rpc_monitor_overlay'")
replace("and identity['incremental028']==f['identity']['incremental028'] and identity['incremental030']['scope']==SCOPE",
        "and identity['incremental028']==f['identity']['incremental028'] and identity['incremental029']==f['identity']['incremental029']\n         and identity['incremental030']['scope']==SCOPE")
replace("'functional_scope':{'scope':SCOPE,'changed_classes':sorted(q.TARGETS),'changed_class_entries':3,",
        "'functional_scope':{'scope':SCOPE,'changed_classes':sorted(q.TARGETS),'changed_class_entries':3,\n            'added_classes':sorted(q.ADDED),'added_class_entries':1,'removed_class_entries':0,'new_class_method_count':7,")
replace("'modified_existing_methods':7,'added_methods':3,'unchanged_existing_methods':96,",
        "'modified_existing_methods':5,'added_methods':3,'unchanged_existing_methods':316,\n            'explicit_read_only_class_pins':readonly_class_pins,'explicit_read_only_classes_preserved':True,")
replace("'readonly_async_scope_split_from_owner_mutations':True,'business_phone_qualified':False,",
        "'old029_async_scope_preserved':True,'original_deadlines_and_watchdogs_preserved':True,\n            'exact_original_request_completion_required':True,'discarded_monitor_is_not_policy_success':True,\n            'business_phone_qualified':False,")
ast.parse(s);dest=HERE/'controller_factory_functional_gate030.py';dest.write_text(s)
report={'schema':'hepta.030.gate-source-derivation.v1','parent':{'path':str(OLD),'bytes':len(raw),'sha256':sha(raw)},
        'output':{'path':str(dest),'bytes':len(s.encode()),'sha256':sha(s.encode())},'transformations':changes,'phone_operations':0}
(HERE/'GATE-DERIVATION.json').write_text(json.dumps(report,indent=2)+'\n');print(json.dumps(report['output']))
