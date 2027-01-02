"""Independent unsigned035 verification; no signing, private-key access, or Phone calls."""
import argparse,copy,hashlib,json,sys,types
from pathlib import Path
CONTRACT_SHA='6394aa18cca13098f47dd1ee2be2a62d3fb4370335cea5e9713f40d08b331525'
PACKAGER_SHA='1b4eadf8ce6d19baa3d765c016d17e09d8411505a2977e8b2723db971c5a91b4'
contract_path=Path('/home/qq/hepta-razr-7981e29f-unified034-r1/product035-r1/source-r2/product035_contract.py')
raw=contract_path.read_bytes()
if hashlib.sha256(raw).hexdigest()!=CONTRACT_SHA:raise RuntimeError('035 contract differs')
q=types.ModuleType('independent035_contract');q.__file__=str(contract_path)
exec(compile(raw,str(contract_path),'exec'),q.__dict__)
need=q.need
BUILD=q.TASK/'build-r2'
INSPECTOR=q.LAUNCH/'code-r2/LifecycleBytecodeAudit035.java'
INSPECTOR_SHA='6b63c422214d2b6914cd7f63a72c00a7edf0c947454a1236a241dcad0ccc9c83'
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
      'manifest-parent-tree':[tools['aapt2'],'dump','xmltree',f['signed_parent']['path'],'--file','AndroidManifest.xml'],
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

def inspect_methods(p,inputs,run,f,b):
 inputs.read({'path':str(INSPECTOR),'sha256':INSPECTOR_SHA})
 exports=[]
 for name in ('jdk.internal.org.objectweb.asm','jdk.internal.org.objectweb.asm.tree','jdk.internal.org.objectweb.asm.util'):
  exports+=['--add-exports','java.base/'+name+'=ALL-UNNAMED']
 out=run.root/'inspector-classes';out.mkdir();java=f['tools']['java']
 run.command('compile-semantic-inspector',[java,'-m','jdk.compiler/com.sun.tools.javac.Main',*exports,'-d',out,INSPECTOR])
 before=run.command('inspect-actual034',[java,*exports,'-cp',out,'LifecycleBytecodeAudit035',f['parent']['compiled_jar']['path'],'before'])
 after=run.command('inspect-actual035',[java,*exports,'-cp',out,'LifecycleBytecodeAudit035',b['compiled_jar']['path'],'after'])
 candidate=p.zip_items(inputs.read(b['compiled_jar'],32*1024*1024))
 audit=q.qualify_methods(before,after,f['classes'],candidate)
 need(inputs.read(b['functional_method_proof'])==p.encoded(audit),'RECORDED_METHOD_PROOF_EQUALS_FRESH_INSPECTION')
 audit.update(parent=q.ref(f['parent']['compiled_jar']),candidate=q.ref(b['compiled_jar']),inspector=q.ref(p.file_id(INSPECTOR)))
 return run.write('METHOD-DELTA.json',p.encoded(audit))

