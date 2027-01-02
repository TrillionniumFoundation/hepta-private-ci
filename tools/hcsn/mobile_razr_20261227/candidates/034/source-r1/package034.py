#!/usr/bin/env python3
"""Unsigned functional034 from actual032 plus disjoint qualified scope and HIA donors."""
import argparse, copy, hashlib, json, sys, types, zipfile
from pathlib import Path
CONTRACT_SHA='f60ee9c8be4dcd84d697857802839cb03151383cf53578c65fb73c09fb70d35e'
contract_path=Path(__file__).resolve().with_name('product034_contract.py')
raw=contract_path.read_bytes()
if hashlib.sha256(raw).hexdigest()!=CONTRACT_SHA: raise RuntimeError('034 contract source differs')
q=types.ModuleType('hepta034_input_contract');q.__file__=str(contract_path)
exec(compile(raw,str(contract_path),'exec'),q.__dict__)
for name in ('need','sha','MAIN','MAIN_SHA','TARGETS','ADDED','REPLACEMENTS','VERSION','VERSION_NAME','SCOPE','FIX','BUILDER027','BUILDER027_SHA','BUILD032','SIGNED032','normalize_manifest_tree'):
    globals()[name]=getattr(q,name)

def build(p,inputs,run,f,report):
    parent,cfg,tc,tools=f['parent'],f['cfg'],f['tc'],f['tools']
    classes,overlay,base=f['classes'],f['donor'],f['base']
    jar=run.root/'hepta-034-classes.jar'
    with zipfile.ZipFile(parent['compiled_jar']['path']) as original,zipfile.ZipFile(jar,'x') as dest:
        for item in original.infolist(): dest.writestr(copy.copy(item),overlay.get(item.filename,classes[item.filename]))
        for name in sorted(ADDED):
            entry=zipfile.ZipInfo(name,(1980,1,1,0,0,0));entry.compress_type=zipfile.ZIP_DEFLATED;entry.external_attr=0o644<<16
            dest.writestr(entry,overlay[name])
    rebuilt=p.zip_items(jar.read_bytes())
    need(set(rebuilt)==set(classes)|ADDED and {n for n in classes if classes[n]!=rebuilt[n]}==TARGETS
         and all(rebuilt[n]==overlay[n] for n in TARGETS|ADDED),'class delta exceeds two changed / eleven added production classes')
    need(sha(rebuilt[MAIN])==q.HIA_MAIN_SHA,'exact independently audited HIA MainActivity required')
    delta={'schema':'hepta.034.functional-class-delta.v1','changed_entries':2,'added_entries':11,'removed_entries':0,
        'additions':[{'name':n,'candidate':p.pin(rebuilt[n])} for n in sorted(ADDED)],
        'unchanged_entries':2837,'changes':[{'name':n,'parent':p.pin(classes[n]),'candidate':p.pin(rebuilt[n])} for n in sorted(TARGETS)],
        'main_original_methods_preserved':True,'hia_main_sha256':q.HIA_MAIN_SHA,'all_other_class_bytes_preserved':True,
        'donor':f['delivery']['donor'],'delivery':report['functional_delivery'],
        'method_proof':f['delivery']['refs']['method_proof'],'host_regression':f['delivery']['refs']['host_regression'],
        'source_restoration_claimed':False,'phone_qualified':False,'old029_async_scope_preserved':True}
    delta_path=run.write('CLASS-DELTA.json',p.encoded(delta))
    common={'reader':tc['support']['builder016'],'closure':tc['support']['synthetic_closure']}
    class_plan={**common,'kind':'classes','helper018':cfg['legacy_builder018'],
                'parent_jar':parent['compiled_jar'],'candidate_jar':p.file_id(jar)}
    class_plan_path=run.write('gates/class-plan.json',p.encoded(class_plan));class_gate_path=run.root/'CLASS-ABI-CLOSURE.json'
    run.command('original-class-gates',[sys.executable,'-I','-B',BUILDER027,'gate','--plan',class_plan_path,'--out',class_gate_path])
    class_gate=p.parse(class_gate_path.read_bytes())
    need(class_gate['passed'] is True and class_gate['exemptions']==[],'original class gates failed')
    def json_gate(apk=None):
        label='json-abi-apk' if apk else 'json-abi-jar';dest=run.root/(label.upper()+'.json')
        argv=[sys.executable,'-I','-B',tc['support']['json_abi_scanner']['path'],
              '--android-jar',tools['android_jar'],'--android-sha',tc['pins']['android_jar']['sha256'],
              '--jar',jar,'--jar-sha',p.file_id(jar)['sha256'],'--baseline',parent['compiled_jar']['path'],
              '--baseline-sha',parent['compiled_jar']['sha256'],'--report',dest,'--compact']
        if apk: argv+=['--apk',apk,'--apk-sha',p.file_id(apk)['sha256']]
        run.command(label,argv);check=p.parse(dest.read_bytes())
        need(check['passed'] is True and check['candidate']['passed'] is True
             and (apk is None or check['apk']['passed'] is True),'original JSON ABI gate failed')
        return p.file_id(dest)
    report['json_abi_jar']=json_gate()
    dex_dir=run.root/'dex';dex_dir.mkdir()
    argv=[tools['java'],'-Xmx768m','-cp',tools['d8_jar'],'com.android.tools.r8.D8','--release','--min-api','31','--lib',tools['android_jar'],'--output',dex_dir]
    for ref in tc['dependencies']:
        if Path(ref['path']).name!='json-20240313.jar': argv+=['--classpath',inputs.check(ref)]
    run.command('d8',[*argv,jar])
    need(sorted(path.name for path in dex_dir.glob('*.dex'))==['classes.dex'],'DEX partition changed')
    dex=(dex_dir/'classes.dex').read_bytes()
    manifest_path=run.write('AndroidManifest.xml',f['manifest']);resource_path=run.root/'resources.apk'
    run.command('aapt-link',[tools['aapt2'],'link','-I',tools['android_jar'],'--manifest',manifest_path,'-o',resource_path,'--debug-mode',tools['base_resources']])
    linked=p.zip_items(resource_path.read_bytes())
    need('AndroidManifest.xml' in linked and all(name=='AndroidManifest.xml' or base.get(name)==raw for name,raw in linked.items()),'compiled resource delta exceeds manifest')
    identity=copy.deepcopy(f['identity'])
    identity.update(version_code=VERSION,version_name=VERSION_NAME,source_mode='actual032_scope033_and_hia_r5_composition')
    identity['build_configuration']={**identity['build_configuration'],'manifest_source_sha256':sha(f['manifest'])}
    identity['parent032']={'build_result':p.file_id(BUILD032),'signed_apk':p.file_id(SIGNED032),
        'compiled_jar':parent['compiled_jar'],'identity_sha256':sha(base['assets/hepta-build-identity.json']),
        'qualified_parent_proof':report['parent032_proof']}
    identity['incremental034']={'scope':SCOPE,'functional_delivery':report['functional_delivery'],
        'donor':f['delivery']['donor'],'method_overlay_sources':f['delivery']['sources'],
        'method_proof':f['delivery']['refs']['method_proof'],'host_regression':f['delivery']['refs']['host_regression'],
        'class_delta':p.file_id(delta_path),'compiled_jar':p.file_id(jar),
        'strict_abi_and_accessor_closure':p.file_id(class_gate_path),
        'qualification_refs':f['delivery']['refs'],'hia_integration':f['hia_delivery'],
        'main_original_methods_preserved':True,'prepared_input_overlay_count':8,
        'model_weights_and_native_payloads_unchanged':True,
        'source_restoration_claimed':False,'phone_qualified':False,
        'general_foundation_completion_claimed':False,'guard_relaxation_claimed':False,
        'old029_async_scope_preserved':True,'old030_monitor_completion_preserved':True,'old031_current_history_preserved':True,'old032_readonly_lifecycle_preserved':True,
        'strict_home_history_and_final_fence_unchanged':True,'new_owner_or_action_or_cleanup_authority':False,
        'complete_retained_reader_inputs_fabricated':False,'original_deadlines_and_watchdogs_preserved':True}
    sources={row['path']:dict(row) for row in identity['source_inputs']}
    sources['AndroidManifest.xml']={'path':'AndroidManifest.xml','sha256':sha(f['manifest'])}
    for pin in f['delivery']['sources']:
        name='incremental034/method-overlay/'+str(Path(pin['path']).relative_to(FIX))
        need(name not in sources,'new source provenance key collides')
        sources[name]={'path':name,'sha256':pin['sha256']}
    for pin in f['hia_delivery']['sources']:
        name='incremental034/hia/'+str(Path(pin['path']).relative_to(q.HIA_ROOT))
        need(name not in sources,'HIA provenance collision')
        sources[name]={'path':name,'sha256':pin['sha256']}
    identity['source_inputs']=[sources[k] for k in sorted(sources)]
    identity_raw=p.encoded(identity)
    payload={**base,'AndroidManifest.xml':linked['AndroidManifest.xml'],'classes.dex':dex,'assets/hepta-build-identity.json':identity_raw}
    changed=sorted(name for name in base if base[name]!=payload[name])
    need(set(changed)==REPLACEMENTS and set(payload)==set(base),'APK payload delta exceeds three entries')
    payload_delta={'schema':'hepta.034.functional-apk-payload-delta.v1','parent_payload_entries':len(base),
        'candidate_payload_entries':len(payload),'unchanged_entries':len(base)-len(changed),
        'added_entries':0,'removed_entries':0,'signature_metadata_regenerated_separately':f['signatures'],
        'changes':[{'name':name,'parent':p.pin(base[name]),'candidate':p.pin(payload[name])} for name in changed],
        'all_other_payload_bytes_identical':True}
    payload_delta_path=run.write('APK-PAYLOAD-DELTA.json',p.encoded(payload_delta));run.write('BUILD-IDENTITY.json',identity_raw)
    with zipfile.ZipFile(SIGNED032) as archive:
        stored={item.filename for item in archive.infolist() if item.compress_type==zipfile.ZIP_STORED}
    unaligned=run.root/'unaligned-unsigned.apk'
    with zipfile.ZipFile(unaligned,'x') as archive:
        for name,raw in sorted(payload.items()):
            info=zipfile.ZipInfo(name,(1980,1,1,0,0,0));info.compress_type=zipfile.ZIP_STORED if name in stored else zipfile.ZIP_DEFLATED
            info.external_attr=0o644<<16;archive.writestr(info,raw)
    unsigned=run.root/('hepta-local-'+VERSION_NAME+'-unsigned.apk')
    run.command('zipalign',[tools['zipalign'],'-p','-f','4',unaligned,unsigned])
    run.command('alignment',[tools['zipalign'],'-c','-p','4',unsigned])
    need(p.zip_items(unsigned.read_bytes())==payload,'aligned payload readback differs')
    badge=run.command('badging',[tools['aapt2'],'dump','badging',unsigned]).decode('utf-8')
    need("versionCode='568766034'" in badge and "versionName='"+VERSION_NAME+"'" in badge,'actual APK version differs')
    need("sdkVersion:'31'" in badge and "targetSdkVersion:'35'" in badge and 'android.permission.INTERNET' not in badge,'API or permission boundary changed')
    before_tree=run.command('manifest-parent-tree',[tools['aapt2'],'dump','xmltree',SIGNED032,'--file','AndroidManifest.xml'])
    after_tree=run.command('manifest-candidate-tree',[tools['aapt2'],'dump','xmltree',unsigned,'--file','AndroidManifest.xml'])
    need(normalize_manifest_tree(before_tree)==normalize_manifest_tree(after_tree),'compiled manifest changed outside two versions')
    report['json_abi_apk']=json_gate(unsigned)
    apk_plan={**common,'kind':'apk','apk':p.file_id(unsigned),'class_gate':p.file_id(class_gate_path),'hia':tc['support']['hia_checker']}
    apk_plan_path=run.write('gates/apk-plan.json',p.encoded(apk_plan));apk_gate_path=run.root/'DEX-HIA-CLOSURE.json'
    run.command('original-apk-gates',[sys.executable,'-I','-B',BUILDER027,'gate','--plan',apk_plan_path,'--out',apk_gate_path])
    need(p.parse(apk_gate_path.read_bytes())['passed'] is True,'original DEX/HIA gates failed')
    inputs.recheck()
    report.update(passed=True,unsigned_apk_built=True,apk={**p.file_id(unsigned),'signed':False},
        compiled_jar=p.file_id(jar),production_dex=p.file_id(dex_dir/'classes.dex'),class_delta=p.file_id(delta_path),
        class_abi_closure=p.file_id(class_gate_path),dex_hia_closure=p.file_id(apk_gate_path),
        apk_payload_delta=p.file_id(payload_delta_path),manifest_source=p.file_id(manifest_path),
        original_inputs_unchanged=True,main_original_methods_preserved=True,prepared_input_overlays_preserved=True,prepared_input_overlay_count=8,
        existing_method_changes_allowlisted=True,native_and_model_payloads_unchanged=True,
        original_payloads_unchanged_except_three_declared_entries=True,strict_abi_or_accessor_exemptions=0,
        compiled_manifest_only_version_changed=True,minimum_android_api=31,target_android_api=35,
        source_restoration_claimed=False,actual_candidate_class_count=len(rebuilt),actual_apk_entry_count=len(payload))

