"""Assemble an explicit publication whitelist; no scientific execution."""
from pathlib import Path
import hashlib,json,zipfile
R=Path('/workspace/scratch/601614ff46a5/research_resume21')
P=R/'publication_v37';T=Path('/tmp/wsp601614-v37-publication-20261220')
H=Path('/tmp/wsp601614-hcsn-source-trace-review-20261220-v1')
C='qualification/wsp_current_checkpoint_study_20261218_6016/'
D='qualification/wsp_research_continuation_20261220_v37_6016/'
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
assert ret['status']=='succeeded' and ret['current_version_number']==38
add(C+main.name,main,{'sha256':'8746e0bf16a6c8eec270479e928f8783980423ef282f308f6495f7a778e01526'})
for name in ('V37_DELIVERY_20261220_ZH.md','MAIN_LIBRARY_RETENTION.json','ROOT_ADAM_REVIEW_LIBRARY_RETENTION.json','build_publication.py'):
 add(D+name,P/name)
for name in ('Hepta_HCSN_State_Law_And_Weight_Programming_20261220_ZH.md','SOURCE_PINS.json','PRODUCER_SOURCE_PINS.json','ANALYSIS_PROTOCOL.json','CROSSHEAD_PROTOCOL.json','ACTUAL_ANALYSIS_EXECUTION.json','ACTUAL_CROSSHEAD_EXECUTION.json','analysis/CLAIM.json','analysis/RESULT.json','crosshead_analysis/CLAIM.json','crosshead_analysis/RESULT.json','independent_review/HCSNQ001_REAL_LAW_PEER_REVIEW_ZH.md','independent_review/HCSN_CROSSHEAD_SAVED_RESULT_PEER_REVIEW.json','Hepta_HCSN_Saved_Diagnostics_20261220.svg'):
 add(D+'hcsn/'+name,H/name)
for name in ('analyze_hcsn_saved_checkpoints_v1.py','analyze_hcsn_fifo_and_crossheads_v1.py','plot_hcsn_saved_diagnostics_v1.py'):
 add(D+'hcsn/source/'+name,R/name)
native=R/'hia_common/q147_native_sweep_source_preparation_v1'
for name in ('REUSED_DUAL_BALL_EXCLUSION_METHOD_SOURCE_ONLY_ZH.md','MULTISWEEP_BYTE_DESIGN_STATIC_REVIEW.json'):
 add(D+'theory/'+name,native/name)
add(D+'theory/Hepta_Q147_Lossless_Multisweep_Evidence_Design_20261220_ZH.md',R/'Hepta_Q147_Lossless_Multisweep_Evidence_Design_20261220_ZH.md')
for name in ('ROOT_Q147_SHARED_ADAM_SOURCE_REVIEW_20261220.json','ROOT_Q147_SOURCE_DELTA_AND_EVIDENCE_DESIGN_REVIEW.json'):
 add(D+'root_review/'+name,R/name)
adam=R/'q147_shared_adam_preparation_v1'
template=json.loads((adam/'PROTOCOL_TEMPLATE_NOT_RUNNABLE.json').read_bytes())
assert template['draft_not_runnable'] and template['admitted_common_result'] is None
for item in template['source_files']:
 source=adam/item['name'] if item['name'].endswith('.md') else adam/'source'/item['name']
 add(D+'shared_adam/source/'+item['name'],source,item)
for name in ('PROTOCOL_TEMPLATE_NOT_RUNNABLE.json','scientific_entry_template.py','DRAFT_SOURCE_STATUS.json','LOCAL_COMPLETE_PREPARATION_ARCHIVE.json','LIBRARY_COMPLETE_PREPARATION_RECEIPT.json'):
 add(D+'shared_adam/'+name,adam/name)
add(D+'shared_adam/source_draft_syntax_failure/q147_shared_adam_worker.py.txt',adam/'source_draft_syntax_failure/q147_shared_adam_worker.py')
cloud=R/'q147_cloud_stage_failure_public_20261220'
whitelist=json.loads((cloud/'PUBLIC_WHITELIST.json').read_bytes())
for item in whitelist['files']:add(D+'cloud_stage_failure/'+item['path'],cloud/item['path'],item)
add(D+'cloud_stage_failure/PUBLIC_WHITELIST.json',cloud/'PUBLIC_WHITELIST.json')
manifest={'schema':'hepta.wsp.v37.publication-manifest.v1','expected_parent_commit':'1a709569e782b28513d2eb6647794c44aae43154','main_library_version':38,'main_library_id':ret['library_file_id'],'all_prior_results_preserved':True,'new_common_compile_or_Adam_or_native_sweep_complete':False,'new_HCSN_saved_analysis_executions':2,'new_HCSN_body_steps':0,'new_HCSN_labels_or_checkpoints':0,'original_cloud_business_unknown_preserved':True,'private_original_cloud_account_runtime_or_opaque_objects_excluded':True,'assembler_scientific_calls':0,'files':[{'path':e['path'],**pin(e['content'].encode())} for e in sorted(entries,key=lambda e:e['path'])]}
with (P/'MANIFEST.json').open('x') as f:json.dump(manifest,f,ensure_ascii=False,sort_keys=True,indent=2);f.write('\n')
add(D+'MANIFEST.json',P/'MANIFEST.json')
entries.sort(key=lambda e:e['path']);T.mkdir(exist_ok=False)
tree=T/'TREE_ELEMENTS.json';tree.write_text(json.dumps(entries,ensure_ascii=True,separators=(',',':'))+'\n')
(P/'LOCAL_SOURCE_PINS.json').write_text(json.dumps(pins,sort_keys=True,indent=2)+'\n')
archive=T/'Hepta_WSP_V37_Public_Source_And_Evidence_20261220.zip'
with zipfile.ZipFile(archive,'x',compression=zipfile.ZIP_DEFLATED,compresslevel=6) as z:
 for e in entries:z.writestr(e['path'],e['content'].encode())
with zipfile.ZipFile(archive) as z:
 assert z.testzip() is None and len(z.namelist())==len(entries)
 for e in entries:assert z.read(e['path'])==e['content'].encode()
receipt={'schema':'hepta.wsp.v37.prepared-publication.v1','git_files':len(entries),'git_utf8_bytes':sum(len(e['content'].encode()) for e in entries),'archive_members':len(entries),'archive':{'path':str(archive),**pin(archive.read_bytes())},'tree_elements':{'path':str(tree),**pin(tree.read_bytes())},'scientific_evaluations':0,'git_ref_updated':False}
with (P/'PREPARED_RECEIPT.json').open('x') as f:json.dump(receipt,f,sort_keys=True,indent=2);f.write('\n')
print(json.dumps(receipt))
