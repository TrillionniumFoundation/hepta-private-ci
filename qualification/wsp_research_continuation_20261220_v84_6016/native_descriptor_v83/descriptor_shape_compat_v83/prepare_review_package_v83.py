"""Freeze a bounded descriptor-shape build proposal; dispatch nothing."""
from pathlib import Path
import ast, base64, copy, difflib, hashlib, io, json, re, stat, zipfile

ROOT=Path(__file__).resolve().parent
PRIOR=ROOT.parent
V81=PRIOR/'audit_name_compat_v81'
V82=PRIOR/'analytic_lifecycle_v82'
OUT=ROOT/'review_package'
REMOTE='/tmp/wsp0b80-runtime-admission-20261221-v1/cohort3072_descriptor_shape_wsp601614_v83'

def sha(raw): return hashlib.sha256(raw).hexdigest()
def enc(value): return (json.dumps(value,sort_keys=True,indent=2)+'\n').encode()
def save(path,raw):
    path.parent.mkdir(parents=True,exist_ok=True)
    with path.open('xb') as handle: handle.write(raw)
def pin(path):
    raw=path.read_bytes();return {'path':str(path),'bytes':len(raw),'sha256':sha(raw)}
def once(text,old,new):
    assert text.count(old)==1,(old,text.count(old));return text.replace(old,new)
def delta(old,new,a,b):
    return ''.join(difflib.unified_diff(old.splitlines(True),new.splitlines(True),fromfile=a,tofile=b)).encode()

old_protocol_raw=(V81/'review_package/BUILD_PROTOCOL_FROZEN.json').read_bytes()
old_protocol=json.loads(old_protocol_raw)
protocol=copy.deepcopy(old_protocol)
assert protocol['base_commit']=='588f31d4501e3f6b0a4aaa7e32ff57cd0beee0f1'
assert len(protocol['candidate_files'])==14 and len(protocol['base_file_pins'])==15
stage_files={};candidate_paths=[]
changed={'weight_tensor_cohort3072_v1.rs','weight_artifact_cohort3072_v1_tests.rs'}
for item in protocol['candidate_files']:
    name=Path(item['overlay_path']).name
    old_path=(V81/'candidate'/name) if item['source_path'].startswith('src/mcp/runtime/') else (PRIOR/'candidate'/name)
    old_raw=old_path.read_bytes();assert (len(old_raw),sha(old_raw))==(item['bytes'],item['sha256'])
    path=ROOT/'candidate'/name if name in changed else old_path
    raw=path.read_bytes();item.update(bytes=len(raw),sha256=sha(raw))
    stage_files[item['overlay_path']]=raw;candidate_paths.append(path)
assert sum(a!=b for a,b in zip(protocol['candidate_files'],old_protocol['candidate_files']))==2
parser=V82/'actual_execute/retained/compiled_source/rea_model_parser.rs'
parser_raw=parser.read_bytes()
assert len(parser_raw)==24088 and sha(parser_raw)=='ce14b24d0aa00281f241077d2bd2bc9982f7cd2deac8c7e1af6080ea724cd6fc'
protocol['base_file_pins'].append({'path':'src/mcp/rea_model_parser.rs','bytes':len(parser_raw),'sha256':sha(parser_raw)})
old_names=protocol.pop('original_cohort_tests_retained_not_rerun')['names']
new_names=['cohort3072_descriptor_real_full_3072','cohort3072_descriptor_dimension_order_and_rank',
    'cohort3072_descriptor_requires_canonical_decimal_strings','cohort3072_descriptor_preserves_new_and_legacy_caps']
prefix='mcp::weight_artifact::cohort3072_v1::tests::'
protocol['exact_test_names']=old_names+[prefix+n for n in new_names]
protocol['schema']='hepta-descriptor-shape-build-qualification-v1'
protocol['new_isolated_root']=REMOTE
protocol['prior_audit_qualified_build']={
    'result_path':'/tmp/wsp0b80-runtime-admission-20261221-v1/cohort3072_audit_name_wsp601614_v81/build_actual/RESULT.json',
    'result_sha256':'c1634343afc81d4595c0053698af87df4a46402f5ca5f3d74fe8c622ad3cf967',
    'binary_sha256':'f19ad109896d81a83f1ee5302e2cef65ea0bd4f100fb03bc4311aed60331599d',
    'controller':'1a29c49f094-d253-80fd','exit_code':0,'exact_tests_passed':6}
protocol['prior_audit_tests']={
    'result_path':'/tmp/wsp0b80-runtime-admission-20261221-v1/cohort3072_audit_name_wsp601614_v81/build_actual/finite_tests.stdout',
    'result_sha256':'fcd8dfbc0ca7635aa4507a8ceae32f354efc8d2cb7bf6c3686f9dcb8905526c5',
    'names':old_protocol['exact_test_names'],'rerun':False}
