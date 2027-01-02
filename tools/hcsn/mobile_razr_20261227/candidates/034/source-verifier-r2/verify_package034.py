#!/usr/bin/env python3
"""Independently inspect actual034 against signed032 and the exact qualified selected-history donor."""
import argparse,base64,copy,hashlib,json,sys,types
from pathlib import Path
CONTRACT_SHA='f60ee9c8be4dcd84d697857802839cb03151383cf53578c65fb73c09fb70d35e'
PACKAGER_SHA='b9c5d68338d669f6b3e13e7de9b130765a253882293bd2533b714d6e42eea02d'
contract_path=Path('/home/qq/hepta-razr-7981e29f-unified034-r1/source-r1/product034_contract.py')
raw=contract_path.read_bytes()
if hashlib.sha256(raw).hexdigest()!=CONTRACT_SHA: raise RuntimeError('exact034 contract required')
q=types.ModuleType('hepta034_independent_inputs');q.__file__=str(contract_path)
exec(compile(raw,str(contract_path),'exec'),q.__dict__)
need=q.need
BUILD=q.TASK/'build-r1'
INSPECTOR=q.TASK/'source-verifier-r2/SelectedHistoryScopeBytecodeAudit034.java'
INSPECTOR_SHA='61e5b2eed03a4277af7cc7e84d39a29999a617eecd1dd5031328ff879cd7b80e'
INSPECTOR_BYTES=2923

def check_commands(p,inputs,f,b):
    tc,tools,parent=f['tc'],f['tools'],f['parent'];jar=Path(b['compiled_jar']['path']);apk=Path(b['apk']['path'])
    d8=[tools['java'],'-Xmx768m','-cp',tools['d8_jar'],'com.android.tools.r8.D8','--release','--min-api','31','--lib',tools['android_jar'],'--output',BUILD/'dex']
    for pin in tc['dependencies']:
        if Path(pin['path']).name!='json-20240313.jar':d8+=['--classpath',inputs.check(pin)]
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
      'manifest-parent-tree':[tools['aapt2'],'dump','xmltree',q.SIGNED032,'--file','AndroidManifest.xml'],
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
        elif parts[0]=='CLASS':need(len(parts)==3,'malformed explicit class record')
        else:need(parts[0]=='CALL' and len(parts)==5,'unexpected semantic inspector output')
    need(result,'no semantic methods inspected');return result

def class_inventory(raw):
    result={}
    for line in raw.decode('utf-8').splitlines():
        parts=line.split('\t')
        if parts[0]=='CLASS':
            need(len(parts)==3 and parts[1] not in result and len(parts[2])==64,'explicit unique class record')
            result[parts[1]]=parts[2]
    return result

def inspect_methods(p,inputs,run,f,b):
    inspector={'path':str(INSPECTOR),'bytes':INSPECTOR_BYTES,'sha256':INSPECTOR_SHA};inputs.check(inspector)
    exports=[]
    for package in ('jdk.internal.org.objectweb.asm','jdk.internal.org.objectweb.asm.tree','jdk.internal.org.objectweb.asm.util'):
        exports+=['--add-exports','java.base/'+package+'=ALL-UNNAMED']
    out=run.root/'inspector-classes';out.mkdir();java=f['tools']['java']
    run.command('compile-semantic-inspector',[java,'-m','jdk.compiler/com.sun.tools.javac.Main',*exports,'-d',out,INSPECTOR])
    before_raw=run.command('inspect-actual032',[java,*exports,'-cp',out,'SelectedHistoryScopeBytecodeAudit034',f['parent']['compiled_jar']['path']])
    after_raw=run.command('inspect-actual034',[java,*exports,'-cp',out,'SelectedHistoryScopeBytecodeAudit034',b['compiled_jar']['path']])
    before,after_all=methods(before_raw),methods(after_raw)
    old_classes={n[:-6] for n in q.TARGETS};new_classes={n[:-6] for n in q.ADDED}
    candidate_classes=p.zip_items(inputs.read(b['compiled_jar'],32*1024*1024))
    need(class_inventory(before_raw)=={n[:-6]:q.sha(f['classes'][n]) for n in q.TARGETS}
         and class_inventory(after_raw)=={n[:-6]:q.sha(candidate_classes[n]) for n in q.TARGETS|q.ADDED},
         'exact explicit original/new class identities, including zero-method markers')
    after={k:v for k,v in after_all.items() if k[0] in old_classes}
    helpers={k:v for k,v in after_all.items() if k[0] in new_classes}
    need(not set(before)-set(after),'original method removed')
    changed={k for k,v in before.items() if after[k]!=v}
    expected={(owner,method) for owner,rows in q.EXPECTED_METHODS.items() for method in rows}
    need(changed==expected and len(changed)==3,'independent exact three old-method deltas')
    added=set(after)-set(before);unchanged=sum(after[k]==v for k,v in before.items())
    need(unchanged==331 and len(added)==1 and len(new_classes)==11,'original method preservation count')
    need(added=={(q.OWNER,q.ADDED_METHOD)} and all((int(after[k][1].split(b'\n',1)[0]) & 15)==10 for k in added),
         'only the exact private static discovery helper may be added')
    delta=[{'class':k[0],'method':k[1],'before':k in before,'after':True} for k in sorted(changed|added)]
    report={'schema':'hepta.034.actual-semantic-method-comparison.v1','passed':True,'parent':f['parent']['compiled_jar'],
        'candidate':b['compiled_jar'],'inspector':inspector,'method_delta':delta,'unchanged_existing_methods':unchanged,
        'modified_existing_methods':3,'added_methods_in_existing_classes':1,'new_class_method_count':len(helpers),
        'new_class_count':11,'removed_methods':0,'preserved_prepared_input_overlay_count':8,
        'prepared_input_basis':'all 2837 unrelated entries,292 MainActivity methods and39 scope methods remain equal',
        'old029_async_scope_preserved':True,'old030_monitor_completion_preserved':True,'old031_current_history_preserved':True,
        'main_original_methods_preserved':True,'donor_delivery':q.ref(b['functional_delivery']),'phone_operations':0}
    return run.write('METHOD-DELTA.json',p.encoded(report))


