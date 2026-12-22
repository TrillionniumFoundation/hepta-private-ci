"""Freeze exact sources and proposed build calls, with no remote execution."""
from pathlib import Path
import ast,base64,difflib,hashlib,io,json,re,stat,zipfile

ROOT=Path(__file__).resolve().parent
PRIOR=ROOT.parent
V77=PRIOR/'build_dependency_amendment_v77'
OUT=ROOT/'review_package'
REMOTE='/tmp/wsp0b80-runtime-admission-20261221-v1/cohort3072_audit_name_wsp601614_v81'

def sha(b):return hashlib.sha256(b).hexdigest()
def enc(v):return (json.dumps(v,sort_keys=True,indent=2)+'\n').encode()
def save(p,b):
    p.parent.mkdir(parents=True,exist_ok=True)
    with p.open('xb') as f:f.write(b)
def pin(p):
    b=p.read_bytes();return {'path':str(p),'bytes':len(b),'sha256':sha(b)}
def replace_once(s,a,b):
    assert s.count(a)==1,(a,s.count(a))
    return s.replace(a,b)
def diff(a,b,old,new):return ''.join(difflib.unified_diff(a.splitlines(True),b.splitlines(True),fromfile=old,tofile=new)).encode()

old_protocol=(V77/'review_package/BUILD_PROTOCOL_FROZEN.json').read_bytes()
protocol=json.loads(old_protocol)
assert protocol['base_commit']=='588f31d4501e3f6b0a4aaa7e32ff57cd0beee0f1'
assert len(protocol['candidate_files'])==10 and len(protocol['compile_time_external_inputs'])==84
old_overlay=list(protocol['candidate_files'])
stage_files={}
candidate_paths=[]
for item in old_overlay:
    p=PRIOR/'candidate'/Path(item['overlay_path']).name;b=p.read_bytes()
    assert (len(b),sha(b))==(item['bytes'],item['sha256'])
    stage_files[item['overlay_path']]=b;candidate_paths.append(p)
for p in sorted((ROOT/'candidate').glob('*.rs')):
    b=p.read_bytes();overlay='overlay/'+p.name;source='src/mcp/runtime/'+p.name
    protocol['candidate_files'].append({'overlay_path':overlay,'source_path':source,'bytes':len(b),'sha256':sha(b)})
    stage_files[overlay]=b;candidate_paths.append(p)
assert len(protocol['candidate_files'])==14
for name in ['request_audit.rs','request_audit_batch.rs']:
    p=ROOT/'primary'/name;b=p.read_bytes()
    protocol['base_file_pins'].append({'path':'src/mcp/runtime/'+name,'bytes':len(b),'sha256':sha(b)})
assert len(protocol['base_file_pins'])==15
old_tests=list(protocol['exact_test_names'])
scope='mcp::runtime::request_audit::'
protocol['exact_test_names']=[scope+'cohort3072_name_compat_tests::'+name for name in [
    'three_registered_tools_round_trip_serial_audit','unknown_digit_names_and_legacy_bounds_remain_rejected',
    'registered_tool_does_not_bypass_unwritable_audit']]+[scope+'batch::cohort3072_name_compat_tests::'+name for name in [
    'three_registered_tools_round_trip_batch_audit','unknown_digit_names_rejected_before_batch_disk_admission',
    'registered_tool_does_not_bypass_unwritable_batch_audit']]
protocol['schema']='hepta-audit-canonical-name-build-qualification-v1'
protocol['new_isolated_root']=REMOTE
protocol['source_dependency_change_only']=False
protocol['canonical_name_additions']=['weight_cohort3072_patch_v1','weight_cohort3072_restore_v1','weight_cohort3072_status_v1']
protocol['old_ascii_lowercase_underscore_policy_preserved']=True
protocol['general_digit_names_allowed']=False
protocol['request_begin_lock_sync_archive_outcome_flows_unchanged']=True
protocol['original_cohort_tests_retained_not_rerun']={'names':old_tests,'count':12,'actual_result_sha256':'ee2f18634fda4838547d042e9febcd85281302e1301323bac70f57327567c5c6'}
protocol['prior_qualified_build']={'result_path':'/tmp/wsp0b80-runtime-admission-20261221-v1/cohort3072_wsp601614_v77/build_actual/RESULT.json','result_sha256':'ee2f18634fda4838547d042e9febcd85281302e1301323bac70f57327567c5c6','binary_sha256':'b223a8846b8e34910d531010f38572c8d5a6e486479fb9b635c1f7d0e460c3ab','controller':'1a29c24b6ff-d253-7e64','exit_code':0}
protocol['prior_native_failure']={'result_path':'/tmp/wsp0b80-runtime-admission-20261221-v1/cohort3072_analytic_wsp601614_v80/RESULT.json','result_sha256':'21aa8ab2692fb7fd2621b88c31ee0669223319c087b6967a00e33d7ed5580293','controller':'1a29c3738f3-d253-7f70','exit_code':1,'rpc_error':'request audit unavailable; dispatch refused','preserved_without_replay':True}
protocol['qualification_boundary']={'audit_tests_only':True,'new_test_count':6,'parameter_handler_calls':0,'new_runtime_server_launches':0,'model_operations':0,'hia_calls':0,'fault_or_crash_injection':False,'permission_cases':'ordinary 0500 disposable fixture root, restored before cleanup; existing unprivileged operator only','separate_native_review_required':True}

