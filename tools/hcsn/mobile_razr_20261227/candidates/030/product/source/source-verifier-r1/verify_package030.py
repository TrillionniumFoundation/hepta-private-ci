#!/usr/bin/env python3
"""Independently inspect actual030 against signed029 and the exact tested completion donor."""
import argparse,base64,copy,hashlib,json,sys,types
from pathlib import Path
CONTRACT_SHA='224449f3b8572943a0ed497b1d47243ec74318bdda9d05a8453afa79be3b736e'
PACKAGER_SHA='1fe97ad774ef1436d1f1b436e763b50119c6e91559c89721438bf2012bbe1ced'
contract_path=Path('/home/qq/hepta-razr-daf91a-20261231/release022/product030-monitor-completion-r1/source-r1/product030_contract.py')
raw=contract_path.read_bytes()
if hashlib.sha256(raw).hexdigest()!=CONTRACT_SHA: raise RuntimeError('exact030 contract required')
q=types.ModuleType('hepta030_independent_inputs');q.__file__=str(contract_path)
exec(compile(raw,str(contract_path),'exec'),q.__dict__)
need=q.need
BUILD=q.TASK/'build-r1'
INSPECTOR=q.TASK/'source-verifier-r1/MonitorBytecodeAudit030.java'
INSPECTOR_SHA='a5a8bb65ab01ec2bcc53f783aeb944bf877f8e6bffd78b42d96b59673b585e9b'
INSPECTOR_BYTES=2276

def check_commands(p,inputs,f,b):
    tc,tools,parent=f['tc'],f['tools'],f['parent'];jar=Path(b['compiled_jar']['path']);apk=Path(b['apk']['path'])
    d8=[tools['java'],'-Xmx768m','-cp',tools['d8_jar'],'com.android.tools.r8.D8','--release','--min-api','31','--lib',tools['android_jar'],'--output',BUILD/'dex']
    for pin in tc['dependencies']:
        if Path(pin['path']).name!='json-20240303.jar':d8+=['--classpath',inputs.check(pin)]
    def json_cmd(apk_mode):
        dest=BUILD/('JSON-ABI-APK.json' if apk_mode else 'JSON-ABI-JAR.json')
        a=[sys.executable,'-I','-B',tc['support']['json_abi_scanner']['path'],'--android-jar',tools['android_jar'],
           '--android-sha',tc['pins']['android_jar']['sha256'],'--jar',jar,'--jar-sha',b['compiled_jar']['sha256'],
           '--baseline',parent['compiled_jar']['path'],'--baseline-sha',parent['compiled_jar']['sha256'],'--report',dest,'--compact']
        if apk_mode:a+=['--apk',apk,'--apk-sha',b['apk']['sha256']]
        return a
    expected={
      'original-class-gates':[sys.executable,'-I','-B',q.BUILDER027,'gate','--plan',BUILD/'gates/class-plan.json','--out',BUILD/'CLASS-ABI-CLOSURE.json'],
      'json-abi-jar':json_cmd(False),'d8':d8+[jar],
      'aapt-link':[tools['aapt2'],'link','-I',tools['android_jar'],'--manifest',BUILD/'AndroidManifest.xml','-o',BUILD/'resources.apk','--debug-mode',tools['base_resources']],
      'zipalign':[tools['zipalign'],'-p','-f','4',BUILD/'unaligned-unsigned.apk',apk],
      'alignment':[tools['zipalign'],'-c','-p','4',apk],
      'badging':[tools['aapt2'],'dump','badging',apk],
      'manifest-parent-tree':[tools['aapt2'],'dump','xmltree',q.SIGNED029,'--file','AndroidManifest.xml'],
      'manifest-candidate-tree':[tools['aapt2'],'dump','xmltree',apk,'--file','AndroidManifest.xml'],
      'json-abi-apk':json_cmd(True),
      'original-apk-gates':[sys.executable,'-I','-B',q.BUILDER027,'gate','--plan',BUILD/'gates/apk-plan.json','--out',BUILD/'DEX-HIA-CLOSURE.json']}
    need([r['name'] for r in b['commands']]==list(expected),'build command cohort differs')
    streams={}
    for row in b['commands']:
        name=row['name'];need(row['returncode']==0 and row['timed_out'] is False and row['argv']==[str(v) for v in expected[name]],'build command binding differs: '+name)
        for stream in ('stdout','stderr'):
            need(row[stream]['path']==str(BUILD/'commands'/(name+'.'+stream)),'build command stream path differs')
            value=inputs.read(row[stream])
            if stream=='stdout':streams[name]=value
    return streams

