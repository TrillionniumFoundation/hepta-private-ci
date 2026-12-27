"""Publish reviewed sources and actual evidence; no scientific evaluations."""
from pathlib import Path
import hashlib,json,zipfile
R=Path('/workspace/scratch/601614ff46a5/research_resume21')
P=R/'publication_v36'; T=Path('/tmp/wsp601614-v36-publication-20261220')
C='qualification/wsp_current_checkpoint_study_20261218_6016/'
D='qualification/wsp_research_continuation_20261220_v36_6016/'
entries=[]; source_pins=[]
def pin(b):
 return {'bytes':len(b),'sha256':hashlib.sha256(b).hexdigest(),'git_blob_sha':hashlib.sha1(('blob '+str(len(b))+'\0').encode()+b).hexdigest()}
def add(path,source,expected=None):
 b=source.read_bytes();text=b.decode('utf-8');v=pin(b)
 assert '\0' not in text and not any(e['path']==path for e in entries)
 if expected:assert all(v[k]==value for k,value in expected.items() if k in v)
 entries.append({'path':path,'mode':'100644','type':'blob','content':text})
 source_pins.append({'local_relative_path':str(source.relative_to(R)),'git_path':path,**v})
main=R/'main_report/Hepta_Weight_Space_Programming_Research_20261218_ZH.md'
ret=json.loads((P/'MAIN_LIBRARY_RETENTION.json').read_bytes())
assert ret['status']=='succeeded' and ret['current_version_number']==37 and ret['file_size_bytes']==len(main.read_bytes())
add(C+main.name,main,{'sha256':'801990c7c1b843ab734481bbd4363ab0466ff216b40fb872cf440895035d0f48'})
for n in ('V36_DELIVERY_20261220_ZH.md','MAIN_LIBRARY_RETENTION.json','PROJECTION_LIBRARY_RETENTION.json','build_publication.py'):
 add(D+n,P/n)

pocket=R/'pocket4_source_execution_journal_20261220_v1'
public=json.loads((pocket/'PUBLIC_SOURCE_AND_EVIDENCE_PINS.json').read_bytes())['files']
for n in json.loads((pocket/'GIT_PUBLIC_WHITELIST.json').read_bytes())['files']:
 add(D+'pocket4/'+n,pocket/n,public.get(n))

cloud=R/'colab_control/private_chunk_stage_abi_registered_public_20261220'
whitelist=json.loads((cloud/'PUBLIC_WHITELIST.json').read_bytes())
assert whitelist['public_opaque_native_versions'] is False and whitelist['public_registry_or_account_configuration'] is False
assert whitelist['production_changes']==1 and whitelist['qualified_production_closure']==17
for n,v in whitelist['files'].items():add(D+'cloud_abi/'+n,cloud/n,v)
add(D+'cloud_abi/PUBLIC_WHITELIST.json',cloud/'PUBLIC_WHITELIST.json')

common=R/'q147_common_compile_preparation_v1'
ready=json.loads((common/'READY_FOR_REVIEW.json').read_bytes())
for v in ready['source_files']:add(D+'common_compile/source/'+v['name'],common/'source'/v['name'],v)
for n in ('colab_entry.py','PROTOCOL_FROZEN.json','READY_FOR_REVIEW.json','STATIC_PREPARATION_RESULT.json','COMMON_COMPILER_RETENTION_ONLY.diff','COMPLETE_PREPARATION_PACKAGE_PIN.json','LIBRARY_COMPLETE_PREPARATION_RECEIPT.json'):
 add(D+'common_compile/'+n,common/n)
for n in ('root_q147_common_compile_admission.py','ROOT_Q147_COMMON_COMPILE_ADMISSION.json'):
 add(D+'common_compile/root_review/'+n,R/n)

math=R/'Hepta_Q147_Native_Projection_Value_And_Cost_20261220_ZH.md'
review=R/'hia_common/q147_native_sweep_source_preparation_v1/SOURCE_MATH_REVIEW.json'
m=json.loads(review.read_bytes())
assert m['new_scientific_or_native_calls']==0 and m['reviewed_bytes']==len(math.read_bytes()) and m['reviewed_sha256']==pin(math.read_bytes())['sha256']
add(D+'theory/'+math.name,math)
add(D+'theory/SOURCE_MATH_REVIEW.json',review)
n='Hepta_REA_Snapshot_WSP_Interface_Mapping_20261220_ZH.md'
add(D+'native_interface/'+n,R/'hia_common/q147_939b_native_interface_static_v1'/n,{'bytes':6090,'sha256':'ffb0c323c7685bf915b30afefed1e8e9cf1a8a28f64bd475c2613fb3b3bac4be'})

account=(pocket/'checkpoint.original').read_text().splitlines()[1].split('|')[0]
for e in entries:assert account not in e['content'],'private account would be published'
manifest={'schema':'hepta.wsp.v36.publication-manifest.v1','expected_parent_commit':'e54861815167c036dd736226e39c729643bf657e','main_library_version':37,'main_library_id':ret['library_file_id'],'all_previous_history_and_negative_results_preserved':True,'private_checkpoint_OMS_accounts_registry_and_opaque_versions_excluded':True,'new_Q147_training_or_native_sweep_claimed_complete':False,'new_scientific_evaluations_by_assembler':0,'files':[{'path':e['path'],**pin(e['content'].encode())} for e in sorted(entries,key=lambda e:e['path'])]}
(P/'MANIFEST.json').write_text(json.dumps(manifest,ensure_ascii=False,sort_keys=True,indent=2)+'\n')
add(D+'MANIFEST.json',P/'MANIFEST.json')
entries.sort(key=lambda e:e['path']);T.mkdir(exist_ok=False)
tree=T/'TREE_ELEMENTS.json';tree.write_text(json.dumps(entries,ensure_ascii=False,separators=(',',':'))+'\n')
(P/'LOCAL_SOURCE_PINS.json').write_text(json.dumps(source_pins,ensure_ascii=False,sort_keys=True,indent=2)+'\n')
archive=T/'Hepta_WSP_V36_Public_Source_And_Evidence_20261220.zip'
with zipfile.ZipFile(archive,'x',zipfile.ZIP_DEFLATED,compresslevel=6) as z:
 for e in entries:z.writestr(e['path'],e['content'].encode())
with zipfile.ZipFile(archive) as z:
 assert z.testzip() is None and len(z.namelist())==len(entries)
 for e in entries:assert z.read(e['path'])==e['content'].encode()
receipt={'schema':'hepta.wsp.v36.prepared-publication.v1','git_files':len(entries),'git_utf8_bytes':sum(len(e['content'].encode()) for e in entries),'archive_members':len(entries),'archive':{'path':str(archive),**pin(archive.read_bytes())},'tree_elements':{'path':str(tree),**pin(tree.read_bytes())},'scientific_evaluations':0,'git_ref_updated':False}
(P/'PREPARED_RECEIPT.json').write_text(json.dumps(receipt,sort_keys=True,indent=2)+'\n')
print(json.dumps(receipt))
