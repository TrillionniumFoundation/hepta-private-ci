"""Assemble the V38 saved-result whitelist. No scientific execution."""
from pathlib import Path
import hashlib,json,zipfile
R=Path('/workspace/scratch/601614ff46a5/research_resume21')
P=Path('/tmp/wsp601614-publication-v38-20261220')
D='qualification/wsp_research_continuation_20261220_v38_6016/'
C='qualification/wsp_current_checkpoint_study_20261218_6016/'
entries=[];pins=[]
def pin(raw):
 return {'bytes':len(raw),'sha256':hashlib.sha256(raw).hexdigest(),'git_blob_sha':hashlib.sha1(('blob '+str(len(raw))+'\0').encode()+raw).hexdigest()}
def add(path,source,expected=None):
 raw=source.read_bytes();body=raw.decode('utf-8');v=pin(raw)
 assert '\0' not in body and not any(e['path']==path for e in entries)
 if expected:assert all(v[k]==x for k,x in expected.items() if k in v)
 entries.append({'path':path,'mode':'100644','type':'blob','content':body})
 pins.append({'local_path':str(source),'git_path':path,**v})
main=R/'main_report/Hepta_Weight_Space_Programming_Research_20261218_ZH.md'
ret=json.loads((P/'MAIN_LIBRARY_RETENTION.json').read_bytes())
assert ret['status']=='succeeded' and ret['current_version_number']==39
add(C+main.name,main,{'sha256':'2621d874865c9519e1d85a5fa9f75e966d835e7d27d75a747c639a6261b8ca34'})
for name in ['V38_DELIVERY_20261220_ZH.md','MAIN_LIBRARY_RETENTION.json','HCSN_REPORT_V1_LIBRARY_RETENTION.json','build_publication.py']:
 add(D+name,P/name)
for name in ['COMPLETE_GIT_READBACK.json','GIT_READBACK_LIBRARY_RETENTION.json']:
 add(D+'prior_v37/'+name,R/'publication_v37'/name)
common=R/'q147_common_actual_public_20261220'
for i in json.loads((common/'PUBLIC_WHITELIST.json').read_bytes())['files']:
 add(D+'common_actual/'+i['path'],common/i['path'],i)
add(D+'common_actual/PUBLIC_WHITELIST.json',common/'PUBLIC_WHITELIST.json')
for name in ['LIBRARY_ACTUAL_EXECUTION_RECEIPT.json','PUBLIC_COST_LABEL_CORRECTION.json']:
 add(D+'common_actual/'+name,R/'q147_common_compile_local_fallback_preparation_v1'/name)
add(D+'hcsn/'+ 'Hepta_HCSN_Joint_Readout_Direct_Edit_20261220_ZH.md',R/'Hepta_HCSN_Joint_Readout_Direct_Edit_20261220_ZH.md',{'sha256':'ef86a1d064ce583a937ff8708b25e2ef28fc7a76c30a8882da3ed5ed9b48757e'})
for name in ['analyze_hcsn_readout_coordinate_domains_v1.py','analyze_hcsn_joint_readout_positive_weights_v1.py','analyze_hcsn_joint_readout_direction_v1.py','summarize_hcsn_saved_direction_path_v1.py']:
 add(D+'hcsn/source/'+name,R/name)
for label,dirname in [('coordinates','wsp601614-hcsn-coordinate-domains-20261220-v1'),('positive_weights','wsp601614-hcsn-joint-readout-20261220-v1'),('joint_direction','wsp601614-hcsn-joint-direction-20261220-v1')]:
 root=Path('/tmp')/dirname
 for name in ['ACTUAL_EXECUTION.json','METHOD_ZH.md','PROTOCOL_FROZEN.json','actual/CLAIM.json','actual/RESULT.json']:
  add(D+'hcsn/'+label+'/'+name,root/name)
add(D+'hcsn/joint_direction/EXACT_SAVED_DIRECTION_PATH.json',Path('/tmp/wsp601614-hcsn-joint-direction-20261220-v1/EXACT_SAVED_DIRECTION_PATH.json'))
review=R/'hcsn_readout_independent_review_v1'
for name in ['HCSN_Readout_Independent_Static_Review_20261220_ZH.md','INDEPENDENT_SAVED_BYTES_REVIEW.json','HCSN_Fixed_Direction_Path_Static_Addendum_20261220_ZH.md','PUBLIC_WHITELIST.json','LIBRARY_RETENTION_RECEIPT.json']:
 add(D+'hcsn/independent_review/'+name,review/name)
for name in ['HCSN_JOINT_COMPLETE_PACKAGE.json','HCSN_JOINT_LIBRARY_RETENTION.json']:
 add(D+'hcsn/retention/'+name,R/name)
meta=R/'hia_common/q147_shared_metadata_admission_preparation_v2'
for name in ['admit_shared_native.py','shared_rows.py','ROOT_EXECUTION_ADMISSION.json','PROTOCOL_FROZEN.json','ACTUAL_LIBRARY_RETENTION.json','REQUEST_FROZEN.json','V1_TO_V2_EXPLICIT_WRAPPER_DIFF.patch']:
 add(D+'shared_metadata/v2_preparation/'+name,meta/name)
