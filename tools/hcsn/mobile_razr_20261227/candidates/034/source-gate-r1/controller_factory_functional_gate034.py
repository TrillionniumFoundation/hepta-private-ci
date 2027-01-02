"""Read-only verification of the actual signed034 composition and its original results.

No subprocess, phone command, signature creation, credentials or private keys are read.
"""
import hashlib, json, sys, types
from pathlib import Path
TASK=Path('/home/qq/hepta-razr-7981e29f-unified034-r1')
RELEASE=TASK/'release568766034-r1'
SCOPE='FUNCTIONAL_SELECTED_HISTORY_SCOPE_AND_HIA_OWNER'
EXPECTED={
 'build_result':{'path':str(TASK/'build-r1/BUILD-RESULT.json'),'bytes':228137,'sha256':'5201caae7ad42904b1191a3363abe0dde666eab69e6afc3669b30a480662de2c'},
 'sign_result':{'path':str(RELEASE/'sign-r1/RESULT.json'),'bytes':4130,'sha256':'29526aaff5059de64a64b4dabd487d5cf0af0c42e6591144bbea8185632ed796'},
 'signing_input':{'path':str(RELEASE/'SIGNING-INPUT.json'),'bytes':9450,'sha256':'1ee04a97e026bf70bee2675ea91005e09f4801decc9332f96b823de8836c72a4'},
 'signed_apk':{'path':str(RELEASE/'sign-r1/hepta-local-0.568766034.0-hcsn-local-bg.apk'),'bytes':110240416,'sha256':'d44366f7868c5c4689ac108cf4c5f6eaa2a4e0eca3d92bcf8f7205ccae63094f'}}
VERIFICATION={'path':str(TASK/'verify-r2/VERIFICATION.json'),'bytes':239435,'sha256':'048c21a0a8d504ddbba5a7345adace9fbf5b29d55f6a4d6ace7cf49d1bc18553'}
SOURCES={
 'contract':(TASK/'source-r1/product034_contract.py','f60ee9c8be4dcd84d697857802839cb03151383cf53578c65fb73c09fb70d35e'),
 'packager':(TASK/'source-r1/package034.py','b9c5d68338d669f6b3e13e7de9b130765a253882293bd2533b714d6e42eea02d'),
 'verifier':(TASK/'source-verifier-r2/verify_package034.py','9658922adcde80158ac96fe7d2f9a049641090112a36a49184c9e99e94a2091f'),
 'signer':(TASK/'source-signing-r1/sign_hcsn_candidate034.py','161a89487c3d618db3db63b94b69ed6666808575b0aeefe858ffae4b7356022a')}

def need(ok,why):
 if not ok:raise RuntimeError('Functional034 successor: '+why)
def sha(b):return hashlib.sha256(b).hexdigest()
def fingerprint(row):
 need(type(row)is dict and type(row.get('path'))is str and type(row.get('bytes'))is int and row['bytes']>=0
      and type(row.get('sha256'))is str and len(row['sha256'])==64 and all(c in'0123456789abcdef'for c in row['sha256']), 'complete file ref')
 return {k:row[k]for k in('path','bytes','sha256')}
def load_source(name):
 path,digest=SOURCES[name];raw=path.read_bytes();need(path.resolve(strict=True)==path and sha(raw)==digest,'source differs '+name)
 m=types.ModuleType('actual034_readonly_'+name);m.__file__=str(path);exec(compile(raw,str(path),'exec'),m.__dict__)
 need(path.read_bytes()==raw,'source changed');return m