def methods(raw):
    result={}
    for line in raw.decode('utf-8').splitlines():
        parts=line.split('\t')
        if parts[0]=='METHOD':
            need(len(parts)==5,'malformed semantic method output');key=(parts[1],parts[2])
            need(key not in result,'duplicate semantic method output')
            result[key]=(parts[3],base64.b64decode(parts[4],validate=True))
        else:need(parts[0]=='CALL' and len(parts)==5,'unexpected semantic inspector output')
    need(result,'no semantic methods inspected');return result

def inspect_methods(p,inputs,run,f,b):
    inspector={'path':str(INSPECTOR),'bytes':INSPECTOR_BYTES,'sha256':INSPECTOR_SHA};inputs.check(inspector)
    exports=[]
    for package in ('jdk.internal.org.objectweb.asm','jdk.internal.org.objectweb.asm.tree','jdk.internal.org.objectweb.asm.util'):
        exports+=['--add-exports','java.base/'+package+'=ALL-UNNAMED']
    out=run.root/'inspector-classes';out.mkdir();java=f['tools']['java']
    run.command('compile-semantic-inspector',[java,'-m','jdk.compiler/com.sun.tools.javac.Main',*exports,'-d',out,INSPECTOR])
    before_raw=run.command('inspect-actual029',[java,*exports,'-cp',out,'MonitorBytecodeAudit030',f['parent']['compiled_jar']['path']])
    after_raw=run.command('inspect-actual030',[java,*exports,'-cp',out,'MonitorBytecodeAudit030',b['compiled_jar']['path']])
    before,after_all=methods(before_raw),methods(after_raw)
    ticket=q.PREFIX+'GeneralMonitorRequestCompletion';new_ticket={k:v for k,v in after_all.items() if k[0]==ticket}
    after={k:v for k,v in after_all.items() if k[0]!=ticket}
    need(not any(k[0]==ticket for k in before) and len(new_ticket)==7,'exact new completion class method cohort required')
    delta=[{'class':k[0],'method':k[1],'before':k in before,'after':k in after} for k in sorted(set(before)|set(after)) if before.get(k)!=after.get(k)]
    expected=[]
    for row in f['method_proof']['modified_classes']:
        expected.extend({'class':row['entry'][:-6],'method':m,'before':True,'after':True} for m in row['modified_existing_methods'])
    m=q.PREFIX+'ProfileTaskPolicy$MonitorRead';a=q.PREFIX+'BackgroundDisplayBroker$PublicPolicyFailureAudit';t='L'+ticket+';'
    expected += [
      {'class':m,'method':'bindRequestCompletion(Ljava/lang/Object;'+t+')V','before':False,'after':True},
      {'class':m,'method':'discardCompletedRequestDeadline(Ljava/lang/Exception;Ljava/lang/Object;'+t+'JJJZ)Z','before':False,'after':True},
      {'class':a,'method':'recordCompletedRequestMonitorDiscard(Ljava/util/Map;)V','before':False,'after':True}]
    expected.sort(key=lambda row:(row['class'],row['method']))
    need(delta==expected,'independent actual029 ->030 semantic method delta differs')
    unchanged=sum(k in after and after[k]==v for k,v in before.items())
    need(unchanged==316 and len(set(after)-set(before))==3 and not set(before)-set(after),'existing method retention differs')
    report={'schema':'hepta.030.actual-semantic-method-comparison.v1','passed':True,'parent':f['parent']['compiled_jar'],
        'candidate':b['compiled_jar'],'inspector':inspector,'method_delta':delta,'unchanged_existing_methods':unchanged,
        'modified_existing_methods':5,'added_methods_in_existing_classes':3,'new_class_method_count':7,'removed_methods':0,
        'preserved_prepared_input_overlay_count':8,'prepared_input_basis':'all 2825 unrelated classes and all 316 non-allowlisted methods of changed original classes remain equal',
        'old029_async_scope_preserved':True,'main028_guidance_preserved':True,
        'donor_delivery':q.ref(b['functional_delivery']),'phone_operations':0}
    return run.write('METHOD-DELTA.json',p.encoded(report))