actual=Path('/tmp/wsp601614-q147-shared-native-metadata-20261220-v2')
for name in ['NATIVE_SHARED_ADMISSION.json','PRIVATE_INPUT_ACCOUNT.json','ORIGINAL_INPUT_BINDINGS.json','EVENTS.jsonl','RESULT.json']:
 add(D+'shared_metadata/v2_actual/'+name,actual/name)
for name in ['FAILED_ATTEMPT_LIBRARY_RETENTION.json']:
 add(D+'shared_metadata/v1_failure/'+name,R/'hia_common/q147_shared_metadata_admission_preparation_v1'/name)
adam=R/'q147_shared_adam_result_v1'
for i in json.loads((adam/'PUBLICATION_WHITELIST.json').read_bytes())['files']:
 add(D+'adam_actual/'+i['path'],adam/'public_for_git_v1'/i['path'],i)
add(D+'adam_actual/PUBLICATION_WHITELIST.json',adam/'PUBLICATION_WHITELIST.json')
add(D+'adam_actual/retention/LIBRARY_PUBLIC_ARCHIVE_RECEIPT.json',Path('/tmp/Hepta_Q147_Shared_Adam_Actual_Public_LIBRARY_RECEIPT_20261220.json'))
native=R/'hia_common/q147_native_sweep_actual_preparation_v1'
for name in ['dual_codec.py','dual_layout.py','evidence_store.py','exact_projection_check.py','native_sweep.py','run_native_q147.py','shared_rows.py','run_once.py','PROTOCOL_FROZEN.json','LOCAL_ENVELOPE_FROZEN.json','REQUEST_FROZEN.json','WORKER_COUNTER_AND_LOCAL_VENUE_DIFF.patch','ROOT_EXECUTION_ADMISSION.json']:
 add(D+'native_actual/preparation/'+name,native/name)
actual=Path('/tmp/wsp601614-q147-native-fixed-sweep-20261220-v1')
for name in ['RESULT.json','POSTCHECK.json','PACK_MANIFEST.json','CALL_RESULTS.json','DATA_BINDING.json','SOURCE_MANIFEST.json','HOST_PROFILE.json','EVENTS.jsonl']:
 add(D+'native_actual/scientific/'+name,actual/'work/scientific'/name)
for name in ['PROCESS_RECEIPT.json','LOCAL_ARTIFACT_MANIFEST.json','stdout.log','stderr.log']:
 add(D+'native_actual/control/'+name,actual/'control'/name)
add(D+'native_actual/ROOT_ACTUAL_FULL_BYTE_REVIEW.json',Path('/tmp/wsp601614-ROOT_NATIVE_ACTUAL_FULL_BYTE_REVIEW_20261220.json'))
manifest={'schema':'hepta.wsp.v38.publication-manifest.v1','expected_parent_commit':'3e4b1795b317a46a2d89ab292e9763a3dba187d5','main_library_version':39,'main_library_id':ret['library_file_id'],'all_prior_results_preserved':True,'actual_common_compilations':1,'actual_fixed_Adam_updates':1000,'actual_native_single_sweeps':1,'actual_native_target_calls':27,'native_original_F32_gate_in_this_release':False,'new_HCSN_analysis_executions':3,'HCSN_independent_generalization_claimed':False,'private_raw_parameter_and_cloud_objects_excluded':True,'assembler_scientific_calls':0,'files':[{'path':e['path'],**pin(e['content'].encode())} for e in sorted(entries,key=lambda e:e['path'])]}
with (P/'MANIFEST.json').open('x') as f:json.dump(manifest,f,ensure_ascii=False,sort_keys=True,indent=2);f.write('\n')
add(D+'MANIFEST.json',P/'MANIFEST.json');entries.sort(key=lambda e:e['path'])
tree=P/'TREE_ELEMENTS.json'
with tree.open('x') as f:json.dump(entries,f,ensure_ascii=False,separators=(',',':'));f.write('\n')
(P/'LOCAL_SOURCE_PINS.json').write_text(json.dumps(pins,sort_keys=True,indent=2)+'\n')
archive=P/'Hepta_WSP_V38_Actual_Comparison_And_HCSN_20261220.zip'
with zipfile.ZipFile(archive,'x',compression=zipfile.ZIP_DEFLATED,compresslevel=6) as z:
 for e in entries:z.writestr(e['path'],e['content'].encode())
with zipfile.ZipFile(archive) as z:
 assert z.testzip() is None and len(z.namelist())==len(entries)
 for e in entries:assert z.read(e['path'])==e['content'].encode()
receipt={'schema':'hepta.wsp.v38.prepared-publication.v1','git_files':len(entries),'git_utf8_bytes':sum(len(e['content'].encode()) for e in entries),'archive_members':len(entries),'archive':{'path':str(archive),**pin(archive.read_bytes())},'tree_elements':{'path':str(tree),**pin(tree.read_bytes())},'scientific_evaluations':0,'git_ref_updated':False}
with (P/'PREPARED_RECEIPT.json').open('x') as f:json.dump(receipt,f,sort_keys=True,indent=2);f.write('\n')
print(json.dumps(receipt))
