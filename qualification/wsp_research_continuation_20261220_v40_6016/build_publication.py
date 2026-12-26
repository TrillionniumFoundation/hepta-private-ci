"""Assemble saved HCSN V40 findings; no scientific evaluation."""
from pathlib import Path
import json,hashlib,zipfile,os
P=Path('/home/agent/wsp601614-research-20261220/publication_v40')
D='qualification/wsp_research_continuation_20261220_v40_6016/'
C='qualification/wsp_current_checkpoint_study_20261218_6016/'
entries=[];pins=[]
def pin(b):return {'bytes':len(b),'sha256':hashlib.sha256(b).hexdigest(),'git_blob_sha':hashlib.sha1(('blob '+str(len(b))+'\0').encode()+b).hexdigest()}
def add(path,src,expected=None):
 b=src.read_bytes();s=b.decode();v=pin(b);assert b and '\0' not in s and not any(e['path']==path for e in entries)
 if expected:assert all(v[k]==x for k,x in expected.items() if k in v),(src,v,expected)
 entries.append({'path':path,'mode':'100644','type':'blob','content':s});pins.append({'local_path':str(src),'git_path':path,**v})
ret=json.loads((P/'MAIN_LIBRARY_RETENTION.json').read_bytes());assert ret['status']=='succeeded' and ret['current_version_number']==41
main=P/'Hepta_Weight_Space_Programming_Research_20261218_ZH.md';assert os.getxattr(main,'user.library-file-version')==b'41'
add(C+main.name,main,{'bytes':323696,'sha256':'dca9739fe7d75465761d9effdf2e92fe83e158ddc1a77abf32114aecf1d66173'})
for n in ['MAIN_LIBRARY_RETENTION.json','V40_DELIVERY_20261220_ZH.md','build_publication.py']:add(D+n,P/n)
add(D+'prior_v39/COMPLETE_GIT_READBACK.json',Path('/tmp/wsp601614-publication-v39-20261220/COMPLETE_GIT_READBACK.json'),{'sha256':'259facaf60b3c143488fe33a3cd8d0355f34b747ac5955e1b9758cc780b89f74'})
sets=[('pair_plane','wsp601614-hcsn-pair-plane-20261220-v1',['prove_event_risk_plane.py','PROTOCOL_FROZEN.json','ACTUAL_EXECUTION.json','actual/CLAIM.json','actual/RESULT.json','Hepta_HCSN_Event_Risk_Plane_Exact_Obstruction_20261220_ZH.md']),('gain_bound','wsp601614-hcsn-protected-gain-bound-20261220-v1',['bound_readout_gain.py','PROTOCOL_FROZEN.json','ACTUAL_EXECUTION.json','PREPARATION_FAILURE.json','actual/CLAIM.json','actual/BEFORE_UNIQUE_LP.json','actual/RESULT.json','Hepta_HCSN_Protected_Gain_Bound_And_Stored_Budget_Repair_20261220_ZH.md','Hepta_HCSN_Joint_Readout_Direct_Edit_20261220_ZH.md']),('unit_box_repair','wsp601614-hcsn-unit-box-repair-20261220-v1',['repair_stored_budget.py','PROTOCOL_FROZEN.json','ACTUAL_EXECUTION.json','actual/CLAIM.json','actual/RESULT.json'])]
for label,dirname,names in sets:
 for n in names:add(D+label+'/'+n,Path('/tmp')/dirname/n)
close=Path('/tmp/wsp601614-hcsn-protected-edit-closeout-20261220-v1')
for n in ['ARCHIVE_BINDING.json','MANIFEST.json','LIBRARY_RETENTION.json','MAIN_REPORT_INCREMENT.md']:add(D+'retention/'+n,close/n)
peer=Path('/tmp/wsp601614-hcsn-bound-repair-independent-review-20261220-v1')
for i in json.loads((peer/'PUBLIC_WHITELIST.json').read_bytes())['files']:
 f=Path(i['path']);add(D+'independent_review/'+f.name,f,i)
for n in ['PUBLIC_WHITELIST.json','LIBRARY_RECEIPT.json']:add(D+'independent_review/'+n,peer/n)
manifest={'schema':'hepta.wsp.v40.publication-manifest.v1','expected_parent_commit':'24e3135b80b1e82159fa55996d9be43cd14fd6b7','main_library_version':41,'main_library_id':ret['library_file_id'],'new_scientific_computations_in_publisher':0,'actual_HCSN_plane_analyses':1,'actual_HCSN_gain_bound_LP_calls':1,'actual_HCSN_unit_box_repair_candidates':1,'actual_HCSN_new_head_checks':96,'all_prior_failures_retained':True,'private_raw_inputs_and_complete_model_bytes_excluded':True,'new_177_world_Actor_or_seven_native_sweeps_in_this_release':False,'files':[{'path':e['path'],**pin(e['content'].encode())} for e in sorted(entries,key=lambda e:e['path'])]}
with (P/'MANIFEST.json').open('x') as f:json.dump(manifest,f,ensure_ascii=False,sort_keys=True,indent=2);f.write('\n')
add(D+'MANIFEST.json',P/'MANIFEST.json');entries.sort(key=lambda e:e['path'])
tree=P/'TREE_ELEMENTS.json'
with tree.open('x') as f:json.dump(entries,f,ensure_ascii=False,separators=(',',':'));f.write('\n')
(P/'LOCAL_SOURCE_PINS.json').write_text(json.dumps(pins,sort_keys=True,indent=2)+'\n')
archive=P/'Hepta_WSP_V40_Protected_Gain_And_Stored_Budget_20261220.zip'
with zipfile.ZipFile(archive,'x',compression=zipfile.ZIP_DEFLATED,compresslevel=6) as z:
 for e in entries:z.writestr(e['path'],e['content'].encode())
with zipfile.ZipFile(archive) as z:
 assert z.testzip() is None and len(z.namelist())==len(entries)
 for e in entries:assert z.read(e['path'])==e['content'].encode()
receipt={'schema':'hepta.wsp.v40.prepared-publication.v1','git_files':len(entries),'git_utf8_bytes':sum(len(e['content'].encode()) for e in entries),'archive_members':len(entries),'archive':{'path':str(archive),**pin(archive.read_bytes())},'tree_elements':{'path':str(tree),**pin(tree.read_bytes())},'scientific_evaluations':0,'git_ref_updated':False}
(P/'PREPARED_RECEIPT.json').write_text(json.dumps(receipt,sort_keys=True,indent=2)+'\n');print(json.dumps(receipt))