def verify_actual034(request):
 need(not sys.flags.optimize,'assertions enabled')
 need(type(request)is dict and set(request)==set(EXPECTED),'exact four successor refs')
 for name,pin in EXPECTED.items():need(fingerprint(request[name])==pin,'unexpected actual ref '+name)
 q=load_source('contract');v=load_source('verifier');p=q.load_module(q.BUILDER027,q.BUILDER027_SHA,'original027_support034')
 inputs=p.Inputs();sources={}
 for name,(path,digest)in SOURCES.items():
  pin=p.file_id(path);need(pin['sha256']==digest,'source pin');inputs.check(pin);sources[name]=fingerprint(pin)
 gate_ref=fingerprint(p.file_id(Path(__file__).resolve()));inputs.check(gate_ref)
 raw={k:inputs.read(pin,512*1024*1024)for k,pin in EXPECTED.items()}
 b=p.parse(raw['build_result']);s=p.parse(raw['sign_result']);cfg=p.parse(raw['signing_input']);qualification=p.parse(inputs.read(VERIFICATION))
 need(b['passed']is True and b['schema']=='hepta.034.functional-selected-history-scope-build.v1'
      and b['version_code']==568766034 and b['package_scope']==SCOPE and b['unsigned_apk_built']is True
      and b['phone_operations']==0 and b['signed']is False and b['installed']is False,'actual034 build')
 for pin in b['observed_inputs']+qualification['observed_inputs']:inputs.check(pin)
 f=q.preflight(p,inputs);streams=v.check_commands(p,inputs,f,b)
 need(inputs.read(b['functional_delivery'])==p.encoded(f['delivery']),'complete combined donor linkage')
 need(fingerprint(b['builder'])==sources['packager'] and fingerprint(b['input_contract'])==sources['contract'],'build source linkage')
 need(qualification['schema']=='hepta.034.selected-history-scope-independent-verification.v1'and qualification['passed']is True
      and qualification['build_result']==EXPECTED['build_result']and qualification['package_scope']==SCOPE
      and qualification['candidate_apk']==fingerprint(b['apk'])and qualification['candidate_jar']==fingerprint(b['compiled_jar'])
      and qualification['verifier']==sources['verifier'],'independent result linkage')
 counts={'version_code':568766034,'phone_operations':0,'prepared_input_overlay_count':8,'strict_abi_or_accessor_exemptions':0,
  'unchanged_existing_methods':331,'modified_existing_methods':3,'added_methods':1,'changed_class_entries':2,
  'added_class_entries':11,'unchanged_class_entries':2837,'new_class_method_count':33,'unchanged_apk_payloads':51}
 for key,want in counts.items():need(type(qualification.get(key))is type(want)and qualification[key]==want,'fixed cohort '+key)
 for key in('main_original_methods_preserved','prepared_input_overlays_preserved','native_and_model_payloads_unchanged',
  'compiled_manifest_only_version_changed','actual_method_inspection_executed_here','all_inputs_unchanged',
  'old029_async_scope_preserved','old032_readonly_lifecycle_preserved','original_deadlines_and_watchdogs_preserved'):
  need(qualification[key]is True,'preservation '+key)
 for key in('business_phone_qualified','source_restoration_claimed','general_foundation_completion_claimed'):
  need(qualification[key]is False,'HOST qualification scope '+key)
 classes=p.zip_items(inputs.read(b['compiled_jar'],32*1024*1024));old=f['classes']
 need(set(classes)==set(old)|q.ADDED and {n for n in old if old[n]!=classes[n]}==q.TARGETS
      and all(classes[n]==f['donor'][n]for n in q.TARGETS|q.ADDED),'exact two replacements and eleven additions')
 need(q.sha(classes[q.MAIN])==q.HIA_MAIN_SHA,'exact HIA MainActivity')
 commands=['compile-semantic-inspector','inspect-actual032','inspect-actual034','hia-exact-reverse-audit','actual-parent-manifest','actual-candidate-manifest']
 need([x['name']for x in qualification['commands']]==commands,'six independent commands')
 observed={}
 for c in qualification['commands']:
  need(c['returncode']==0 and c['timed_out']is False,'independent command completed')
  for stream in('stdout','stderr'):
   data=inputs.read(c[stream],16*1024*1024)
   if stream=='stdout':observed[c['name']]=data
 before=v.methods(observed['inspect-actual032']);after_all=v.methods(observed['inspect-actual034'])
 need(v.class_inventory(observed['inspect-actual032'])=={n[:-6]:sha(old[n])for n in q.TARGETS}
      and v.class_inventory(observed['inspect-actual034'])=={n[:-6]:sha(classes[n])for n in q.TARGETS|q.ADDED},'explicit class identities include empty markers')
 after={k:x for k,x in after_all.items()if k[0]in{n[:-6]for n in q.TARGETS}}
 need(not set(before)-set(after)and {k for k,x in before.items()if after[k]!=x}=={(c,m)for c,ms in q.EXPECTED_METHODS.items()for m in ms},'three exact modified methods')
 need(sum(after[k]==x for k,x in before.items())==331 and set(after)-set(before)=={(q.OWNER,q.ADDED_METHOD)},'unchanged methods and one helper')
 method=p.parse(inputs.read(qualification['method_delta']));need(method['passed']is True and method['new_class_count']==11 and method['new_class_method_count']==33,'method inventory result')
 need(p.parse(inputs.read(qualification['hia_method_audit']))==f['hia_method_audit'],'fresh HIA reverse audit')
 for a,z in((streams['manifest-parent-tree'],streams['manifest-candidate-tree']),(observed['actual-parent-manifest'],observed['actual-candidate-manifest'])):
  need(q.normalize_manifest_tree(a)==q.normalize_manifest_tree(z),'only manifest versions differ')
 for key in('class_abi_closure','dex_hia_closure','json_abi_jar','json_abi_apk'):
  g=p.parse(inputs.read(b[key]));need(g['passed']is True,'original gate '+key)
  if key=='class_abi_closure':need(g['exemptions']==[],'no ABI exemptions')
  if key=='dex_hia_closure':need(g['dex_accessor_closure']['pass']is True and g['native_hia']['pass']is True,'DEX/HIA gates')
  if key.startswith('json'):need(g['candidate']['passed']is True,'JSON candidate')
  if key=='json_abi_apk':need(g['apk']['passed']is True,'JSON APK')
 unsigned=p.zip_items(inputs.read(b['apk'],512*1024*1024));base=f['base']
 need(len(unsigned)==54 and set(unsigned)==set(base)and {n for n in base if base[n]!=unsigned[n]}==q.REPLACEMENTS,'51 payloads preserved')
 need(unsigned['classes.dex']==inputs.read(b['production_dex'],32*1024*1024),'actual DEX linkage')
 identity_raw=unsigned['assets/hepta-build-identity.json'];identity=p.parse(identity_raw)
 need(p.pin(identity_raw)==qualification['build_identity_pin']and identity['version_code']==q.VERSION
      and identity['incremental034']['scope']==SCOPE and identity['incremental034']['qualification_refs']==f['delivery']['refs']
      and identity['incremental034']['hia_integration']==f['hia_delivery'],'complete provenance identity')
 need(cfg['schema']=='hepta.hcsn034.functional-android-signing-input.v1'and cfg['version_code']==q.VERSION
      and cfg['version_name']==q.VERSION_NAME and cfg['application_id']=='org.trillionnium.hepta.local'
      and cfg['certificate_sha256']==q.CERT and cfg['qualification_ready']is True and cfg['package_scope']==SCOPE
      and cfg['unsigned_apk']==fingerprint(b['apk'])and cfg['evidence']['functional_verification']==VERIFICATION,'signing input linkage')
 for pin in cfg['evidence'].values():inputs.check(pin)
 for pin in cfg['tools'].values():inputs.check(pin)
 need(cfg['evidence']['signer_source']==sources['signer'],'signer source linkage')
 need(s['schema']=='hepta.hcsn034.functional-signed-apk.v1'and s['passed']is True and s['signed']is True
      and s['signer_invocations']==1 and s['automatic_retry']is False and s['phone_operations']==0
      and s['credential_values_exported']is False and s['source_recipe_executed']is False
      and s['original_payload_unchanged']is True and s['no_internet_permission']is True and s['business_phone_qualified']is False
      and s['certificate_sha256']==q.CERT and s['input_sha256']==EXPECTED['signing_input']['sha256']
      and s['package_scope']==SCOPE and s['functional_verification']==VERIFICATION and s['actual_signed_apk']==EXPECTED['signed_apk'],'one original signature')
 labels=['unsigned-alignment','unsigned-badging','unsigned-permissions','key-certificate','sign-once','signed-certificate','signed-alignment']
 need([x['label']for x in s['commands']]==labels and all(x['returncode']==0 and x['network_disabled']is True and x['credential_values_exported']is False for x in s['commands']),'signature command cohort')
 signed=p.zip_items(raw['signed_apk']);meta=sorted(n for n in signed if q.original.signature_member(n))
 need(meta and {n:x for n,x in signed.items()if not q.original.signature_member(n)}==unsigned,'signed payload equality')
 pm=fingerprint(cfg['payload_manifest']);payload={n:p.pin(x)for n,x in unsigned.items()}
 need(pm['path']==str(RELEASE/'APK-PAYLOAD.json')and p.parse(inputs.read(pm))==payload==qualification['payload_manifest'],'payload manifest equality')
 for file,key in((TASK/'build-r1/BUILD-COMPLETE.json','result'),(TASK/'verify-r2/VERIFICATION-COMPLETE.json','report')):
  c=p.parse(inputs.read(p.file_id(file)));need(c['passed']is True,'completion')
  need(fingerprint(c[key])==(EXPECTED['build_result']if key=='result'else VERIFICATION),'completion linkage')
 inputs.recheck()
 return {'schema':'hepta.functional034.readonly-successor-proof.v1','passed':True,
  'product':{'package':'org.trillionnium.hepta.local','version_code':q.VERSION,'version_name':q.VERSION_NAME,'apk':p.pin(raw['signed_apk'])},
  'actual_refs':{**EXPECTED,'functional_verification':VERIFICATION},'unsigned_apk_ref':fingerprint(b['apk']),
  'build_identity_pin':{'entry':'assets/hepta-build-identity.json',**p.pin(identity_raw)},'payload_manifest_pin':pm,
  'functional_scope':{'scope':SCOPE,'changed_classes':sorted(q.TARGETS),'changed_class_entries':2,
    'added_classes':sorted(q.ADDED),'added_class_entries':11,'unchanged_class_entries':2837,
    'modified_existing_methods':3,'added_methods':1,'unchanged_existing_methods':331,'new_class_method_count':33,
    'main_original_methods_preserved':True,'prepared_input_overlays_preserved':True,'prepared_input_overlay_count':8,
    'strict_abi_or_accessor_exemptions':0,'unchanged_payload_entries':51,'business_phone_qualified':False,
    'model_weights_and_native_payloads_unchanged':True,'old_phone_owner_resolved':False},
  'source_refs':sources,'verification_source':gate_ref,'phone_operations':0,'controller_created':False,
  'new_signer_invocations':0,'new_semantic_inspector_invocations':0,'private_key_or_credential_files_read':False,
  'current_phone_idle_verified':False,'installer_original_live_idle_guards_required':True,
  'instrumentation_unknown_cleanup_latch_must_be_absent_before_phone_mutation':True,'all_observed_inputs_unchanged':True}