protocol['prior_descriptor_failure']={
    'result_path':'/tmp/wsp0b80-runtime-admission-20261221-v1/cohort3072_analytic_wsp601614_v82/RESULT.json',
    'result_sha256':'8d14dc5eac97eb0a90f7a358f11910ad59bc266fcf03a9c849a9c1093fce3c54',
    'controller':'1a29c66d5c6-d253-83d9','exit_code':1,'preserved_without_replay':True,
    'original_patch_audit_state':'unknown','audit_not_rewritten':True}
protocol['descriptor_shape_contract']={
    'wire_type':'array of canonical decimal u64 strings','request_type':'Vec<u64>',
    'numeric_or_loose_string_coercion':False,'dimension_order_and_rank_exact':True,
    'old_1024_cap':1024,'new_cumulative_cap':3072,'caps_changed':False}
protocol['qualification_boundary']={
    'new_test_count':4,'affected_existing_test_count':12,'total_selected_tests':16,
    'existing_fixture_shape_corrected_to_actual_descriptor':True,
    'unchanged_audit_tests_selected':False,'synthetic_descriptor_fixture_calls':4,
    'production_descriptor_worker_process_launches':0,
    'descriptor_execution':'unchanged inspect_tensor_descriptor cfg(test) parser and header/extent/probe checks',
    'new_runtime_server_launches':0,'parameter_handler_calls':0,'model_operations':0,
    'real_checkpoint_inputs':0,'hia_calls':0,'fault_or_crash_injection':False,
    'separate_native_review_required':True}

old_driver=(V81/'build_and_qualify_once_v81.py').read_text()
assert sha(old_driver.encode())==old_protocol['build_driver_sha256']
driver=once(old_driver,'Build the fixed audit-name overlay and run only six metadata unit cases.',
    'Build the descriptor-shape fix and run sixteen bounded admission cases.')
driver=once(driver,'read a model, call HIA/native parameter tools, install, or change old configs.',
    'read a trained checkpoint, call HIA/native tools, install, or change old configs.\nFour cases use a small synthetic safetensors descriptor through the real parser.')
driver=once(driver,"cohort3072_audit_name_wsp601614_v81')","cohort3072_descriptor_shape_wsp601614_v83')")
driver=once(driver,"'hepta-audit-canonical-name-build-qualification-v1'","'hepta-descriptor-shape-build-qualification-v1'")
driver=once(driver,"['prior_qualified_build','prior_native_failure']",
    "['prior_qualified_build','prior_native_failure','prior_audit_qualified_build','prior_audit_tests','prior_descriptor_failure']")
driver=driver.replace("'cohort3072_name_compat_tests::'","'mcp::weight_artifact::cohort3072_v1::tests::'")
assert 'cohort3072_name_compat_tests::' not in driver
driver=once(driver,"'EXACT_SIX_AUDIT_TESTS_NOT_CONFIRMED'","'EXACT_SIXTEEN_DESCRIPTOR_TESTS_NOT_CONFIRMED'")
driver=once(driver,"'6 passed; 0 failed;'","'16 passed; 0 failed;'")
driver=once(driver,"'tests_passed':6","'tests_passed':16")
ast.parse(driver)
save(ROOT/'build_and_qualify_once_v83.py',driver.encode())
save(ROOT/'BUILD_DRIVER_FROM_V81.diff',delta(old_driver,driver,'v81/build_and_qualify_once.py','v83/build_and_qualify_once.py'))
protocol['build_driver_sha256']=sha(driver.encode())
for key in ['base_commit','base_tree','build_limits','cargo_network','git_network','compile_time_external_inputs','sparse_paths','old_target_cache_reused_or_written']:
    assert protocol[key]==old_protocol[key]
protocol_raw=enc(protocol)
save(OUT/'BUILD_PROTOCOL_FROZEN.json',protocol_raw)
save(OUT/'PROTOCOL_FROM_V81.diff',delta(old_protocol_raw.decode(),protocol_raw.decode(),'v81/BUILD_PROTOCOL_FROZEN.json','v83/BUILD_PROTOCOL_FROZEN.json'))
stage_files['build_and_qualify_once.py']=driver.encode()
stage_files['BUILD_PROTOCOL_FROZEN.json']=protocol_raw
stage_files['STAGE_INDEX.json']=enc({'schema':'hepta-descriptor-shape-source-stage-index-v83',
    'files':[{'path':name,'bytes':len(raw),'sha256':sha(raw)} for name,raw in sorted(stage_files.items())]})
buffer=io.BytesIO()
with zipfile.ZipFile(buffer,'w',compression=zipfile.ZIP_DEFLATED,compresslevel=9) as z:
    for name,raw in sorted(stage_files.items()):
        info=zipfile.ZipInfo(name,date_time=(1980,1,1,0,0,0));info.create_system=3
        info.external_attr=(stat.S_IFREG|0o600)<<16;info.compress_type=zipfile.ZIP_DEFLATED
        z.writestr(info,raw)
