"""Publish only saved V39 scientific sources, results and static derivations."""
from pathlib import Path
import json,hashlib,zipfile,os
P=Path('/tmp/wsp601614-publication-v39-20261220')
R=Path('/workspace/scratch/601614ff46a5/research_resume21')
D='qualification/wsp_research_continuation_20261220_v39_6016/'
C='qualification/wsp_current_checkpoint_study_20261218_6016/'
entries=[];pins=[]
def pin(b):
 return {'bytes':len(b),'sha256':hashlib.sha256(b).hexdigest(),'git_blob_sha':hashlib.sha1(('blob '+str(len(b))+'\0').encode()+b).hexdigest()}
def add(path,src,expected=None):
 b=src.read_bytes();s=b.decode();v=pin(b)
 assert b and '\0' not in s and not any(e['path']==path for e in entries)
 if expected: assert all(v[k]==x for k,x in expected.items() if k in v),(src,expected,v)
 entries.append({'path':path,'mode':'100644','type':'blob','content':s});pins.append({'local_path':str(src),'git_path':path,**v})
main=P/'Hepta_Weight_Space_Programming_Research_20261218_ZH.md'
ret=json.loads((P/'MAIN_LIBRARY_RETENTION.json').read_text());assert ret['status']=='succeeded' and ret['current_version_number']==40
assert os.getxattr(main,'user.library-file-version')==b'40'
add(C+main.name,main,{'bytes':319891,'sha256':'67d0a698e453ffe8e4fb06d01282d8f598d14025253830952b3a7f532f99361d'})
for n in ['V39_DELIVERY_20261220_ZH.md','MAIN_LIBRARY_RETENTION.json','GEOMETRY_REPORT_V1_LIBRARY_RETENTION.json','GEOMETRY_REPORT_V0_LIBRARY_RETENTION.json','GEOMETRY_ARCHIVE_LIBRARY_RETENTION.json','build_publication.py']:
 add(D+n,P/n)
add(D+'prior_v38/COMPLETE_GIT_READBACK.json',Path('/tmp/wsp601614-publication-v38-20261220/COMPLETE_GIT_READBACK.json'),{'sha256':'6651f24698c380ea2732e82ba3b15ad601637d227e10675baef09d3c657ad630'})
actual=Path('/tmp/wsp601614-q147-native-endpoint-closeout-20261220-v1')
for i in json.loads((actual/'PUBLIC_WHITELIST.json').read_text())['files']:
 add(D+'native_endpoint/'+i['publish_name'],Path(i['path']),i)
for n in ['PUBLIC_WHITELIST.json','LIBRARY_ACTUAL_EVIDENCE_RECEIPT.json','ARCHIVE_BYTE_RETENTION_REVIEW.json','ACTUAL_EVIDENCE_ARCHIVE_BINDING.json','EXEC_TOOL_OBSERVATION.json']:
 add(D+'native_endpoint/retention/'+n,actual/n)
original=R/'q147_native_endpoint_preparation_v1'
for i in json.loads((original/'PUBLIC_WHITELIST.json').read_text())['files']:
 add(D+'native_endpoint/original_preparation/'+i['path'],original/i['path'],i)
for n in ['PUBLIC_WHITELIST.json','ROOT_SOURCE_REVIEW.json']:
 add(D+'native_endpoint/original_preparation/'+n,original/n)
bound=Path('/tmp/wsp601614-q147-native-endpoint-actual-preparation-20261220-v1')
add(D+'native_endpoint/preparation/scientific_entry.py',bound/'scientific_entry.py',{'bytes':8353,'sha256':'5a271e4093f882466d49ce7df1334c06d008546c78fb4b989f9ff381824e6c74'})
add(D+'native_endpoint/preparation/ROOT_EXECUTION_ADMISSION.json',bound/'ROOT_EXECUTION_ADMISSION.json',{'sha256':'bb9b2afdfcaae82b2eff3095cb040d71e82eb7b4cd7236abbe9f0c413d0ffbc4'})
geometry=Path('/tmp/wsp601614-hcsn-geometry-20261220-v1')
for n in ['analyze_geometry.py','derive_saved_consequences.py','PROTOCOL_FROZEN.json','ACTUAL_EXECUTION.json','CONSEQUENCES_ACTUAL_EXECUTION.json','actual/CLAIM.json','actual/RESULT.json','SAVED_GEOMETRY_CONSEQUENCES.json','Hepta_HCSN_Feature_Geometry_And_Editing_Blockers_20261220_ZH.md','PACKAGE_MANIFEST.json']:
 add(D+'hcsn_geometry/'+n,geometry/n)
peer=Path('/tmp/wsp601614-hcsn-geometry-independent-static-review-20261220-v1')
for i in json.loads((peer/'PUBLIC_WHITELIST.json').read_text())['files']:
 add(D+'hcsn_geometry/independent_review/'+i['publish_name'],Path(i['path']),i)
for n in ['PUBLIC_WHITELIST.json','LIBRARY_RETENTION_RECEIPT.json','PACKAGING_SOURCE_RECOVERY_RECEIPT.json','PACKAGING_FIRST_ATTEMPT_FAILURE.json']:
 add(D+'hcsn_geometry/independent_review/'+n,peer/n)
manifest={'schema':'hepta.wsp.v39.publication-manifest.v1','expected_parent_commit':'d61a1c5ba82d1c7f110cb29a146785139a5b571c','main_library_version':40,'main_library_id':ret['library_file_id'],'actual_native_endpoint_diagnostics':1,'actual_native_original_gate_failed_old':23,'actual_native_original_gate_failed_new':4,'new_scientific_calls_by_publication':0,'raw_private_weights_and_support_arrays_excluded':True,'native_continuation_actual_in_this_release':False,'full_Actor_DP_comparison_actual_in_this_release':False,'prior_negative_results_preserved':True,'files':[{'path':e['path'],**pin(e['content'].encode())} for e in sorted(entries,key=lambda e:e['path'])]}
with (P/'MANIFEST.json').open('x') as f:json.dump(manifest,f,ensure_ascii=False,sort_keys=True,indent=2);f.write('\n')
add(D+'MANIFEST.json',P/'MANIFEST.json');entries.sort(key=lambda e:e['path'])
tree=P/'TREE_ELEMENTS.json'
with tree.open('x') as f:json.dump(entries,f,ensure_ascii=False,separators=(',',':'));f.write('\n')
(P/'LOCAL_SOURCE_PINS.json').write_text(json.dumps(pins,sort_keys=True,indent=2)+'\n')
archive=P/'Hepta_WSP_V39_Native_Endpoint_And_HCSN_Geometry_20261220.zip'
with zipfile.ZipFile(archive,'x',compression=zipfile.ZIP_DEFLATED,compresslevel=6) as z:
 for e in entries:z.writestr(e['path'],e['content'].encode())
with zipfile.ZipFile(archive) as z:
 assert z.testzip() is None and len(z.namelist())==len(entries)
 for e in entries:assert z.read(e['path'])==e['content'].encode()
receipt={'schema':'hepta.wsp.v39.prepared-publication.v1','git_files':len(entries),'git_utf8_bytes':sum(len(e['content'].encode()) for e in entries),'archive_members':len(entries),'archive':{'path':str(archive),**pin(archive.read_bytes())},'tree_elements':{'path':str(tree),**pin(tree.read_bytes())},'scientific_evaluations':0,'git_ref_updated':False}
with (P/'PREPARED_RECEIPT.json').open('x') as f:json.dump(receipt,f,sort_keys=True,indent=2);f.write('\n')
print(json.dumps(receipt))