def artifacts(p,inputs,run,f,b,report):
 keys=('compiled_jar','production_dex','class_delta','class_abi_closure','dex_hia_closure','apk_payload_delta','manifest_source','json_abi_jar','json_abi_apk','parent034_proof','functional_method_proof','functional_host_regression')
 for key in keys:inputs.check(b[key])
 need(b['compiled_jar']['path']==str(BUILD/'hepta-035-classes.jar')and b['apk']['path']==str(BUILD/('hepta-local-'+q.VERSION_NAME+'-unsigned.apk')),'EXACT_035_ARTIFACT_LOCATIONS')
 classes=p.zip_items(inputs.read(b['compiled_jar'],32*1024*1024));old=f['classes']
 need(classes==f['candidate_classes']and b['compiled_jar']['sha256']==q.CANDIDATE_SHA,'EXACT_QUALIFIED_035_CLASSES')
 delta=p.parse(inputs.read(b['class_delta']))
 need(delta=={'schema':'hepta035.actual034-exact-class-delta.v1','changed_entries':7,'added_entries':4,'removed_entries':0,'unchanged_entries':2843,
  'changes':[{'name':n,'parent':p.pin(old[n]),'candidate':p.pin(classes[n])}for n in sorted(q.TARGETS)],
  'additions':[{'name':n,'candidate':p.pin(classes[n])}for n in sorted(q.ADDED)],
  'all_other_class_bytes_preserved':True,'original034_hia_preserved':True,'phone_qualified':False},'EXACT_CLASS_DELTA_RECEIPT')
 cg=p.parse(inputs.read(b['class_abi_closure']));dg=p.parse(inputs.read(b['dex_hia_closure']))
 need(cg['passed']is True and cg['exemptions']==[]and dg['passed']is True and dg['dex_accessor_closure']['pass']is True and dg['native_hia']['pass']is True,'ORIGINAL_ABI_ACCESSOR_DEX_HIA_GATES')
 for key in ('json_abi_jar','json_abi_apk'):
  gate=p.parse(inputs.read(b[key]));need(gate['passed']is True and gate['candidate']['passed']is True,'JSON_ABI_CANDIDATE')
  if key=='json_abi_apk':need(gate['apk']['passed']is True,'JSON_ABI_DEX')
 common={'reader':f['tc']['support']['builder016'],'closure':f['tc']['support']['synthetic_closure']}
 cp=p.parse(inputs.read(p.file_id(BUILD/'gates/class-plan.json')));ap=p.parse(inputs.read(p.file_id(BUILD/'gates/apk-plan.json')))
 need(cp=={**common,'kind':'classes','helper018':f['cfg']['legacy_builder018'],'parent_jar':f['parent']['compiled_jar'],'candidate_jar':p.file_id(Path(b['compiled_jar']['path']))},'ORIGINAL_CLASS_GATE_BINDS_ACTUAL_JARS')
 need(ap=={**common,'kind':'apk','apk':p.file_id(Path(b['apk']['path'])),'class_gate':p.file_id(Path(b['class_abi_closure']['path'])),'hia':f['tc']['support']['hia_checker']},'ORIGINAL_APK_GATE_BINDS_ACTUAL_APK')
 apk=p.zip_items(inputs.read(b['apk'],512*1024*1024));base=f['base']
 need(len(apk)==54 and set(apk)==set(base)and{n for n in base if apk[n]!=base[n]}==q.REPLACEMENTS,'EXACT_51_UNCHANGED_APK_PAYLOADS')
 need(apk['classes.dex']==inputs.read(b['production_dex'],32*1024*1024),'DEX_PAYLOAD_EQUALS_COMPILED_DEX')
 linked=p.zip_items(inputs.read(p.file_id(BUILD/'resources.apk'),32*1024*1024))
 need(apk['AndroidManifest.xml']==linked['AndroidManifest.xml']and all(n=='AndroidManifest.xml'or base.get(n)==v for n,v in linked.items()),'AAPT_ONLY_MANIFEST_CHANGED')
 need(inputs.read(b['manifest_source'])==f['manifest'],'ACTUAL_SOURCE_MANIFEST')
 pd=p.parse(inputs.read(b['apk_payload_delta']))
 need(pd=={'schema':'hepta035.actual034-apk-payload-delta.v1','parent_payload_entries':54,'candidate_payload_entries':54,
  'unchanged_entries':51,'added_entries':0,'removed_entries':0,'signature_metadata_regenerated_separately':f['signatures'],
  'changes':[{'name':n,'parent':p.pin(base[n]),'candidate':p.pin(apk[n])}for n in sorted(q.REPLACEMENTS)],
  'all_other_payload_bytes_identical':True},'EXACT_APK_DELTA_RECEIPT')
 identity=p.parse(apk['assets/hepta-build-identity.json']);restored=copy.deepcopy(identity)
 need(set(identity)==set(f['identity'])|{'parent034','incremental035'},'EXACT_BUILD_IDENTITY_KEYS')
 need(restored.pop('parent034')=={'build_result':f['parent_request']['build_result'],'signed_apk':f['signed_parent'],
  'compiled_jar':f['parent']['compiled_jar'],'identity_sha256':q.sha(base['assets/hepta-build-identity.json']),'qualified_parent_proof':b['parent034_proof']},'EXACT_PARENT034_IDENTITY')
 expected_increment={'scope':q.SCOPE,'functional_delivery':b['functional_delivery'],'class_delta':b['class_delta'],
  'method_qualification':b['functional_method_proof'],'compiled_jar':b['compiled_jar'],'strict_abi_and_accessor_closure':b['class_abi_closure'],
  'framework_window_exception':{'uid':1000,'package':'android','show_user':0,'display_id':0,'grants_input':False},
  'cleanup_extension':'same original expired task; HCSN in-process pre-native checked WM failure only',
  'foreign_nullable_activity_observation':{'child_process_is_null':True,'parent_process_is_separate':True,'task_and_child_remain_present':True,'proves_resource_absence':False,'grants_action_authority':False},
  'model_weights_and_native_payloads_unchanged':True,'original034_hia_class_bytes_preserved':True,
  'all_other_class_bytes_preserved':True,'original_deadlines_and_watchdogs_preserved':True,
  'source_restoration_claimed':False,'phone_qualified':False,'general_foundation_completion_claimed':False,'new_owner_or_action_authority':False}
 need(restored.pop('incremental035')==expected_increment,'EXACT_DECLARED_035_METADATA')
 changes={'version_code':q.VERSION,'version_name':q.VERSION_NAME,'source_mode':'actual034_framework_window_pre_native_hcsn_recovery_and_nullable_foreign_activity'}
 for key,value in changes.items():
  need(restored[key]==value,'EXACT_VERSION_METADATA');restored[key]=f['identity'][key]
 need(restored['build_configuration']=={**f['identity']['build_configuration'],'manifest_source_sha256':q.sha(f['manifest'])},'EXACT_BUILD_CONFIGURATION')
 restored['build_configuration']=copy.deepcopy(f['identity']['build_configuration'])
 sources={r['path']:dict(r)for r in f['identity']['source_inputs']}
 sources['AndroidManifest.xml']={'path':'AndroidManifest.xml','sha256':q.sha(f['manifest'])}
 for i,pin in enumerate(f['delivery']['sources']):
  name='incremental035/qualified-overlay/'+str(i)+'/'+Path(pin['path']).name;need(name not in sources,'NEW_SOURCE_COLLISION')
  sources[name]={'path':name,'sha256':pin['sha256']}
 need(restored['source_inputs']==[sources[k]for k in sorted(sources)],'EXACT_SOURCE_PROVENANCE')
 restored['source_inputs']=copy.deepcopy(f['identity']['source_inputs'])
 need(restored==f['identity']and apk['assets/hepta-build-identity.json']==p.encoded(identity),'ALL_OTHER_PARENT_IDENTITY_BYTES_CANONICAL')
 complete=p.parse(inputs.read(p.file_id(BUILD/'BUILD-COMPLETE.json')))
 need(complete['passed']is True and complete['schema']=='hepta035.functional-apk-complete.v1'
      and q.ref(complete['result'])==report['build_result']and complete['apk']==b['apk']
      and complete['signed']is False and complete['installed']is False and complete['phone_operations']==0,'BUILD_COMPLETION_LINKAGE')
 method=inspect_methods(p,inputs,run,f,b)
 parent_tree=run.command('actual-parent-manifest',[f['tools']['aapt2'],'dump','xmltree',f['signed_parent']['path'],'--file','AndroidManifest.xml'])
 candidate_tree=run.command('actual-candidate-manifest',[f['tools']['aapt2'],'dump','xmltree',b['apk']['path'],'--file','AndroidManifest.xml'])
 need(q.normalize_manifest_tree(parent_tree)==q.normalize_manifest_tree(candidate_tree),'FRESH_MANIFEST_VERSION_ONLY')
 need(inputs.read(b['parent034_proof'])==p.encoded(f['parent_proof']),'FRESH_PARENT034_QUALIFICATION')
 report.update(passed=True,candidate_apk=q.ref(b['apk']),candidate_jar=q.ref(b['compiled_jar']),method_delta=q.ref(p.file_id(method)),
  parent034_signature_qualification_revalidated=True,actual_method_inspection_executed_here=True,
  unchanged_existing_methods=188,modified_existing_methods=11,added_methods=30,added_methods_existing_classes=7,new_class_method_count=23,
  removed_private_static_migrated_signatures=4,public_or_protected_methods_removed=0,
  changed_class_entries=7,added_class_entries=4,unchanged_class_entries=2843,candidate_class_count=2854,
  unchanged_apk_payloads=51,candidate_apk_payload_count=54,strict_abi_or_accessor_exemptions=0,
  payload_manifest={n:p.pin(v)for n,v in sorted(apk.items())},build_identity_pin=p.pin(apk['assets/hepta-build-identity.json']),
  main_original_methods_preserved=True,prepared_input_overlays_preserved=True,prepared_input_overlay_count=8,
  native_and_model_payloads_unchanged=True,original034_hia_class_bytes_preserved=True,
  original_deadlines_and_watchdogs_preserved=True,compiled_manifest_only_version_changed=True,
  minimum_android_api=31,target_android_api=35,source_restoration_claimed=False,
  business_phone_qualified=False,general_foundation_completion_claimed=False,new_model_capability_claimed=False,
  private_key_or_credential_files_read=False,all_inputs_unchanged=True)