bundle=buffer.getvalue();save(OUT/'SOURCE_STAGE_BUNDLE.zip',bundle)
with zipfile.ZipFile(io.BytesIO(bundle)) as z:
    assert z.testzip() is None and len(z.namelist())==17 and set(z.namelist())==set(stage_files)
    assert all(z.read(name)==raw for name,raw in stage_files.items())
old_stager=(V81/'review_package/SOURCE_STAGE_FROZEN.py').read_text()
stager=once(old_stager,"ROOT=BASE/'cohort3072_audit_name_wsp601614_v81'","ROOT=BASE/'cohort3072_descriptor_shape_wsp601614_v83'")
for key,value in [('BUNDLE_SHA256',repr(sha(bundle))),('BUNDLE_BYTES',str(len(bundle))),('BUNDLE_BASE64',repr(base64.b64encode(bundle).decode()))]:
    stager,count=re.subn(r'^'+key+r'=.*$',lambda _:key+'='+value,stager,flags=re.M);assert count==1
stager=once(stager,"'hepta-audit-name-source-stage-receipt-v81'","'hepta-descriptor-shape-source-stage-receipt-v83'")
ast.parse(stager);save(OUT/'SOURCE_STAGE_FROZEN.py',stager.encode())
def omit_payload(text):return re.sub(r'^BUNDLE_BASE64=.*$','BUNDLE_BASE64=[EXACT_PAYLOAD_SEPARATELY_VERIFIED]',text,flags=re.M)
save(OUT/'SOURCE_STAGE_FROM_V81.diff',delta(omit_payload(old_stager),omit_payload(stager),'v81/SOURCE_STAGE_FROZEN.py','v83/SOURCE_STAGE_FROZEN.py'))
stage_request=json.loads((V81/'review_package/SOURCE_STAGE_REQUEST.json').read_text())
stage_request.update(stdin=stager,idempotency_key='wsp601614-cohort3072-descriptor-shape-source-stage-v83-v1')
save(OUT/'SOURCE_STAGE_REQUEST.json',enc(stage_request))
build_request=json.loads((V81/'review_package/BUILD_REQUEST.json').read_text())
build_request.update(args=['-B',REMOTE+'/build_and_qualify_once.py',sha(protocol_raw)],
    idempotency_key='wsp601614-cohort3072-descriptor-shape-build-v83-v1')
save(OUT/'BUILD_REQUEST.json',enc(build_request))
assembly={'schema':'hepta-descriptor-shape-review-assembly.v83','status':'SOURCE_ONLY_NOT_EXECUTED',
    'new_root':REMOTE,'base_commit':protocol['base_commit'],'base_tree':protocol['base_tree'],
    'candidate_overlays':14,'new_overlay_files':0,'changed_overlay_files':2,
    'unchanged_overlay_files':12,'production_function_changes':['weight_tensor::cohort3072_v1::prepare descriptor shape equality'],
    'new_tests':4,'affected_existing_tests_selected':12,'new_exact_test_count':16,
    'unchanged_audit_tests_not_rerun':6,'compile_time_external_inputs_unchanged':84,
    'protocol_sha256':sha(protocol_raw),'source_bundle_members':17,'source_bundle_bytes':len(bundle),
    'source_bundle_sha256':sha(bundle),'stage_stdin_exact_source':stage_request['stdin']==stager,
    'build_request':build_request,'runtime_server_launches':0,'native_calls':0,'model_calls':0,
    'old_config_and_binary_writes':0,'new_build_dispatches':0,
    'prior_v80_and_v82_native_failures_preserved':True,'later_native_lifecycle_requires_separate_review':True}
save(OUT/'ASSEMBLY_RESULT.json',enc(assembly))
files=[ROOT/'prepare_review_package_v83.py',ROOT/'prepare_shape_sources_v83.py',ROOT/'SOURCE_CANDIDATE.json',
    ROOT/'build_and_qualify_once_v83.py',ROOT/'BUILD_DRIVER_FROM_V81.diff',
    ROOT/'weight_tensor_cohort3072_v1.rs.diff',ROOT/'weight_artifact_cohort3072_v1_tests.rs.diff']
files.extend(sorted(p for p in OUT.iterdir() if p.is_file()))
files.extend(candidate_paths)
files.extend([parser,V82/'actual_execute/retained/RESULT.json',V82/'actual_retention/EVIDENCE_VERIFIED.json',
    V81/'actual_build/retained/RESULT.json',V81/'actual_build/retained/finite_tests.stdout'])
save(OUT/'READY_FOR_ROOT_REVIEW.json',enc({'schema':'hepta-descriptor-shape-build-review.v83',
    'files':[pin(path) for path in files],'source_only':True,'stage_or_build_not_dispatched':True,'assembly':assembly}))
print(json.dumps(assembly,sort_keys=True))