def artifacts(p,inputs,run,f,b,report):
    keys=('compiled_jar','production_dex','class_delta','class_abi_closure','dex_hia_closure','apk_payload_delta','manifest_source','json_abi_jar','json_abi_apk','parent029_proof')
    for key in keys:inputs.check(b[key])
    need(b['compiled_jar']['path']==str(BUILD/'hepta-030-classes.jar')
         and b['apk']['path']==str(BUILD/('hepta-local-'+q.VERSION_NAME+'-unsigned.apk')),'exact candidate locations required')
    classes=p.zip_items(inputs.read(b['compiled_jar'],32*1024*1024));old=f['classes']
    need(set(classes)==set(old)|q.ADDED and {n for n in old if old[n]!=classes[n]}==q.TARGETS
         and all(classes[n]==f['donor'][n] for n in q.TARGETS|q.ADDED),'actual complete030 JAR not exact029 plus four-entry donor')
    need(classes[q.MAIN]==old[q.MAIN] and q.sha(classes[q.MAIN])==q.MAIN_SHA,'Main028 class changed')
    delta=p.parse(inputs.read(b['class_delta']))
    expected=[{'name':n,'parent':p.pin(old[n]),'candidate':p.pin(classes[n])} for n in sorted(q.TARGETS)]
    need(delta['schema']=='hepta.030.functional-class-delta.v1' and delta['changes']==expected
         and delta['changed_entries']==3 and delta['unchanged_entries']==2825
         and delta['added_entries']==1 and delta['removed_entries']==0
         and delta['additions']==[{'name':n,'candidate':p.pin(classes[n])} for n in sorted(q.ADDED)] and delta['main028_class_preserved'] is True
         and delta['main028_sha256']==q.MAIN_SHA and delta['all_other_class_bytes_preserved'] is True
         and q.ref(delta['donor'])==q.ref(f['delivery']['donor']) and q.ref(delta['delivery'])==q.ref(p.file_id(BUILD/'FUNCTIONAL-DELIVERY.json')),
         'actual class delta evidence differs')
    cg=p.parse(inputs.read(b['class_abi_closure']));dg=p.parse(inputs.read(b['dex_hia_closure']))
    need(cg['passed'] is True and cg['exemptions']==[] and dg['passed'] is True
         and dg['dex_accessor_closure']['pass'] is True and dg['native_hia']['pass'] is True,'actual original ABI/accessor/DEX/HIA gates failed')
    for key in ('json_abi_jar','json_abi_apk'):
        gate=p.parse(inputs.read(b[key]));need(gate['passed'] is True and gate['candidate']['passed'] is True,'JSON ABI candidate failed')
        if key=='json_abi_apk':need(gate['apk']['passed'] is True,'JSON ABI DEX failed')
    common={'reader':f['tc']['support']['builder016'],'closure':f['tc']['support']['synthetic_closure']}
    cp=p.parse(inputs.read(p.file_id(BUILD/'gates/class-plan.json')))
    ap=p.parse(inputs.read(p.file_id(BUILD/'gates/apk-plan.json')))
    need(cp=={**common,'kind':'classes','helper018':f['cfg']['legacy_builder018'],'parent_jar':f['parent']['compiled_jar'],'candidate_jar':p.file_id(Path(b['compiled_jar']['path']))},'class ABI plan not bound to actual030')
    need(ap=={**common,'kind':'apk','apk':p.file_id(Path(b['apk']['path'])),'class_gate':p.file_id(Path(b['class_abi_closure']['path'])),'hia':f['tc']['support']['hia_checker']},'APK HIA plan not bound to actual030')
    apk=p.zip_items(inputs.read(b['apk'],512*1024*1024));base=f['base']
    need(len(apk)==54 and set(apk)==set(base) and {n for n in base if apk[n]!=base[n]}==q.REPLACEMENTS,'APK must preserve51 payloads exactly')
    need(apk['classes.dex']==inputs.read(b['production_dex'],32*1024*1024),'actual APK DEX differs from compiled DEX')
    linked=p.zip_items(inputs.read(p.file_id(BUILD/'resources.apk'),32*1024*1024))
    need(apk['AndroidManifest.xml']==linked['AndroidManifest.xml']
         and all(n=='AndroidManifest.xml' or base.get(n)==v for n,v in linked.items()),'actual AAPT resource delta differs')
    need(inputs.read(b['manifest_source'])==f['manifest'],'source manifest changed outside version')
    pd=p.parse(inputs.read(b['apk_payload_delta']))
    need(pd['schema']=='hepta.030.functional-apk-payload-delta.v1' and pd['parent_payload_entries']==pd['candidate_payload_entries']==54
         and pd['unchanged_entries']==51 and pd['added_entries']==pd['removed_entries']==0
         and pd['changes']==[{'name':n,'parent':p.pin(base[n]),'candidate':p.pin(apk[n])} for n in sorted(q.REPLACEMENTS)]
         and pd['all_other_payload_bytes_identical'] is True,'APK payload delta receipt differs')
    actual_identity=p.parse(apk['assets/hepta-build-identity.json'])
    expected_identity=copy.deepcopy(f['identity'])
    expected_identity.update(version_code=q.VERSION,version_name=q.VERSION_NAME,source_mode='actual029_exact_completed_rpc_monitor_overlay')
    expected_identity['build_configuration']={**expected_identity['build_configuration'],'manifest_source_sha256':q.sha(f['manifest'])}
    expected_identity['parent029']={'build_result':p.file_id(q.BUILD029),'signed_apk':p.file_id(q.SIGNED029),
        'compiled_jar':f['parent']['compiled_jar'],'identity_sha256':q.sha(base['assets/hepta-build-identity.json']),'qualified_parent_proof':b['parent029_proof']}
    expected_identity['incremental030']={'scope':q.SCOPE,'functional_delivery':b['functional_delivery'],
        'donor':f['delivery']['donor'],'method_overlay_sources':f['delivery']['sources'],
        'method_proof':f['delivery']['refs']['method_proof'],'host_regression':f['delivery']['refs']['host_regression'],
        'class_delta':b['class_delta'],'compiled_jar':b['compiled_jar'],'strict_abi_and_accessor_closure':b['class_abi_closure'],
        'main028_class_preserved':True,'prepared_input_overlay_count':8,'model_weights_and_native_payloads_unchanged':True,
        'source_restoration_claimed':False,'phone_qualified':False,'general_foundation_completion_claimed':False,
        'guard_relaxation_claimed':False,'old029_async_scope_preserved':True,'exact_original_request_completion_required':True,
        'discarded_monitor_is_not_policy_success':True,'original_deadlines_and_watchdogs_preserved':True}
    sources={r['path']:dict(r) for r in expected_identity['source_inputs']}
    sources['AndroidManifest.xml']={'path':'AndroidManifest.xml','sha256':q.sha(f['manifest'])}
    for pin in f['delivery']['sources']:
        name='incremental030/method-overlay/'+str(Path(pin['path']).relative_to(q.FIX));need(name not in sources,'source provenance collision')
        sources[name]={'path':name,'sha256':pin['sha256']}
    expected_identity['source_inputs']=[sources[k] for k in sorted(sources)]
    need(actual_identity==expected_identity and apk['assets/hepta-build-identity.json']==p.encoded(expected_identity),'actual030 build identity source provenance differs')
    complete=p.parse(inputs.read(p.file_id(BUILD/'BUILD-COMPLETE.json')))
    need(complete['schema']=='hepta.030.functional-apk-complete.v1' and complete['passed'] is True
         and q.ref(complete['result'])==q.ref(report['build_result']) and q.ref(complete['apk'])==q.ref(b['apk'])
         and complete['installed'] is False and complete['signed'] is False and complete['phone_operations']==0,'actual030 completion differs')
    method_path=inspect_methods(p,inputs,run,f,b)
    before=run.command('actual-parent-manifest',[f['tools']['aapt2'],'dump','xmltree',q.SIGNED029,'--file','AndroidManifest.xml'])
    after=run.command('actual-candidate-manifest',[f['tools']['aapt2'],'dump','xmltree',b['apk']['path'],'--file','AndroidManifest.xml'])
    need(q.normalize_manifest_tree(before)==q.normalize_manifest_tree(after),'independent compiled manifest semantic delta differs')
    report.update(candidate_apk=q.ref(b['apk']),candidate_jar=q.ref(b['compiled_jar']),method_delta=q.ref(p.file_id(method_path)),
        class_delta=q.ref(b['class_delta']),apk_payload_delta=q.ref(b['apk_payload_delta']),
        build_identity_pin=p.pin(apk['assets/hepta-build-identity.json']),
        payload_manifest={n:p.pin(v) for n,v in sorted(apk.items())},
        main028_class_preserved=True,prepared_input_overlays_preserved=True,prepared_input_overlay_count=8,
        native_and_model_payloads_unchanged=True,unchanged_apk_payloads=51,unchanged_class_entries=2825,
        changed_class_entries=3,added_class_entries=1,modified_existing_methods=5,added_methods=3,unchanged_existing_methods=316,
        new_class_method_count=7,old029_async_scope_preserved=True,original_deadlines_and_watchdogs_preserved=True,
        strict_abi_or_accessor_exemptions=0,compiled_manifest_only_version_changed=True,
        original_build_gate_evidence_revalidated=True,original_build_gates_reexecuted_here=False,
        parent029_signature_qualification_revalidated=True,actual_method_inspection_executed_here=True,
        all_inputs_unchanged=True,passed=True)

