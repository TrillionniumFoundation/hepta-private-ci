"""Read-only proof of the fixed reviewed032 APK. No phone, command, key or credential reads."""
import hashlib,json,sys,types
from pathlib import Path
ROOT=Path('/home/qq/hepta-razr-daf91a-20261231/release022')
TASK=ROOT/'product032-readonly-lifecycle-r1';RELEASE=ROOT/'release568766032-r1'
SCOPE='FUNCTIONAL_EXPLICIT_READONLY_CUSTODY_AND_ERROR_EVIDENCE'
EXPECTED=json.loads("{\"build_result\":{\"bytes\":219125,\"path\":\"/home/qq/hepta-razr-daf91a-20261231/release022/product032-readonly-lifecycle-r1/build-r1/BUILD-RESULT.json\",\"sha256\":\"96a5faec3b08391f974b9a28857e6404b9963b0da70007da6b1d1ed13dfd0350\"},\"sign_result\":{\"bytes\":4178,\"path\":\"/home/qq/hepta-razr-daf91a-20261231/release022/release568766032-r1/sign-r1/RESULT.json\",\"sha256\":\"325629b120aad81592f81e387b901980736344820bf144d2fcee8a575f2453cc\"},\"signing_input\":{\"bytes\":10009,\"path\":\"/home/qq/hepta-razr-daf91a-20261231/release022/release568766032-r1/SIGNING-INPUT.json\",\"sha256\":\"35767c1cc234efaedb05a0397f587c41b2f7d3fc76eb19b2fd0f84d75e2bf07d\"},\"signed_apk\":{\"bytes\":110232224,\"path\":\"/home/qq/hepta-razr-daf91a-20261231/release022/release568766032-r1/sign-r1/hepta-local-0.568766032.0-hcsn-local-bg.apk\",\"sha256\":\"7b12bdeb85afb65175d817ae82ad7d62e8986b5562f7be5f2f943a2102721905\"}}")
VERIFICATION=json.loads("{\"bytes\":229700,\"path\":\"/home/qq/hepta-razr-daf91a-20261231/release022/product032-readonly-lifecycle-r1/verify-r1/VERIFICATION.json\",\"sha256\":\"9ed8f255d38b0014215c48badb392e6f14d16b3ce9fc21d89f454f441c321be4\"}")
SOURCES={
 'contract':(TASK/'source-r1/product032_contract.py','f19a00a65a20d968c0fd613918da376d72042560cdff745b3ff0a035ccf8960c'),
 'packager':(TASK/'source-r1/package032.py','2ca28c12f629aa325a0086c1b2dd06927e83a428f8ac6e5612101de0a70c89d6'),
 'verifier':(TASK/'source-verifier-r1/verify_package032.py','0facc77ab1636217d64db7d11b9cdb0ad3dd87edbe1e35f307b8c2e83802115c'),
 'signer':(TASK/'source-signing-r1/sign_hcsn_candidate032.py','23a511498fcb1671a674975364da9a5b4b0eb041a9e7ab10808f0fb6d93ed3d4')}
def need(ok,why):
 if not ok:raise RuntimeError('Functional032 successor: '+why)
def sha(raw):return hashlib.sha256(raw).hexdigest()
def fingerprint(row):
 need(type(row)is dict and type(row.get('path'))is str and type(row.get('bytes'))is int and row['bytes']>=0
  and type(row.get('sha256'))is str and len(row['sha256'])==64 and all(c in'0123456789abcdef'for c in row['sha256']),'complete file ref')
 return{k:row[k]for k in('path','bytes','sha256')}
def load_source(name):
 path,digest=SOURCES[name];raw=path.read_bytes()
 need(path.resolve(strict=True)==path and sha(raw)==digest,'source differs '+name)
 value=types.ModuleType('actual032_readonly_'+name);value.__file__=str(path)
 exec(compile(raw,str(path),'exec'),value.__dict__);need(path.read_bytes()==raw,'source changed')
 return value
