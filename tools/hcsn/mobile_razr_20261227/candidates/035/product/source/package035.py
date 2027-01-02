#!/usr/bin/env python3
"""Build an unsigned035 from the verified actual034 plus exact qualified class overlays."""
import argparse,copy,hashlib,json,sys,types,zipfile
from pathlib import Path
CONTRACT_SHA='6394aa18cca13098f47dd1ee2be2a62d3fb4370335cea5e9713f40d08b331525'
contract_path=Path(__file__).resolve().with_name('product035_contract.py')
raw=contract_path.read_bytes()
if hashlib.sha256(raw).hexdigest()!=CONTRACT_SHA:raise RuntimeError('035 contract source differs')
q=types.ModuleType('product035_inputs');q.__file__=str(contract_path)
exec(compile(raw,str(contract_path),'exec'),q.__dict__)
need=q.need
def build(p,inputs,run,f,report):
 parent,tc,tools=f['parent'],f['tc'],f['tools']
 classes,candidate,base=f['classes'],f['candidate_classes'],f['base']
 jar=run.write('hepta-035-classes.jar',inputs.read(f['candidate_jar'],32*1024*1024))
 need(p.zip_items(jar.read_bytes())==candidate,'EXACT_COMPOSED_CLASS_BYTES')
 delta={'schema':'hepta035.actual034-exact-class-delta.v1','changed_entries':7,'added_entries':4,'removed_entries':0,'unchanged_entries':2843,
  'changes':[{'name':n,'parent':p.pin(classes[n]),'candidate':p.pin(candidate[n])}for n in sorted(q.TARGETS)],
  'additions':[{'name':n,'candidate':p.pin(candidate[n])}for n in sorted(q.ADDED)],
  'all_other_class_bytes_preserved':True,'original034_hia_preserved':True,'phone_qualified':False}
 delta_path=run.write('CLASS-DELTA.json',p.encoded(delta))
 method_path=run.write('METHOD-QUALIFICATION.json',p.encoded(f['method_qualification']))
 common={'reader':tc['support']['builder016'],'closure':tc['support']['synthetic_closure']}
 plan={**common,'kind':'classes','helper018':f['cfg']['legacy_builder018'],'parent_jar':parent['compiled_jar'],'candidate_jar':p.file_id(jar)}
 plan_path=run.write('gates/class-plan.json',p.encoded(plan));class_gate=run.root/'CLASS-ABI-CLOSURE.json'
 run.command('original-class-gates',[sys.executable,'-I','-B',q.BUILDER027,'gate','--plan',plan_path,'--out',class_gate])
 cg=p.parse(class_gate.read_bytes());need(cg['passed']is True and cg['exemptions']==[],'ORIGINAL_STRICT_CLASS_GATES')
 def json_gate(apk=None):
  label='json-abi-apk'if apk else'json-abi-jar';dest=run.root/(label.upper()+'.json')
  argv=[sys.executable,'-I','-B',tc['support']['json_abi_scanner']['path'],'--android-jar',tools['android_jar'],'--android-sha',tc['pins']['android_jar']['sha256'],
   '--jar',jar,'--jar-sha',p.file_id(jar)['sha256'],'--baseline',parent['compiled_jar']['path'],'--baseline-sha',parent['compiled_jar']['sha256'],'--report',dest,'--compact']
  if apk:argv+=['--apk',apk,'--apk-sha',p.file_id(apk)['sha256']]
  run.command(label,argv);v=p.parse(dest.read_bytes())
  need(v['passed']is True and v['candidate']['passed']is True and(apk is None or v['apk']['passed']is True),'ORIGINAL_JSON_ABI_GATE')
  return p.file_id(dest)
 report['json_abi_jar']=json_gate()
 dex_dir=run.root/'dex';dex_dir.mkdir()
 argv=[tools['java'],'-Xmx768m','-cp',tools['d8_jar'],'com.android.tools.r8.D8','--release','--min-api','31','--lib',tools['android_jar'],'--output',dex_dir]
 for pin in tc['dependencies']:
  if Path(pin['path']).name!='json-20240313.jar':argv+=['--classpath',inputs.check(pin)]
 run.command('d8',[*argv,jar]);need(sorted(x.name for x in dex_dir.glob('*.dex'))==['classes.dex'],'ORIGINAL_DEX_PARTITION')
 dex=(dex_dir/'classes.dex').read_bytes()
 manifest_path=run.write('AndroidManifest.xml',f['manifest']);resources=run.root/'resources.apk'
 run.command('aapt-link',[tools['aapt2'],'link','-I',tools['android_jar'],'--manifest',manifest_path,'-o',resources,'--debug-mode',tools['base_resources']])
 linked=p.zip_items(resources.read_bytes())
 need('AndroidManifest.xml'in linked and all(n=='AndroidManifest.xml'or base.get(n)==b for n,b in linked.items()),'RESOURCE_CHANGE_OUTSIDE_MANIFEST')
 identity=copy.deepcopy(f['identity'])
 identity.update(version_code=q.VERSION,version_name=q.VERSION_NAME,source_mode='actual034_framework_window_pre_native_hcsn_recovery_and_nullable_foreign_activity')
 identity['build_configuration']={**identity['build_configuration'],'manifest_source_sha256':q.sha(f['manifest'])}
 identity['parent034']={'build_result':f['parent_request']['build_result'],'signed_apk':f['signed_parent'],'compiled_jar':parent['compiled_jar'],
  'identity_sha256':q.sha(base['assets/hepta-build-identity.json']),'qualified_parent_proof':report['parent034_proof']}
 identity['incremental035']={'scope':q.SCOPE,'functional_delivery':report['functional_delivery'],'class_delta':p.file_id(delta_path),
  'method_qualification':p.file_id(method_path),'compiled_jar':p.file_id(jar),'strict_abi_and_accessor_closure':p.file_id(class_gate),
  'framework_window_exception':{'uid':1000,'package':'android','show_user':0,'display_id':0,'grants_input':False},
  'cleanup_extension':'same original expired task; HCSN in-process pre-native checked WM failure only',
  'foreign_nullable_activity_observation':{'child_process_is_null':True,'parent_process_is_separate':True,'task_and_child_remain_present':True,'proves_resource_absence':False,'grants_action_authority':False},
  'model_weights_and_native_payloads_unchanged':True,'original034_hia_class_bytes_preserved':True,
  'all_other_class_bytes_preserved':True,'original_deadlines_and_watchdogs_preserved':True,
  'source_restoration_claimed':False,'phone_qualified':False,'general_foundation_completion_claimed':False,'new_owner_or_action_authority':False}
 sources={r['path']:dict(r)for r in identity['source_inputs']}
 sources['AndroidManifest.xml']={'path':'AndroidManifest.xml','sha256':q.sha(f['manifest'])}
 for i,pin in enumerate(f['delivery']['sources']):
  name='incremental035/qualified-overlay/'+str(i)+'/'+Path(pin['path']).name;need(name not in sources,'SOURCE_PROVENANCE_COLLISION')
  sources[name]={'path':name,'sha256':pin['sha256']}
 identity['source_inputs']=[sources[k]for k in sorted(sources)];identity_raw=p.encoded(identity)
 payload={**base,'AndroidManifest.xml':linked['AndroidManifest.xml'],'classes.dex':dex,'assets/hepta-build-identity.json':identity_raw}
 changed={n for n in base if base[n]!=payload[n]}
 need(changed==q.REPLACEMENTS and set(payload)==set(base),'EXACT_THREE_APK_PAYLOAD_CHANGES')
 pd={'schema':'hepta035.actual034-apk-payload-delta.v1','parent_payload_entries':len(base),'candidate_payload_entries':len(payload),
  'unchanged_entries':51,'added_entries':0,'removed_entries':0,'signature_metadata_regenerated_separately':f['signatures'],
  'changes':[{'name':n,'parent':p.pin(base[n]),'candidate':p.pin(payload[n])}for n in sorted(changed)],'all_other_payload_bytes_identical':True}
 payload_delta=run.write('APK-PAYLOAD-DELTA.json',p.encoded(pd));run.write('BUILD-IDENTITY.json',identity_raw)
 with zipfile.ZipFile(f['signed_parent']['path'])as z:stored={x.filename for x in z.infolist()if x.compress_type==zipfile.ZIP_STORED}
 unaligned=run.root/'unaligned-unsigned.apk'
 with zipfile.ZipFile(unaligned,'x')as z:
  for n,b in sorted(payload.items()):
   info=zipfile.ZipInfo(n,(1980,1,1,0,0,0));info.compress_type=zipfile.ZIP_STORED if n in stored else zipfile.ZIP_DEFLATED
   info.external_attr=0o644<<16;z.writestr(info,b)
 unsigned=run.root/('hepta-local-'+q.VERSION_NAME+'-unsigned.apk')
 run.command('zipalign',[tools['zipalign'],'-p','-f','4',unaligned,unsigned])
 run.command('alignment',[tools['zipalign'],'-c','-p','4',unsigned])
 need(p.zip_items(unsigned.read_bytes())==payload,'ALIGNED_PAYLOAD_EXACT_READBACK')
 badge=run.command('badging',[tools['aapt2'],'dump','badging',unsigned]).decode()
 need("versionCode='568766035'"in badge and "versionName='"+q.VERSION_NAME+"'"in badge,'ACTUAL_APK_VERSION')
 need("sdkVersion:'31'"in badge and "targetSdkVersion:'35'"in badge and'android.permission.INTERNET'not in badge,'UNCHANGED_API_AND_PERMISSION_BOUNDARY')
 before=run.command('manifest-parent-tree',[tools['aapt2'],'dump','xmltree',f['signed_parent']['path'],'--file','AndroidManifest.xml'])
 after=run.command('manifest-candidate-tree',[tools['aapt2'],'dump','xmltree',unsigned,'--file','AndroidManifest.xml'])
 need(q.normalize_manifest_tree(before)==q.normalize_manifest_tree(after),'COMPILED_MANIFEST_ONLY_TWO_VERSIONS')
 report['json_abi_apk']=json_gate(unsigned)
 plan={**common,'kind':'apk','apk':p.file_id(unsigned),'class_gate':p.file_id(class_gate),'hia':tc['support']['hia_checker']}
 plan_path=run.write('gates/apk-plan.json',p.encoded(plan));apk_gate=run.root/'DEX-HIA-CLOSURE.json'
 run.command('original-apk-gates',[sys.executable,'-I','-B',q.BUILDER027,'gate','--plan',plan_path,'--out',apk_gate])
 ag=p.parse(apk_gate.read_bytes());need(ag['passed']is True,'ORIGINAL_DEX_HIA_GATES')
 inputs.recheck()
 report.update(passed=True,unsigned_apk_built=True,apk={**p.file_id(unsigned),'signed':False},compiled_jar=p.file_id(jar),
  production_dex=p.file_id(dex_dir/'classes.dex'),class_delta=p.file_id(delta_path),class_abi_closure=p.file_id(class_gate),
  dex_hia_closure=p.file_id(apk_gate),apk_payload_delta=p.file_id(payload_delta),manifest_source=p.file_id(manifest_path),
  functional_method_proof=p.file_id(method_path),functional_host_regression=p.file_id(q.COMPOSITION),
  original_inputs_unchanged=True,main_original_methods_preserved=True,prepared_input_overlays_preserved=True,prepared_input_overlay_count=8,
  existing_method_changes_allowlisted=True,native_and_model_payloads_unchanged=True,original034_hia_class_bytes_preserved=True,
  original_deadlines_and_watchdogs_preserved=True,original_payloads_unchanged_except_three_declared_entries=True,
  strict_abi_or_accessor_exemptions=0,compiled_manifest_only_version_changed=True,minimum_android_api=31,target_android_api=35,
  source_restoration_claimed=False,actual_candidate_class_count=len(candidate),actual_apk_entry_count=len(payload))