old_driver=(V77/'build_and_qualify_once_v77.py').read_text()
assert sha(old_driver.encode())==protocol['build_driver_sha256']
driver=replace_once(old_driver,'"""Build a fixed source overlay and run only its twelve bounded unit cases.','"""Build the fixed audit-name overlay and run only six metadata unit cases.')
driver=replace_once(driver,"cohort3072_wsp601614_v77')","cohort3072_audit_name_wsp601614_v81')")
driver=replace_once(driver,"'hepta-cohort3072-build-qualification-v2'","'hepta-audit-canonical-name-build-qualification-v1'")
driver=replace_once(driver,"    source_pins=protocol['candidate_files']","    for key in ['prior_qualified_build','prior_native_failure']:\n        prior=protocol[key]\n        need(sha(read(Path(prior['result_path']),65536))==prior['result_sha256'],'PRIOR_RECORD_CHANGED')\n    need(os.geteuid()!=0,'UNPRIVILEGED_PERMISSION_QUALIFICATION_REQUIRED')\n    source_pins=protocol['candidate_files']")
driver=replace_once(driver,"'mcp::weight_artifact::cohort3072_v1::tests::'","'cohort3072_name_compat_tests::'")
driver=replace_once(driver,"if line.startswith('test mcp::weight_artifact::cohort3072_v1::tests::') and line.endswith(' ... ok')","if line.startswith('test ') and 'cohort3072_name_compat_tests::' in line and line.endswith(' ... ok')")
driver=replace_once(driver,"'EXACT_TWELVE_TESTS_NOT_CONFIRMED'","'EXACT_SIX_AUDIT_TESTS_NOT_CONFIRMED'")
driver=replace_once(driver,"'12 passed; 0 failed;'","'6 passed; 0 failed;'")
driver=replace_once(driver,"'tests_passed':12","'tests_passed':6")
ast.parse(driver)
save(ROOT/'build_and_qualify_once_v81.py',driver.encode())
save(ROOT/'BUILD_DRIVER_FROM_V77.diff',diff(old_driver,driver,'v77/build_and_qualify_once.py','v81/build_and_qualify_once.py'))
protocol['build_driver_sha256']=sha(driver.encode())
assert protocol['candidate_files'][:10]==old_overlay
for key in ['base_commit','base_tree','build_limits','cargo_network','compile_time_external_inputs','sparse_paths','old_target_cache_reused_or_written']:
    assert protocol[key]==json.loads(old_protocol)[key]
protocol_raw=enc(protocol)
save(OUT/'BUILD_PROTOCOL_FROZEN.json',protocol_raw)
save(OUT/'PROTOCOL_FROM_V77.diff',diff(old_protocol.decode(),protocol_raw.decode(),'v77/BUILD_PROTOCOL_FROZEN.json','v81/BUILD_PROTOCOL_FROZEN.json'))
stage_files['build_and_qualify_once.py']=driver.encode()
stage_files['BUILD_PROTOCOL_FROZEN.json']=protocol_raw
stage_files['STAGE_INDEX.json']=enc({'schema':'hepta-audit-name-source-stage-index-v81','files':[{'path':p,'bytes':len(b),'sha256':sha(b)} for p,b in sorted(stage_files.items())]})
archive=io.BytesIO()
with zipfile.ZipFile(archive,'w',compression=zipfile.ZIP_DEFLATED,compresslevel=9) as z:
    for name,b in sorted(stage_files.items()):
        info=zipfile.ZipInfo(name,date_time=(1980,1,1,0,0,0));info.create_system=3
        info.external_attr=(stat.S_IFREG|0o600)<<16;info.compress_type=zipfile.ZIP_DEFLATED
        z.writestr(info,b)