def verify_actual032(request):
 need(not sys.flags.optimize,'original assertions enabled')
 need(type(request)is dict and set(request)==set(EXPECTED),'exact four successor refs')
 for name,pin in EXPECTED.items():need(fingerprint(request[name])==pin,'unexpected actual ref '+name)
 q=load_source('contract');v=load_source('verifier')
 p=q.load_module(q.BUILDER027,q.BUILDER027_SHA,'unchanged_original027_support')
 inputs=p.Inputs();sources={}
 for name,(path,digest)in SOURCES.items():
  pin=p.file_id(path);need(pin['sha256']==digest,'source identity differs');inputs.check(pin);sources[name]=fingerprint(pin)
 gate_ref=fingerprint(p.file_id(Path(__file__).resolve()));inputs.check(gate_ref)
 raw={name:inputs.read(pin,512*1024*1024)for name,pin in EXPECTED.items()}
 b=p.parse(raw['build_result']);s=p.parse(raw['sign_result']);cfg=p.parse(raw['signing_input'])
 qualification=p.parse(inputs.read(VERIFICATION));actual=dict(EXPECTED);actual['functional_verification']=VERIFICATION
 need(b['schema']=='hepta.032.functional-readonly-lifecycle-build.v1'and b['passed']is True
  and b['version_code']==q.VERSION==568766032 and b['version_name']==q.VERSION_NAME
  and b['package_scope']==SCOPE and b['unsigned_apk_built']is True and b['signed']is False and b['installed']is False
  and b['phone_operations']==0 and b['business_phone_qualified']is False and b['source_restoration_claimed']is False,'qualified HOST build')
 for pin in b['observed_inputs']:inputs.check(pin)
 for pin in qualification['observed_inputs']:inputs.check(pin)
 f=q.preflight(p,inputs);streams=v.check_commands(p,inputs,f,b)
 need(inputs.read(b['functional_delivery'])==p.encoded(f['delivery']),'combined donor linkage')
 keys=('compiled_jar','production_dex','class_delta','class_abi_closure','dex_hia_closure','json_abi_jar','json_abi_apk','apk_payload_delta','manifest_source','parent031_proof','functional_delivery','functional_method_proof','functional_host_regression')
 for key in keys:inputs.check(b[key]);actual[key]=fingerprint(b[key])
 need(fingerprint(b['builder'])==sources['packager']and fingerprint(b['input_contract'])==sources['contract'],'builder/source identity')
 need(qualification['schema']=='hepta.032.readonly-lifecycle-independent-verification.v1'and qualification['passed']is True
  and qualification['build_result']==EXPECTED['build_result']and qualification['package_scope']==SCOPE
  and qualification['candidate_apk']==fingerprint(b['apk'])and qualification['candidate_jar']==fingerprint(b['compiled_jar'])
  and qualification['verifier']==sources['verifier'],'independent verification linkage')
 required={'version_code':568766032,'phone_operations':0,'prepared_input_overlay_count':8,'strict_abi_or_accessor_exemptions':0,
  'unchanged_existing_methods':367,'modified_existing_methods':11,'added_methods':28,'changed_class_entries':6,'added_class_entries':9,
  'unchanged_class_entries':2824,'new_class_method_count':65,'unchanged_apk_payloads':51}
 for key,want in required.items():need(type(qualification.get(key))is type(want)and qualification[key]==want,'method/payload cohort '+key)
 for key in('main028_class_preserved','prepared_input_overlays_preserved','native_and_model_payloads_unchanged',
  'compiled_manifest_only_version_changed','original_build_gate_evidence_revalidated','actual_method_inspection_executed_here',
  'all_inputs_unchanged','old029_async_scope_preserved','original_deadlines_and_watchdogs_preserved'):
  need(qualification[key]is True,'preservation '+key)
 classes=p.zip_items(inputs.read(b['compiled_jar'],32*1024*1024));old=f['classes']
 need(set(classes)==set(old)|q.ADDED and{n for n in old if old[n]!=classes[n]}==q.TARGETS
  and all(classes[n]==f['donor'][n]and q.sha(classes[n])==q.CLASS_PINS[n]for n in q.TARGETS|q.ADDED),'exact six changed/nine new production entries')
 need(classes[q.MAIN]==old[q.MAIN]and q.sha(classes[q.MAIN])==q.MAIN_SHA,'Main028 retained')
 method=p.parse(inputs.read(qualification['method_delta']));actual['method_delta']=fingerprint(qualification['method_delta'])
 need(method['passed']is True and method['modified_existing_methods']==11 and method['unchanged_existing_methods']==367
  and method['added_methods_in_existing_classes']==28 and method['new_class_count']==9 and method['new_class_method_count']==65
  and method['removed_methods']==0 and method['old030_monitor_completion_preserved']is True and method['old031_current_history_preserved']is True,'exact semantic proof')
 command_names=['compile-semantic-inspector','inspect-actual031','inspect-actual032','actual-parent-manifest','actual-candidate-manifest']
 need([c['name']for c in qualification['commands']]==command_names,'independent command cohort')
 command_streams={}
 for c in qualification['commands']:
  need(c['returncode']==0 and c['timed_out']is False,'independent command result')
  for key in('stdout','stderr'):
   data=inputs.read(c[key],16*1024*1024)
   if key=='stdout':command_streams[c['name']]=data
 before=v.methods(command_streams['inspect-actual031']);after_all=v.methods(command_streams['inspect-actual032'])
 old_classes={n[:-6]for n in q.TARGETS};new_classes={n[:-6]for n in q.ADDED}
 need({k[0]for k in before}==old_classes and{k[0]for k in after_all}==old_classes|new_classes,'actual semantic class inventory')
 after={k:x for k,x in after_all.items()if k[0]in old_classes}
 need(not set(before)-set(after)and{k for k,x in before.items()if after[k]!=x}=={(c,m)for c,ms in q.EXPECTED_METHODS.items()for m in ms},'eleven old-method deltas')
 need(sum(after[k]==x for k,x in before.items())==367 and len(set(after)-set(before))==28,'old-method preservation')
 for trees in((streams['manifest-parent-tree'],streams['manifest-candidate-tree']),(command_streams['actual-parent-manifest'],command_streams['actual-candidate-manifest'])):
  need(q.normalize_manifest_tree(trees[0])==q.normalize_manifest_tree(trees[1]),'compiled manifest version-only delta')
 cg=p.parse(inputs.read(b['class_abi_closure']));dg=p.parse(inputs.read(b['dex_hia_closure']))
 need(cg['passed']is True and cg['exemptions']==[]and dg['passed']is True and dg['dex_accessor_closure']['pass']is True and dg['native_hia']['pass']is True,'original strict gates')
 for key in('json_abi_jar','json_abi_apk'):
  check=p.parse(inputs.read(b[key]));need(check['passed']is True and check['candidate']['passed']is True,'JSON ABI')
  if key=='json_abi_apk':need(check['apk']['passed']is True,'DEX JSON ABI')
 unsigned=p.zip_items(inputs.read(b['apk'],512*1024*1024))
 need(len(unsigned)==54 and set(unsigned)==set(f['base'])and{n for n in unsigned if unsigned[n]!=f['base'][n]}==q.REPLACEMENTS,'51 unchanged APK payloads')
 need(unsigned['classes.dex']==inputs.read(b['production_dex'],32*1024*1024),'compiled DEX linkage')
 identity_raw=unsigned['assets/hepta-build-identity.json'];identity=p.parse(identity_raw)
 need(p.pin(identity_raw)==qualification['build_identity_pin']and identity['version_code']==q.VERSION
  and identity['incremental032']['scope']==SCOPE and identity['incremental032']['qualification_refs']==f['delivery']['refs'],'exact build identity')
 need(cfg['schema']=='hepta.hcsn032.functional-android-signing-input.v1'and cfg['version_code']==q.VERSION
  and cfg['version_name']==q.VERSION_NAME and cfg['application_id']=='org.trillionnium.hepta.local'
  and cfg['certificate_sha256']==q.CERT and cfg['qualification_ready']is True and cfg['package_scope']==SCOPE
  and cfg['unsigned_apk']==fingerprint(b['apk'])and cfg['evidence']['functional_verification']==VERIFICATION,'signing input linkage')
 for pin in cfg['evidence'].values():inputs.check(pin)
 for pin in cfg['tools'].values():inputs.check(pin)
 need(cfg['evidence']['signer_source']==sources['signer'],'signer source linkage')
 sources['preparer']=fingerprint(cfg['evidence']['signing_preparer'])
 need(s['schema']=='hepta.hcsn032.functional-signed-apk.v1'and s['passed']is True and s['signed']is True
  and s['signer_invocations']==1 and s['automatic_retry']is False and s['phone_operations']==0
  and s['credential_values_exported']is False and s['source_recipe_executed']is False
  and s['original_payload_unchanged']is True and s['no_internet_permission']is True and s['business_phone_qualified']is False
  and s['certificate_sha256']==q.CERT and s['input_sha256']==EXPECTED['signing_input']['sha256']
  and s['package_scope']==SCOPE and s['functional_verification']==VERIFICATION and s['actual_signed_apk']==EXPECTED['signed_apk'],'single same-certificate signature')
 labels=['unsigned-alignment','unsigned-badging','unsigned-permissions','key-certificate','sign-once','signed-certificate','signed-alignment']
 need([r['label']for r in s['commands']]==labels and all(r['returncode']==0 and r['network_disabled']is True and r['credential_values_exported']is False for r in s['commands']),'signature command cohort')
 signed=p.zip_items(raw['signed_apk']);meta=sorted(n for n in signed if q.signature_member(n))
 need(meta and{n:x for n,x in signed.items()if not q.signature_member(n)}==unsigned,'signed payload equality')
 pm=fingerprint(cfg['payload_manifest']);payload={n:p.pin(x)for n,x in unsigned.items()}
 need(pm['path']==str(RELEASE/'APK-PAYLOAD.json')and p.parse(inputs.read(pm))==payload==qualification['payload_manifest'],'payload manifest equality')
 for name,file in [('build_complete',TASK/'build-r1/BUILD-COMPLETE.json'),('verification_complete',TASK/'verify-r1/VERIFICATION-COMPLETE.json')]:
  actual[name]=fingerprint(p.file_id(file));record=p.parse(inputs.read(actual[name]));need(record['passed']is True,'completion required')
  if name=='build_complete':need(fingerprint(record['result'])==EXPECTED['build_result']and fingerprint(record['apk'])==fingerprint(b['apk']),'build completion linkage')
  else:need(fingerprint(record['report'])==VERIFICATION and record['candidate_apk']==fingerprint(b['apk']),'verification completion linkage')
 cmd=s['commands'][labels.index('signed-certificate')];inputs.recheck()
 return{'schema':'hepta.functional032.readonly-successor-proof.v1','passed':True,
  'product':{'package':'org.trillionnium.hepta.local','version_code':q.VERSION,'version_name':q.VERSION_NAME,'apk':p.pin(raw['signed_apk'])},
  'actual_refs':actual,'unsigned_apk_ref':fingerprint(b['apk']),'build_identity_pin':{'entry':'assets/hepta-build-identity.json',**p.pin(identity_raw)},
  'payload_manifest_pin':pm,'signature_metadata_entries':meta,
  'signature_verification':{'evidence_source':'actual_passed_functional032_signer_signed-certificate_command','new_verification_invocation':False,
   'sign_result_ref':EXPECTED['sign_result'],'tool':fingerprint(cfg['tools']['apksigner']),'java':fingerprint(cfg['tools']['java']),
   'stdout':{'bytes':cmd['stdout_bytes'],'sha256':cmd['stdout_sha256']},'stderr':{'bytes':cmd['stderr_bytes'],'sha256':cmd['stderr_sha256']},
   'exit_code':0,'timed_out':False,'certificate_sha256':q.CERT,'apk_sha256':EXPECTED['signed_apk']['sha256']},
  'functional_scope':{'scope':SCOPE,'changed_classes':sorted(q.TARGETS),'changed_class_entries':6,'added_classes':sorted(q.ADDED),'added_class_entries':9,
   'removed_class_entries':0,'unchanged_class_entries':2824,'modified_existing_methods':11,'added_methods':28,'unchanged_existing_methods':367,
   'new_class_method_count':65,'main028_class_preserved':True,'main028_sha256':q.MAIN_SHA,
   'prepared_input_overlays_preserved':True,'prepared_input_overlay_count':8,'strict_abi_or_accessor_exemptions':0,
   'changed_payload_entries':sorted(q.REPLACEMENTS),'unchanged_payload_entries':51,'added_payload_entries':0,'removed_payload_entries':0,
   'signed_unsigned_payloads_equal':True,'compiled_manifest_only_version_changed':True,'model_weights_and_native_payloads_unchanged':True,
   'old029_async_scope_preserved':True,'old030_monitor_completion_preserved':True,'old031_current_history_preserved':True,
   'original_deadlines_and_watchdogs_preserved':True,'old_phone_owner_resolved':False,'business_phone_qualified':False,
   'phone_qualification_inherited_as_new_pass':False,'new_model_or_HIA_capability_claimed':False},
  'source_refs':sources,'verification_source':gate_ref,'phone_operations':0,'controller_created':False,'new_signer_invocations':0,
  'new_semantic_inspector_invocations':0,'private_key_or_credential_files_read':False,'current_phone_idle_verified':False,
  'installer_original_live_idle_guards_required':True,'instrumentation_unknown_cleanup_latch_must_be_absent_before_phone_mutation':True,
  'all_observed_inputs_unchanged':True}