def artifacts(p,inputs,run,f,b,report):
    keys=('compiled_jar','production_dex','class_delta','class_abi_closure','dex_hia_closure','apk_payload_delta','manifest_source','json_abi_jar','json_abi_apk','parent032_proof')
    for key in keys:inputs.check(b[key])
    need(b['compiled_jar']['path']==str(BUILD/'hepta-034-classes.jar')
         and b['apk']['path']==str(BUILD/('hepta-local-'+q.VERSION_NAME+'-unsigned.apk')),'exact candidate locations required')
    classes=p.zip_items(inputs.read(b['compiled_jar'],32*1024*1024));old=f['classes']
    need(set(classes)==set(old)|q.ADDED and {n for n in old if old[n]!=classes[n]}==q.TARGETS
         and all(classes[n]==f['donor'][n] for n in q.TARGETS|q.ADDED),'actual complete034 JAR not exact032 plus the two exact disjoint donors')
    need(q.sha(classes[q.MAIN])==q.HIA_MAIN_SHA,'HIA MainActivity differs')
    delta=p.parse(inputs.read(b['class_delta']))
    expected=[{'name':n,'parent':p.pin(old[n]),'candidate':p.pin(classes[n])} for n in sorted(q.TARGETS)]
    need(delta['schema']=='hepta.034.functional-class-delta.v1' and delta['changes']==expected
         and delta['changed_entries']==2 and delta['unchanged_entries']==2837
         and delta['added_entries']==11 and delta['removed_entries']==0
         and delta['additions']==[{'name':n,'candidate':p.pin(classes[n])} for n in sorted(q.ADDED)] and delta['main_original_methods_preserved'] is True
         and delta['hia_main_sha256']==q.HIA_MAIN_SHA and delta['all_other_class_bytes_preserved'] is True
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
    need(cp=={**common,'kind':'classes','helper018':f['cfg']['legacy_builder018'],'parent_jar':f['parent']['compiled_jar'],'candidate_jar':p.file_id(Path(b['compiled_jar']['path']))},'class ABI plan not bound to actual034')
    need(ap=={**common,'kind':'apk','apk':p.file_id(Path(b['apk']['path'])),'class_gate':p.file_id(Path(b['class_abi_closure']['path'])),'hia':f['tc']['support']['hia_checker']},'APK HIA plan not bound to actual034')
    apk=p.zip_items(inputs.read(b['apk'],512*1024*1024));base=f['base']
    need(len(apk)==54 and set(apk)==set(base) and {n for n in base if apk[n]!=base[n]}==q.REPLACEMENTS,'APK must preserve51 payloads exactly')
    need(apk['classes.dex']==inputs.read(b['production_dex'],32*1024*1024),'actual APK DEX differs from compiled DEX')
    linked=p.zip_items(inputs.read(p.file_id(BUILD/'resources.apk'),32*1024*1024))
    need(apk['AndroidManifest.xml']==linked['AndroidManifest.xml']
         and all(n=='AndroidManifest.xml' or base.get(n)==v for n,v in linked.items()),'actual AAPT resource delta differs')
    need(inputs.read(b['manifest_source'])==f['manifest'],'source manifest changed outside version')
    pd=p.parse(inputs.read(b['apk_payload_delta']))
    need(pd['schema']=='hepta.034.functional-apk-payload-delta.v1' and pd['parent_payload_entries']==pd['candidate_payload_entries']==54
         and pd['unchanged_entries']==51 and pd['added_entries']==pd['removed_entries']==0
         and pd['changes']==[{'name':n,'parent':p.pin(base[n]),'candidate':p.pin(apk[n])} for n in sorted(q.REPLACEMENTS)]
         and pd['all_other_payload_bytes_identical'] is True,'APK payload delta receipt differs')
    actual_identity=p.parse(apk['assets/hepta-build-identity.json'])
    expected_identity=copy.deepcopy(f['identity'])
    expected_identity.update(version_code=q.VERSION,version_name=q.VERSION_NAME,source_mode='actual032_scope033_and_hia_r5_composition')
    expected_identity['build_configuration']={**expected_identity['build_configuration'],'manifest_source_sha256':q.sha(f['manifest'])}
    expected_identity['parent032']={'build_result':p.file_id(q.BUILD032),'signed_apk':p.file_id(q.SIGNED032),
        'compiled_jar':f['parent']['compiled_jar'],'identity_sha256':q.sha(base['assets/hepta-build-identity.json']),'qualified_parent_proof':b['parent032_proof']}
    expected_identity['incremental034']={'scope':q.SCOPE,'functional_delivery':b['functional_delivery'],
        'donor':f['delivery']['donor'],'method_overlay_sources':f['delivery']['sources'],
        'method_proof':f['delivery']['refs']['method_proof'],'host_regression':f['delivery']['refs']['host_regression'],
        'class_delta':b['class_delta'],'compiled_jar':b['compiled_jar'],'strict_abi_and_accessor_closure':b['class_abi_closure'],
        'qualification_refs':f['delivery']['refs'],'hia_integration':f['hia_delivery'],
        'main_original_methods_preserved':True,'prepared_input_overlay_count':8,'model_weights_and_native_payloads_unchanged':True,
        'source_restoration_claimed':False,'phone_qualified':False,'general_foundation_completion_claimed':False,
        'guard_relaxation_claimed':False,'old029_async_scope_preserved':True,'old030_monitor_completion_preserved':True,'old031_current_history_preserved':True,'old032_readonly_lifecycle_preserved':True,
        'strict_home_history_and_final_fence_unchanged':True,'new_owner_or_action_or_cleanup_authority':False,
        'complete_retained_reader_inputs_fabricated':False,'original_deadlines_and_watchdogs_preserved':True}
    sources={r['path']:dict(r) for r in expected_identity['source_inputs']}
    sources['AndroidManifest.xml']={'path':'AndroidManifest.xml','sha256':q.sha(f['manifest'])}
    for pin in f['delivery']['sources']:
        name='incremental034/method-overlay/'+str(Path(pin['path']).relative_to(q.FIX));need(name not in sources,'source provenance collision')
        sources[name]={'path':name,'sha256':pin['sha256']}
    for pin in f['hia_delivery']['sources']:
        name='incremental034/hia/'+str(Path(pin['path']).relative_to(q.HIA_ROOT));need(name not in sources,'HIA provenance collision')
        sources[name]={'path':name,'sha256':pin['sha256']}
    expected_identity['source_inputs']=[sources[k] for k in sorted(sources)]
    need(actual_identity==expected_identity and apk['assets/hepta-build-identity.json']==p.encoded(expected_identity),'actual034 build identity source provenance differs')
    complete=p.parse(inputs.read(p.file_id(BUILD/'BUILD-COMPLETE.json')))
    need(complete['schema']=='hepta.034.functional-apk-complete.v1' and complete['passed'] is True
         and q.ref(complete['result'])==q.ref(report['build_result']) and q.ref(complete['apk'])==q.ref(b['apk'])
         and complete['installed'] is False and complete['signed'] is False and complete['phone_operations']==0,'actual034 completion differs')
    method_path=inspect_methods(p,inputs,run,f,b)
    before_main=run.write('MainActivity.before.class',old[q.MAIN])
    after_main=run.write('MainActivity.after.class',classes[q.MAIN])
    hia_audit=run.root/'HIA-METHOD-AUDIT.json'
    inputs.check(q.HIA_AUDITOR)
    run.command('hia-exact-reverse-audit',[sys.executable,'-B',q.HIA_AUDITOR['path'],before_main,after_main,hia_audit])
    need(p.parse(hia_audit.read_bytes())==f['hia_method_audit'],'fresh HIA method reversal differs')
    report['hia_method_audit']=p.file_id(hia_audit)
    before=run.command('actual-parent-manifest',[f['tools']['aapt2'],'dump','xmltree',q.SIGNED032,'--file','AndroidManifest.xml'])
    after=run.command('actual-candidate-manifest',[f['tools']['aapt2'],'dump','xmltree',b['apk']['path'],'--file','AndroidManifest.xml'])
    need(q.normalize_manifest_tree(before)==q.normalize_manifest_tree(after),'independent compiled manifest semantic delta differs')
    report.update(candidate_apk=q.ref(b['apk']),candidate_jar=q.ref(b['compiled_jar']),method_delta=q.ref(p.file_id(method_path)),
        class_delta=q.ref(b['class_delta']),apk_payload_delta=q.ref(b['apk_payload_delta']),
        build_identity_pin=p.pin(apk['assets/hepta-build-identity.json']),
        payload_manifest={n:p.pin(v) for n,v in sorted(apk.items())},
        main_original_methods_preserved=True,prepared_input_overlays_preserved=True,prepared_input_overlay_count=8,
        native_and_model_payloads_unchanged=True,unchanged_apk_payloads=51,unchanged_class_entries=2837,
        changed_class_entries=2,added_class_entries=11,modified_existing_methods=3,added_methods=1,unchanged_existing_methods=331,
        new_class_method_count=p.parse(method_path.read_bytes())['new_class_method_count'],old029_async_scope_preserved=True,old032_readonly_lifecycle_preserved=True,original_deadlines_and_watchdogs_preserved=True,
        strict_abi_or_accessor_exemptions=0,compiled_manifest_only_version_changed=True,
        original_build_gate_evidence_revalidated=True,original_build_gates_reexecuted_here=False,
        parent032_signature_qualification_revalidated=True,actual_method_inspection_executed_here=True,
        all_inputs_unchanged=True,passed=True)

def main():
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--build-sha256',required=True);parser.add_argument('--out',required=True,type=Path);a=parser.parse_args()
    need(sys.flags.isolated==1 and sys.dont_write_bytecode and not sys.flags.optimize,'python3 -I -B required')
    need(a.out==q.TASK/'verify-r2','fresh independent034 verification directory required')
    p=q.load_module(q.BUILDER027,q.BUILDER027_SHA,'unchanged_original_packaging_support');inputs=p.Inputs();run=None
    report={'schema':'hepta.034.selected-history-scope-independent-verification.v1','passed':False,'version_code':q.VERSION,
        'version_name':q.VERSION_NAME,'package_scope':q.SCOPE,'phone_operations':0,'signed':False,'installed':False,
        'source_restoration_claimed':False,'business_phone_qualified':False,'general_foundation_completion_claimed':False}
    try:
        inputs.check(p.file_id(Path(__file__).resolve()))
        b_ref=q.ref(p.file_id(BUILD/'BUILD-RESULT.json'));need(b_ref['sha256']==a.build_sha256,'reviewed build result differs')
        b=p.parse(inputs.read(b_ref));report['build_result']=b_ref
        need(b['schema']=='hepta.034.functional-selected-history-scope-build.v1' and b['passed'] is True
             and b['package_scope']==q.SCOPE and b['version_code']==q.VERSION and b['version_name']==q.VERSION_NAME
             and b['unsigned_apk_built'] is True and b['phone_operations']==0 and b['signed'] is False and b['installed'] is False
             and b['source_restoration_claimed'] is False and b['business_phone_qualified'] is False
             and b['general_foundation_completion_claimed'] is False and b['new_model_capability_claimed'] is False,
             'qualified functional034 HOST build required')
        need(b['builder']['path']==str(q.TASK/'source-r1/package034.py') and b['builder']['sha256']==PACKAGER_SHA
             and b['input_contract']['sha256']==CONTRACT_SHA,'qualified builder sources differ')
        for row in b['observed_inputs']:inputs.check(row)
        f=q.preflight(p,inputs)
        need(inputs.read(b['functional_delivery'])==p.encoded(f['delivery']),'actual034 functional delivery receipt differs')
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
        if report['passed']:run.write('VERIFICATION-COMPLETE.json',p.encoded({'schema':'hepta.034.independent-verification-complete.v1','passed':True,'report':p.file_id(dest),'candidate_apk':report['candidate_apk'],'phone_operations':0}))
    print(json.dumps({k:report.get(k) for k in ('passed','candidate_apk','method_delta','error','phone_operations')}))
    return 0 if report['passed'] else 1
if __name__=='__main__':raise SystemExit(main())
