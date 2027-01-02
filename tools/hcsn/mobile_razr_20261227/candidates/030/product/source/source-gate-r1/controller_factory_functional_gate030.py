"""Read-only actual functional030 proof. No commands, key reads or device I/O."""
import sys,hashlib,types
from pathlib import Path
ROOT=Path('/home/qq/hepta-razr-daf91a-20261231/release022')
TASK=ROOT/'product030-monitor-completion-r1';RELEASE=ROOT/'release568766030-r1'
SCOPE='FUNCTIONAL_EXACT_COMPLETED_RPC_MONITOR_DISCARD'
EXPECTED={
 'build_result':(TASK/'build-r1/BUILD-RESULT.json',214360,'89bf7757fd5004321f5de1e4f8054c13325bce2172abea6bd69398f355b2ff8c'),
 'sign_result':(RELEASE/'sign-r1/RESULT.json',4169,'b66fe9a547fc51b7033285825748aff71a164588ac24363695ac57064421e487'),
 'signing_input':(RELEASE/'SIGNING-INPUT.json',10045,'fc8015741ec9296d040788e3444e77a0361915693db2e8ecd4e1f8a3540a6df2'),
 'signed_apk':(RELEASE/'sign-r1/hepta-local-0.568766030.0-hcsn-local-bg.apk',110211744,'ea52b9b2f5628439a23918e371bb3275d4bce68a83a4e161bd45e1213649176e')}
VERIFICATION={'path':str(TASK/'verify-r1/VERIFICATION.json'),'bytes':224986,'sha256':'cebf639e35b27247b5b53eb5c16dbd1c3e39cbab7100874de03cfd315ae425e7'}
SOURCES={
 'contract':(TASK/'source-r1/product030_contract.py','224449f3b8572943a0ed497b1d47243ec74318bdda9d05a8453afa79be3b736e'),
 'packager':(TASK/'source-r1/package030.py','1fe97ad774ef1436d1f1b436e763b50119c6e91559c89721438bf2012bbe1ced'),
 'verifier':(TASK/'source-verifier-r1/verify_package030.py','a59374277777594a145234274c2861deed0b2d4f5f531ab5384143c6cc79987b'),
 'signer':(TASK/'source-signing-r1/sign_hcsn_candidate030.py','abcbdaca93dc33fff1e86d55869fe201044407e5afc626057473f6647483d8e7'),
 'preparer':(TASK/'source-signing-r1/prepare_signing030.py','47fa71f1021c02692866e194915c9effad8c47ce971063efae60671d11b2c9bb')}

def need(ok,why):
    if not ok:raise RuntimeError('Functional030 successor: '+why)
def sha(raw):return hashlib.sha256(raw).hexdigest()
def fingerprint(row):
    need(type(row) is dict and type(row.get('path')) is str and type(row.get('bytes')) is int and row['bytes']>=0
         and type(row.get('sha256')) is str and len(row['sha256'])==64 and all(c in '0123456789abcdef' for c in row['sha256']),'complete file ref required')
    return {k:row[k] for k in ('path','bytes','sha256')}
def load_source(name):
    path,digest=SOURCES[name];raw=path.read_bytes();need(path.resolve(strict=True)==path and sha(raw)==digest,'pinned source differs: '+name)
    value=types.ModuleType('actual030_readonly_'+name);value.__file__=str(path);exec(compile(raw,str(path),'exec'),value.__dict__)
    need(path.read_bytes()==raw,'source changed while loading');return value