def main():
 ap=argparse.ArgumentParser(description=__doc__);ap.add_argument('--build-sha256',required=True);ap.add_argument('--out',required=True,type=Path);a=ap.parse_args()
 need(sys.flags.isolated==1 and sys.dont_write_bytecode and not sys.flags.optimize,'ISOLATED_PYTHON_REQUIRED')
 need(a.out==q.TASK/'verify-r2','FIXED_FRESH_035_VERIFIER_OUTPUT')
 p=q.load(q.BUILDER027,q.BUILDER027_SHA,'original027_verification_support');inputs=p.Inputs();run=None
 report={'schema':'hepta035.actual034-independent-verification.v1','passed':False,'version_code':q.VERSION,'version_name':q.VERSION_NAME,
  'package_scope':q.SCOPE,'phone_operations':0,'signed':False,'installed':False,'source_restoration_claimed':False,
  'business_phone_qualified':False,'general_foundation_completion_claimed':False}
 try:
  inputs.check(p.file_id(Path(__file__).resolve()))
  pin=q.ref(p.file_id(BUILD/'BUILD-RESULT.json'));need(pin['sha256']==a.build_sha256,'REVIEWED_BUILD_RESULT_PIN')
  b=p.parse(inputs.read(pin));report['build_result']=pin
  need(b['schema']=='hepta035.actual034-functional-successor-build.v1'and b['passed']is True
       and b['version_code']==q.VERSION and b['version_name']==q.VERSION_NAME and b['package_scope']==q.SCOPE
       and b['unsigned_apk_built']is True and b['signed']is False and b['installed']is False and b['phone_operations']==0,'SUCCESSFUL_UNSIGNED035_BUILD')
  need(b['builder']['path']==str(q.TASK/'source-r2/package035.py')and b['builder']['sha256']==PACKAGER_SHA
       and b['input_contract']['sha256']==CONTRACT_SHA,'ACTUAL_BUILD_SOURCE_PINS')
  for key in ('source_restoration_claimed','business_phone_qualified','general_foundation_completion_claimed','new_model_capability_claimed'):need(b[key]is False,'HOST_SCOPE_'+key)
  for row in b['observed_inputs']:inputs.check(row)
  f=q.preflight(p,inputs)
  need(inputs.read(b['functional_delivery'])==p.encoded(f['delivery']),'EXACT_COMBINED_DELIVERY')
  need(q.ref(b['functional_host_regression'])==q.ref(p.file_id(q.COMPOSITION)),'EXACT_COMBINED_HOST_REGRESSION')
  streams=check_commands(p,inputs,f,b)
  need(q.normalize_manifest_tree(streams['manifest-parent-tree'])==q.normalize_manifest_tree(streams['manifest-candidate-tree']),'RECORDED_MANIFEST_VERSION_ONLY')
  protected={Path(row['resolved_path'])for row in inputs.observed.values()};protected.update((BUILD,q.REC,q.LAUNCH))
  run=p.Run(a.out,protected)
  report.update(verifier=q.ref(p.file_id(Path(__file__).resolve())),input_contract=q.ref(p.file_id(contract_path)),
   delivery=q.ref(b['functional_delivery']),functional_host_regression=q.ref(b['functional_host_regression']))
  artifacts(p,inputs,run,f,b,report);inputs.recheck()
 except Exception as e:report.update(passed=False,error_type=type(e).__name__,error=str(e))
 if run:
  report['commands']=run.commands;report['observed_inputs']=list(inputs.observed.values())
  dest=run.write('VERIFICATION.json',p.encoded(report))
  if report['passed']:run.write('VERIFICATION-COMPLETE.json',p.encoded({'schema':'hepta035.independent-verification-complete.v1','passed':True,
   'report':p.file_id(dest),'candidate_apk':report['candidate_apk'],'phone_operations':0}))
 print(json.dumps({k:report.get(k)for k in ('passed','candidate_apk','method_delta','error','phone_operations')}))
 return 0 if report['passed']else 1
if __name__=='__main__':raise SystemExit(main())