def main():
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--build-sha256',required=True);parser.add_argument('--out',required=True,type=Path);a=parser.parse_args()
    need(sys.flags.isolated==1 and sys.dont_write_bytecode and not sys.flags.optimize,'python3 -I -B required')
    need(a.out==q.TASK/'verify-r1','fresh independent030 verification directory required')
    p=q.load_module(q.BUILDER027,q.BUILDER027_SHA,'unchanged_original_packaging_support');inputs=p.Inputs();run=None
    report={'schema':'hepta.030.monitor-completion-independent-verification.v1','passed':False,'version_code':q.VERSION,
        'version_name':q.VERSION_NAME,'package_scope':q.SCOPE,'phone_operations':0,'signed':False,'installed':False,
        'source_restoration_claimed':False,'business_phone_qualified':False,'general_foundation_completion_claimed':False}
    try:
        inputs.check(p.file_id(Path(__file__).resolve()))
        b_ref=q.ref(p.file_id(BUILD/'BUILD-RESULT.json'));need(b_ref['sha256']==a.build_sha256,'reviewed build result differs')
        b=p.parse(inputs.read(b_ref));report['build_result']=b_ref
        need(b['schema']=='hepta.030.functional-monitor-completion-build.v1' and b['passed'] is True
             and b['package_scope']==q.SCOPE and b['version_code']==q.VERSION and b['version_name']==q.VERSION_NAME
             and b['unsigned_apk_built'] is True and b['phone_operations']==0 and b['signed'] is False and b['installed'] is False
             and b['source_restoration_claimed'] is False and b['business_phone_qualified'] is False
             and b['general_foundation_completion_claimed'] is False and b['new_model_capability_claimed'] is False,
             'qualified functional030 HOST build required')
        need(b['builder']['path']==str(q.TASK/'source-r1/package030.py') and b['builder']['sha256']==PACKAGER_SHA
             and b['input_contract']['sha256']==CONTRACT_SHA,'qualified builder sources differ')
        for row in b['observed_inputs']:inputs.check(row)
        f=q.preflight(p,inputs)
        need(inputs.read(b['functional_delivery'])==p.encoded(f['delivery']),'actual030 functional delivery receipt differs')
        need(q.ref(b['functional_delivery'])==q.ref(p.file_id(BUILD/'FUNCTIONAL-DELIVERY.json'))
             and q.ref(b['functional_method_proof'])==q.ref(f['delivery']['refs']['method_proof'])
             and q.ref(b['functional_host_regression'])==q.ref(f['delivery']['refs']['host_regression']),
             'build functional evidence linkage differs')
        streams=check_commands(p,inputs,f,b)
        need(q.normalize_manifest_tree(streams['manifest-parent-tree'])==q.normalize_manifest_tree(streams['manifest-candidate-tree']),'recorded manifest trees differ outside versions')
        protected={Path(row['resolved_path']) for row in inputs.observed.values()};protected.update((BUILD,q.FIX,q.UI))
        run=p.Run(a.out,protected)
        report.update(verifier=q.ref(p.file_id(Path(__file__).resolve())),input_contract=q.ref(p.file_id(contract_path)),
            delivery=q.ref(p.file_id(BUILD/'FUNCTIONAL-DELIVERY.json')),regression=q.ref(f['delivery']['refs']['host_regression']))
        artifacts(p,inputs,run,f,b,report);inputs.recheck()
    except Exception as e:report.update(passed=False,error_type=type(e).__name__,error=str(e))
    if run:
        report['commands']=run.commands;report['observed_inputs']=list(inputs.observed.values())
        dest=run.write('VERIFICATION.json',p.encoded(report))
        if report['passed']:run.write('VERIFICATION-COMPLETE.json',p.encoded({'schema':'hepta.030.independent-verification-complete.v1','passed':True,'report':p.file_id(dest),'candidate_apk':report['candidate_apk'],'phone_operations':0}))
    print(json.dumps({k:report.get(k) for k in ('passed','candidate_apk','method_delta','error','phone_operations')}))
    return 0 if report['passed'] else 1
if __name__=='__main__':raise SystemExit(main())