def verify_actual030(request):
    need(not sys.flags.optimize,'original assertions must remain enabled')
    need(type(request) is dict and set(request)==set(EXPECTED),'exact four successor refs required')
    q=load_source('contract');v=load_source('verifier')
    p=q.load_module(q.BUILDER027,q.BUILDER027_SHA,'original_actual027_support');inputs=p.Inputs()
    source_refs={}
    for name,(path,digest) in SOURCES.items():
        pin=p.file_id(path);need(pin['sha256']==digest,'source identity differs');inputs.check(pin);source_refs[name]=fingerprint(pin)
    gate_ref=fingerprint(p.file_id(Path(__file__).resolve()));inputs.check(gate_ref)
    raws={};actual={}
    for name,(path,size,digest) in EXPECTED.items():
        pin=fingerprint(request[name]);need(pin=={'path':str(path),'bytes':size,'sha256':digest},'unexpected actual ref: '+name)
        raws[name]=inputs.read(pin,512*1024*1024);actual[name]=pin
    b=p.parse(raws['build_result']);s=p.parse(raws['sign_result']);cfg=p.parse(raws['signing_input'])
    qualification=p.parse(inputs.read(VERIFICATION));actual['functional_verification']=dict(VERIFICATION)
    f=q.preflight(p,inputs)
    need(inputs.read(b['functional_delivery'])==p.encoded(f['delivery']),'actual030 delivery differs')
    need(b['schema']=='hepta.030.functional-monitor-completion-build.v1' and b['passed'] is True and b['package_scope']==SCOPE
         and b['version_code']==568766030 and b['version_name']==q.VERSION_NAME and b['phone_operations']==0
         and b['unsigned_apk_built'] is True and b['signed'] is False and b['installed'] is False
         and b['source_restoration_claimed'] is False and b['business_phone_qualified'] is False,'actual functional HOST build required')
    for r in b['observed_inputs']:inputs.check(r)
    streams=v.check_commands(p,inputs,f,b)
    for key in ('compiled_jar','production_dex','class_delta','class_abi_closure','dex_hia_closure','json_abi_jar','json_abi_apk','apk_payload_delta','manifest_source','parent029_proof','functional_delivery','functional_method_proof','functional_host_regression'):
        inputs.check(b[key]);actual[key]=fingerprint(b[key])
    need(fingerprint(b['builder'])==source_refs['packager'] and fingerprint(b['input_contract'])==source_refs['contract'],'build source binding differs')
    need(fingerprint(b['functional_delivery'])==fingerprint(p.file_id(TASK/'build-r1/FUNCTIONAL-DELIVERY.json'))
         and fingerprint(b['functional_method_proof'])==fingerprint(f['delivery']['refs']['method_proof'])
         and fingerprint(b['functional_host_regression'])==fingerprint(f['delivery']['refs']['host_regression']),'functional donor lineage differs')
    need(qualification['schema']=='hepta.030.monitor-completion-independent-verification.v1' and qualification['passed'] is True
         and qualification['build_result']==actual['build_result'] and qualification['package_scope']==SCOPE
         and qualification['candidate_apk']==fingerprint(b['apk']) and qualification['candidate_jar']==fingerprint(b['compiled_jar'])
         and qualification['verifier']==source_refs['verifier'],'independent verification linkage differs')
    for key in ('main028_class_preserved','prepared_input_overlays_preserved','native_and_model_payloads_unchanged','compiled_manifest_only_version_changed','original_build_gate_evidence_revalidated','actual_method_inspection_executed_here','all_inputs_unchanged'):
        need(qualification[key] is True,'functional boundary absent: '+key)
    need(qualification['prepared_input_overlay_count']==8 and qualification['strict_abi_or_accessor_exemptions']==0
         and qualification['unchanged_existing_methods']==316 and qualification['modified_existing_methods']==5
         and qualification['added_methods']==3 and qualification['unchanged_class_entries']==2825
         and qualification['added_class_entries']==1 and qualification['new_class_method_count']==7
         and qualification['old029_async_scope_preserved'] is True and qualification['original_deadlines_and_watchdogs_preserved'] is True
         and qualification['unchanged_apk_payloads']==51 and qualification['phone_operations']==0
         and qualification['source_restoration_claimed'] is False and qualification['business_phone_qualified'] is False
         and qualification['general_foundation_completion_claimed'] is False,'functional scope differs')
    for row in qualification['observed_inputs']:inputs.check(row)
    labels=['compile-semantic-inspector','inspect-actual029','inspect-actual030','actual-parent-manifest','actual-candidate-manifest']
    need([r['name'] for r in qualification['commands']]==labels,'independent command cohort differs')
    commands={r['name']:r for r in qualification['commands']};cached={}
    for name,row in commands.items():
        need(row['returncode']==0 and row['timed_out'] is False,'independent inspection failed')
        for stream in ('stdout','stderr'):
            data=inputs.read(row[stream])
            if stream=='stdout':cached[name]=data
    exports=[]
    for name in ('jdk.internal.org.objectweb.asm','jdk.internal.org.objectweb.asm.tree','jdk.internal.org.objectweb.asm.util'):
        exports+=['--add-exports','java.base/'+name+'=ALL-UNNAMED']
    inspector_dir=TASK/'verify-r1/inspector-classes';java=f['tools']['java']
    expected_commands={
     labels[0]:[java,'-m','jdk.compiler/com.sun.tools.javac.Main',*exports,'-d',inspector_dir,v.INSPECTOR],
     labels[1]:[java,*exports,'-cp',inspector_dir,'MonitorBytecodeAudit030',f['parent']['compiled_jar']['path']],
     labels[2]:[java,*exports,'-cp',inspector_dir,'MonitorBytecodeAudit030',b['compiled_jar']['path']],
     labels[3]:[f['tools']['aapt2'],'dump','xmltree',q.SIGNED029,'--file','AndroidManifest.xml'],
     labels[4]:[f['tools']['aapt2'],'dump','xmltree',b['apk']['path'],'--file','AndroidManifest.xml']}
    for name,argv in expected_commands.items():need(commands[name]['argv']==[str(x) for x in argv],'independent command inputs differ')
    before,after_all=v.methods(cached[labels[1]]),v.methods(cached[labels[2]])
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
    classes=p.zip_items(inputs.read(b['compiled_jar'],32*1024*1024));old=f['classes']
    need(set(classes)==set(old)|q.ADDED and {n for n in old if old[n]!=classes[n]}==q.TARGETS
         and all(classes[n]==f['donor'][n] for n in q.TARGETS|q.ADDED) and classes[q.MAIN]==old[q.MAIN],
         'actual complete030 must equal029 plus exact four-entry donor')
    readonly_names=sorted(n for n in old if 'ExplicitReadOnly' in n and n.endswith('.class'))
    need(readonly_names and all(classes[n]==old[n] for n in readonly_names),'existing ExplicitReadOnly classes differ')
    readonly_class_pins={n:p.pin(classes[n]) for n in readonly_names}
    delta=p.parse(inputs.read(b['class_delta']))
    need(delta['changed_entries']==3 and delta['unchanged_entries']==2825 and delta['added_entries']==1 and delta['removed_entries']==0
         and delta['additions']==[{'name':n,'candidate':p.pin(classes[n])} for n in sorted(q.ADDED)]
         and delta['changes']==[{'name':n,'parent':p.pin(old[n]),'candidate':p.pin(classes[n])} for n in sorted(q.TARGETS)]
         and delta['main028_sha256']==q.MAIN_SHA and delta['main028_class_preserved'] is True,'actual class receipt differs')
    cg=p.parse(inputs.read(b['class_abi_closure']));dg=p.parse(inputs.read(b['dex_hia_closure']))
    need(cg['passed'] is True and cg['exemptions']==[] and dg['passed'] is True
         and dg['dex_accessor_closure']['pass'] is True and dg['native_hia']['pass'] is True,'ABI/DEX/HIA gate differs')
    for key in ('json_abi_jar','json_abi_apk'):
        gate=p.parse(inputs.read(b[key]));need(gate['passed'] is True and gate['candidate']['passed'] is True,'JSON ABI differs')
        if key=='json_abi_apk':need(gate['apk']['passed'] is True,'APK JSON ABI differs')
    unsigned_raw=inputs.read(b['apk'],512*1024*1024);unsigned=p.zip_items(unsigned_raw);base=f['base']
    need(len(unsigned)==54 and set(unsigned)==set(base) and {n for n in base if unsigned[n]!=base[n]}==q.REPLACEMENTS,'actual51 unchanged payloads differ')
    need(unsigned['classes.dex']==inputs.read(b['production_dex'],32*1024*1024)
         and inputs.read(b['manifest_source'])==f['manifest'],'actual compiled DEX/manifest differs')
    pd=p.parse(inputs.read(b['apk_payload_delta']))
    need(pd['unchanged_entries']==51 and pd['changes']==[{'name':n,'parent':p.pin(base[n]),'candidate':p.pin(unsigned[n])} for n in sorted(q.REPLACEMENTS)]
         and pd['added_entries']==pd['removed_entries']==0 and pd['all_other_payload_bytes_identical'] is True,'payload delta receipt differs')
    need(q.normalize_manifest_tree(cached[labels[3]])==q.normalize_manifest_tree(cached[labels[4]])
         ==q.normalize_manifest_tree(streams['manifest-parent-tree'])==q.normalize_manifest_tree(streams['manifest-candidate-tree']),
         'both independent and build compiled manifest trees differ')
    identity_raw=unsigned['assets/hepta-build-identity.json'];identity=p.parse(identity_raw)
    need(p.pin(identity_raw)==qualification['build_identity_pin'] and identity['version_code']==568766030
         and identity['version_name']==q.VERSION_NAME and identity['source_mode']=='actual029_exact_completed_rpc_monitor_overlay'
         and identity['incremental028']==f['identity']['incremental028'] and identity['incremental029']==f['identity']['incremental029']
         and identity['incremental030']['scope']==SCOPE
         and identity['incremental030']['source_restoration_claimed'] is False
         and fingerprint(identity['incremental030']['functional_delivery'])==actual['functional_delivery']
         and fingerprint(identity['incremental030']['compiled_jar'])==actual['compiled_jar'],
         'actual functional identity differs')
    old_sources={x['path']:x for x in f['identity']['source_inputs']};new_sources={x['path']:x for x in identity['source_inputs']}
    need(all(new_sources.get(name)==row for name,row in old_sources.items() if name!='AndroidManifest.xml'),'inherited full-source provenance was overwritten')
    complete=p.parse(inputs.read(p.file_id(TASK/'build-r1/BUILD-COMPLETE.json')))
    need(complete['passed'] is True and fingerprint(complete['result'])==actual['build_result']
         and fingerprint(complete['apk'])==fingerprint(b['apk']),'actual build completion differs')
    vc=p.parse(inputs.read(p.file_id(TASK/'verify-r1/VERIFICATION-COMPLETE.json')))
    need(vc['passed'] is True and fingerprint(vc['report'])==VERIFICATION and vc['candidate_apk']==fingerprint(b['apk']),'actual verification completion differs')
    need(cfg['schema']=='hepta.hcsn030.functional-android-signing-input.v1' and cfg['qualification_ready'] is True
         and cfg['package_scope']==SCOPE and cfg['version_code']==568766030 and cfg['version_name']==q.VERSION_NAME
         and cfg['certificate_sha256']==q.CERT and cfg['source_restoration_claimed'] is False
         and cfg['business_phone_qualified'] is False and cfg['current_device_idle_not_revalidated_here'] is True
         and cfg['installer_original_live_idle_guards_required'] is True
         and cfg['instrumentation_unknown_cleanup_latch_must_be_absent_before_phone_mutation'] is True
         and fingerprint(cfg['unsigned_apk'])==fingerprint(b['apk'])
         and fingerprint(cfg['evidence']['functional_verification'])==VERIFICATION
         and fingerprint(cfg['evidence']['actual030_build'])==actual['build_result']
         and fingerprint(cfg['evidence']['signer_source'])==source_refs['signer']
         and fingerprint(cfg['evidence']['signing_preparer'])==source_refs['preparer'],'functional signing input linkage differs')
    for pin in cfg['evidence'].values():inputs.check(pin)
    for pin in cfg['tools'].values():inputs.check(pin)
    need(s['schema']=='hepta.hcsn030.functional-signed-apk.v1' and s['passed'] is True and s['signed'] is True
         and s['signer_invocations']==1 and s['automatic_retry'] is False and s['phone_operations']==0
         and s['credential_values_exported'] is False and s['source_recipe_executed'] is False
         and s['original_payload_unchanged'] is True and s['no_internet_permission'] is True
         and s['business_phone_qualified'] is False and s['certificate_sha256']==q.CERT
         and s['input_sha256']==actual['signing_input']['sha256'] and s['package_scope']==SCOPE
         and fingerprint(s['functional_verification'])==VERIFICATION
         and fingerprint(s['actual_signed_apk'])==actual['signed_apk'],'actual same-certificate030 signature linkage differs')
    sign_labels=['unsigned-alignment','unsigned-badging','unsigned-permissions','key-certificate','sign-once','signed-certificate','signed-alignment']
    need([r['label'] for r in s['commands']]==sign_labels and all(r['returncode']==0 and r['network_disabled'] is True and r['credential_values_exported'] is False for r in s['commands']),'signing command cohort differs')
    signed=p.zip_items(raws['signed_apk']);metadata=sorted(n for n in signed if q.signature_member(n))
    need(metadata and {n:x for n,x in signed.items() if not q.signature_member(n)}==unsigned,'signature changed application payload')
    payload_manifest=fingerprint(cfg['payload_manifest'])
    payload={n:p.pin(x) for n,x in unsigned.items()}
    need(payload_manifest['path']==str(RELEASE/'APK-PAYLOAD.json') and p.parse(inputs.read(payload_manifest))==payload==qualification['payload_manifest'],'signed/unsigned payload manifest differs')
    actual['build_complete']=fingerprint(p.file_id(TASK/'build-r1/BUILD-COMPLETE.json'))
    actual['verification_complete']=fingerprint(p.file_id(TASK/'verify-r1/VERIFICATION-COMPLETE.json'))
    cmd=s['commands'][sign_labels.index('signed-certificate')]
    inputs.recheck()
    return {'schema':'hepta.functional030.readonly-successor-proof.v1','passed':True,
        'product':{'package':'org.trillionnium.hepta.local','version_code':568766030,'version_name':q.VERSION_NAME,'apk':p.pin(raws['signed_apk'])},
        'actual_refs':actual,'unsigned_apk_ref':fingerprint(b['apk']),
        'build_identity_pin':{'entry':'assets/hepta-build-identity.json',**p.pin(identity_raw)},
        'payload_manifest_pin':payload_manifest,'signature_metadata_entries':metadata,
        'signature_verification':{'evidence_source':'actual_passed_functional030_signer_signed-certificate_command',
            'new_verification_invocation':False,'sign_result_ref':actual['sign_result'],
            'tool':fingerprint(cfg['tools']['apksigner']),'java':fingerprint(cfg['tools']['java']),
            'stdout':{'bytes':cmd['stdout_bytes'],'sha256':cmd['stdout_sha256']},
            'stderr':{'bytes':cmd['stderr_bytes'],'sha256':cmd['stderr_sha256']},'exit_code':cmd['returncode'],
            'timed_out':False,'timeout_status_basis':'successful_pinned_signer_subprocess_run_no_TimeoutExpired',
            'certificate_sha256':q.CERT,'apk_sha256':actual['signed_apk']['sha256']},
        'functional_scope':{'scope':SCOPE,'changed_classes':sorted(q.TARGETS),'changed_class_entries':3,
            'added_classes':sorted(q.ADDED),'added_class_entries':1,'removed_class_entries':0,'new_class_method_count':7,
            'unchanged_class_entries':2825,'main028_class_preserved':True,'main028_sha256':q.MAIN_SHA,
            'modified_existing_methods':5,'added_methods':3,'unchanged_existing_methods':316,
            'explicit_read_only_class_pins':readonly_class_pins,'explicit_read_only_classes_preserved':True,
            'prepared_input_overlays_preserved':True,'prepared_input_overlay_count':8,
            'strict_abi_or_accessor_exemptions':0,'changed_payload_entries':sorted(q.REPLACEMENTS),
            'unchanged_payload_entries':51,'added_payload_entries':0,'removed_payload_entries':0,
            'signed_unsigned_payloads_equal':True,'compiled_manifest_only_version_changed':True,
            'model_weights_and_native_payloads_unchanged':True,'source_restoration_claimed':False,
            'old029_async_scope_preserved':True,'original_deadlines_and_watchdogs_preserved':True,
            'exact_original_request_completion_required':True,'discarded_monitor_is_not_policy_success':True,
            'business_phone_qualified':False,
            'phone_qualification_inherited_as_new_pass':False,'new_model_or_HIA_capability_claimed':False},
        'source_refs':source_refs,'verification_source':gate_ref,'phone_operations':0,'controller_created':False,
        'new_signer_invocations':0,'new_semantic_inspector_invocations':0,'private_key_or_credential_files_read':False,
        'current_phone_idle_verified':False,'installer_original_live_idle_guards_required':True,
        'instrumentation_unknown_cleanup_latch_must_be_absent_before_phone_mutation':True,
        'all_observed_inputs_unchanged':True}