def main():
 ap=argparse.ArgumentParser(description=__doc__);ap.add_argument('--out',required=True,type=Path);a=ap.parse_args()
 need(sys.flags.isolated==1 and sys.dont_write_bytecode and not sys.flags.optimize,'PYTHON_ISOLATED_NO_BYTECODE')
 need(a.out==q.TASK/'build-r2','FIXED_FRESH_035_OUTPUT')
 p=q.load(q.BUILDER027,q.BUILDER027_SHA,'original027_packaging_support');inputs=p.Inputs();run=None
 report={'schema':'hepta035.actual034-functional-successor-build.v1','passed':False,'version_code':q.VERSION,'version_name':q.VERSION_NAME,
  'signed':False,'installed':False,'phone_operations':0,'package_scope':q.SCOPE,'business_phone_qualified':False,
  'new_model_capability_claimed':False,'source_restoration_claimed':False,'general_foundation_completion_claimed':False}
 try:
  inputs.check(p.file_id(Path(__file__).resolve()));f=q.preflight(p,inputs)
  protected={Path(row['resolved_path'])for row in inputs.observed.values()};protected.update((q.ROOT/'build-r1',q.REC,q.LAUNCH,f['tools']['java'].parent.parent))
  run=p.Run(a.out,protected)
  proof=run.write('PARENT034-PROOF.json',p.encoded(f['parent_proof']))
  delivery=run.write('FUNCTIONAL-DELIVERY.json',p.encoded(f['delivery']))
  report.update(builder=p.file_id(Path(__file__).resolve()),input_contract=p.file_id(contract_path),
   parent034_build=f['parent_request']['build_result'],parent034_signed_apk=f['signed_parent'],parent034_proof=p.file_id(proof),
   functional_delivery=p.file_id(delivery))
  build(p,inputs,run,f,report)
 except Exception as e:report.update(error_type=type(e).__name__,error=str(e))
 if run:
  report['commands']=run.commands;report['observed_inputs']=list(inputs.observed.values())
  result=run.write('BUILD-RESULT.json',p.encoded(report))
  if report['passed']:run.write('BUILD-COMPLETE.json',p.encoded({'schema':'hepta035.functional-apk-complete.v1','passed':True,
   'result':p.file_id(result),'apk':report['apk'],'installed':False,'signed':False,'phone_operations':0}))
 print(json.dumps({k:report.get(k)for k in ('passed','version_code','apk','error','signed','phone_operations')}))
 return 0 if report['passed']else 1
if __name__=='__main__':raise SystemExit(main())