bundle=archive.getvalue();save(OUT/'SOURCE_STAGE_BUNDLE.zip',bundle)
with zipfile.ZipFile(io.BytesIO(bundle)) as z:
    assert z.testzip() is None and len(z.namelist())==17 and set(z.namelist())==set(stage_files)
    assert all(z.read(k)==v for k,v in stage_files.items())
old_stager=(V77/'review_package/SOURCE_STAGE_FROZEN.py').read_text()
stager=replace_once(old_stager,"ROOT=BASE/'cohort3072_wsp601614_v77'","ROOT=BASE/'cohort3072_audit_name_wsp601614_v81'")
for key,value in [('BUNDLE_SHA256',repr(sha(bundle))),('BUNDLE_BYTES',str(len(bundle))),('BUNDLE_BASE64',repr(base64.b64encode(bundle).decode()))]:
    stager,count=re.subn(r'^'+key+r'=.*$',lambda _:key+'='+value,stager,flags=re.M);assert count==1
stager=replace_once(stager,"'hepta-cohort3072-source-stage-receipt-v2'","'hepta-audit-name-source-stage-receipt-v81'")
ast.parse(stager);save(OUT/'SOURCE_STAGE_FROZEN.py',stager.encode())
def omit_payload(s):return re.sub(r'^BUNDLE_BASE64=.*$','BUNDLE_BASE64=[EXACT_PAYLOAD_SEPARATELY_VERIFIED]',s,flags=re.M)
save(OUT/'SOURCE_STAGE_FROM_V77.diff',diff(omit_payload(old_stager),omit_payload(stager),'v77/SOURCE_STAGE_FROZEN.py','v81/SOURCE_STAGE_FROZEN.py'))
stage_request=json.loads((V77/'review_package/SOURCE_STAGE_REQUEST.json').read_text())
stage_request['stdin']=stager;stage_request['idempotency_key']='wsp601614-cohort3072-audit-name-source-stage-v81-v1'
save(OUT/'SOURCE_STAGE_REQUEST.json',enc(stage_request))
build_request=json.loads((V77/'review_package/BUILD_REQUEST.json').read_text())
build_request['args']=['-B',REMOTE+'/build_and_qualify_once.py',sha(protocol_raw)]
build_request['idempotency_key']='wsp601614-cohort3072-audit-name-build-v81-v1'
save(OUT/'BUILD_REQUEST.json',enc(build_request))
assembly={'schema':'hepta-audit-name-review-assembly.v81','status':'SOURCE_ONLY_NOT_EXECUTED','new_root':REMOTE,
    'base_commit':protocol['base_commit'],'base_tree':protocol['base_tree'],'old_ten_overlays_unchanged':True,
    'new_overlay_files':4,'production_function_changes':['request_audit::valid_tool'],
    'additional_changes':'two cfg(test) module declarations and six focused audit tests',
    'compile_time_external_inputs_unchanged':84,'old_tests_not_rerun':12,'new_exact_test_count':6,
    'protocol_sha256':sha(protocol_raw),'source_bundle_members':17,'source_bundle_bytes':len(bundle),'source_bundle_sha256':sha(bundle),
    'stage_stdin_exact_source':stage_request['stdin']==stager,'build_request':build_request,
    'runtime_server_launches':0,'native_calls':0,'model_calls':0,'old_config_and_binary_writes':0,'new_build_dispatches':0,
    'later_native_lifecycle_requires_new_frozen_source_and_separate_review':True}
save(OUT/'ASSEMBLY_RESULT.json',enc(assembly))
files=[ROOT/'prepare_review_package_v81.py',ROOT/'prepare_audit_sources_v81.py',ROOT/'SOURCE_CANDIDATE.json',ROOT/'build_and_qualify_once_v81.py',ROOT/'BUILD_DRIVER_FROM_V77.diff',ROOT/'REQUEST_AUDIT_FROM_588F31.diff',ROOT/'REQUEST_AUDIT_BATCH_FROM_588F31.diff']
files.extend(sorted(p for p in OUT.iterdir() if p.is_file()))
files.extend(ROOT/'primary'/n for n in ['request_audit.rs','request_audit_batch.rs'])
files.extend(candidate_paths)
save(OUT/'READY_FOR_ROOT_REVIEW.json',enc({'schema':'hepta-audit-name-build-review.v81','files':[pin(p) for p in files],'source_only':True,'stage_or_build_not_dispatched':True,'assembly':assembly}))
print(json.dumps(assembly,sort_keys=True))