def main():
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--out',required=True,type=Path);args=parser.parse_args()
    need(sys.flags.isolated==1 and sys.dont_write_bytecode and not sys.flags.optimize,'python3 -I -B without optimization required')
    need(args.out==q.TASK/'build-r1','fixed fresh034 build output required')
    p=q.load_module(BUILDER027,BUILDER027_SHA,'actual027_unchanged_packaging_support');inputs=p.Inputs();run=None
    report={'schema':'hepta.034.functional-selected-history-scope-build.v1','passed':False,'version_code':VERSION,'version_name':VERSION_NAME,
        'signed':False,'installed':False,'phone_operations':0,'package_scope':SCOPE,
        'business_phone_qualified':False,'new_model_capability_claimed':False,
        'source_restoration_claimed':False,'general_foundation_completion_claimed':False}
    try:
        inputs.check(p.file_id(Path(__file__).resolve()))
        f=q.preflight(p,inputs)
        protected={Path(row['resolved_path']) for row in inputs.observed.values()}
        protected.update((q.UI,f['tools']['java'].parent.parent,f['tools']['android_jar'].parent,q.FIX))
        run=p.Run(args.out,protected)
        parent_proof=run.write('PARENT032-PROOF.json',p.encoded(f['parent_proof']))
        delivery=run.write('FUNCTIONAL-DELIVERY.json',p.encoded(f['delivery']))
        report.update(builder=p.file_id(Path(__file__).resolve()),input_contract=p.file_id(contract_path),
            parent032_build=p.file_id(BUILD032),parent032_signed_apk=p.file_id(SIGNED032),
            parent032_proof=p.file_id(parent_proof),functional_delivery=p.file_id(delivery),
            functional_method_proof=f['delivery']['refs']['method_proof'],
            functional_host_regression=f['delivery']['refs']['host_regression'])
        build(p,inputs,run,f,report)
    except Exception as error: report.update(error_type=type(error).__name__,error=str(error))
    if run:
        report['commands']=run.commands;report['observed_inputs']=list(inputs.observed.values())
        result=run.write('BUILD-RESULT.json',p.encoded(report))
        if report['passed']:
            run.write('BUILD-COMPLETE.json',p.encoded({'schema':'hepta.034.functional-apk-complete.v1','passed':True,
                'result':p.file_id(result),'apk':report['apk'],'installed':False,'signed':False,'phone_operations':0}))
    print(json.dumps({key:report.get(key) for key in ('passed','version_code','apk','error','signed','phone_operations')},ensure_ascii=False))
    return 0 if report['passed'] else 1
if __name__=='__main__': raise SystemExit(main())
