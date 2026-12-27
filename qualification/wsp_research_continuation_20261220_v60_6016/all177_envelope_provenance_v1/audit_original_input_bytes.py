"""Byte/provenance audit. No scientific imports or decoding of world/value numbers."""
from pathlib import Path
import hashlib, io, json, os, shutil, tarfile, zipfile

ROOT=Path('/workspace/scratch/601614ff46a5/neuron_corewsp_recovery_v56/envelope177_input_provenance_v1')
CACHE=Path('/tmp/wsp601614-envelope177-provenance-audit-v60')
LIB=CACHE/'library_originals'
REC=CACHE/'recovered_inputs'
E6=Path('/workspace/scratch/601614ff46a5/root_wsp_v57_recovery/envelope177_original_recovery/Hepta_Sole_E6_Fixed177_Complete_Original_OUTPUTS_20261220.private.zip')
NAMES={
 'old_preparation':'Hepta_Q147_Fixed177_Actor_Value_Frozen_Preparation_20261220.private.zip',
 'old_results':'Hepta_Fixed177_Complete_Original_Results_20261220.private.tar.xz',
 'old_venue':'Hepta_Fixed177_AI395_Venue_Delta_And_Proof_Preparation_20261220.private.zip',
 'old_control':'Hepta_Fixed177_Original_Result_And_Control_20261220.private.zip',
 'e6_preparation':'Hepta_Sole_Support1_Fixed177_With_H48_Frozen_Preparation_20261220.private.zip',
 'e6_control':'Hepta_Sole_E6_Fixed177_Complete_Recovery_Proof_And_Original_Receipts_20261220.private.zip'}
def need(ok,msg):
 if not ok:raise ValueError(msg)
def pin(b):return {'bytes':len(b),'sha256':hashlib.sha256(b).hexdigest()}
def match(b,p,msg):need(pin(b)=={k:p[k] for k in ('bytes','sha256')},msg)
def save(p,b):
 p.parent.mkdir(parents=True,exist_ok=True,mode=0o700)
 with p.open('xb') as f:need(f.write(b)==len(b),'complete write');f.flush();os.fsync(f.fileno())
 os.chmod(p,0o600);need(p.read_bytes()==b,'whole-byte readback')
 return {'path':str(p),**pin(b)}
def jsave(name,obj):return save(ROOT/name,(json.dumps(obj,ensure_ascii=False,sort_keys=True,indent=2)+'\n').encode())
def raw(z,n,p=None):
 b=z.read(n)
 if p is not None:match(b,p,'archive member '+n)
 return b
def obj(z,n,p=None):return json.loads(raw(z,n,p))
def parent_pass(d):need(d['success'] is True and d['scientific_completed'] is True and d['collection_complete'] is True and d['child_exit_code']==0 and not d['timeout'] and not d['errors'],'original parent terminal')

need(not REC.exists(),'new byte-only restoration root')
need(shutil.disk_usage(CACHE).free>=128*1024**2,'restore free space')
archives={}
for role,name in NAMES.items():
 p=LIB/name;archives[role]={'path':str(p),**pin(p.read_bytes()),'library_file_id':os.getxattr(p,'user.library-file-id').decode()}
archives['e6_results']={'path':str(E6),**pin(E6.read_bytes()),'library_file_id':'libfile_fde3_f-b3b463228e248191b9cdd24172be2769_8da960a3c0b48191a74898256d846263'}
need(archives['old_preparation']['sha256']=='4dccf0cdffcaaf26db8879ddb9fcbf18179da9f9dd8169595cbb5949e2c2a135','original preparation SHA')
need(archives['old_results']['sha256']=='5ac814cec5b5787d5507f1a370073467d17d72f3633a77bd461c3d8ada0fa291','original tar SHA')
need(archives['e6_results']['sha256']=='9e88158d8df3ad057a1ebaccff02de5b23053913a139187c275e623b78a3adfe','original E6 SHA')
zips={r:zipfile.ZipFile(p['path']) for r,p in archives.items() if r!='old_results'}
op,ov,oc,ep,ec,ez=(zips[r] for r in ('old_preparation','old_venue','old_control','e6_preparation','e6_control','e6_results'))
binding0=obj(op,'INPUT_BYTES_BINDING.json')
binding_bytes=raw(ov,'ai395_preparation_v1/INPUT_BYTES_BINDING.json');binding=json.loads(binding_bytes)
binding_diff=[k for k in binding0 if binding0[k]!=binding[k]]
need(set(binding0)==set(binding) and binding_diff==['bundle'],'only venue bundle path changed')
need({k:binding0['bundle'][k] for k in ('bytes','sha256')}=={k:binding['bundle'][k] for k in ('bytes','sha256')},'unchanged bundle bytes')
protocol_bytes=raw(ep,'PROTOCOL_FROZEN.json');protocol=json.loads(protocol_bytes)
match(binding_bytes,protocol['binding_pin'],'E6 binding')
intent=obj(ez,'scientific/INTENT.json');match(protocol_bytes,intent['protocol'],'actual E6 protocol')
need(intent['binding']==protocol['binding_pin'],'actual binding identity')
old_parent=obj(oc,'control/PROCESS_RECEIPT.json',protocol['prior177']['parent']);parent_pass(old_parent)
old_result_bytes=raw(oc,'work/scientific/RESULT.json',protocol['prior177']['result']);old_result=json.loads(old_result_bytes)
match(old_result_bytes,old_parent['scientific_result'],'old terminal/result')
old_entry=obj(oc,'work/ENTRY_RESULT.json')
need(old_entry['scientific_completed'] is True and old_entry['entry_exit_code']==0 and not old_entry['error'],'old entry')
need(old_result['scientific_completed'] is True and not old_result['runtime_denials_observed'] and old_result['models']==binding['models'],'old result/models')
e6_parent=obj(ec,'producer_original/PROCESS_RECEIPT.json');parent_pass(e6_parent)
e6_result=obj(ez,'scientific/RESULT.json',e6_parent['scientific_result'])
e6_entry=obj(ez,'ENTRY_RESULT.json',e6_parent['entry_result'])
need(e6_result['scientific_completed'] is True and e6_result['finalization_complete'] is True and not e6_result['errors'] and not e6_result['denied_events'],'E6 science completion')
need(e6_entry['scientific_completed'] is True and e6_entry['entry_exit_code']==0 and not e6_entry['error'] and e6_parent['full_scientific_manifest_verified'] is True,'E6 independent completion')
old_artifacts={r['path']:r for r in old_result['fully_completed_artifacts']}
e6_artifacts={r['path']:r for r in e6_result['fully_completed_artifacts']}
need(len(old_artifacts)==len(old_result['fully_completed_artifacts']) and len(e6_artifacts)==len(e6_result['fully_completed_artifacts']),'unique artifacts')
bundle_bytes=raw(op,'INPUTS_FROZEN.zip',binding['bundle']);bz=zipfile.ZipFile(io.BytesIO(bundle_bytes))
inventory={r['name']:r for r in binding['inventory']}
need(len(inventory)==414 and set(inventory)==set(bz.namelist()),'all414 inputs')
input_pins=[]
for name,p in inventory.items():input_pins.append({'member':name,**pin(raw(bz,name,p))})
cases_bytes=raw(bz,'CASES_FROZEN.json',binding['cases_pin']);caseobj=json.loads(cases_bytes);cases=caseobj['cases']
need(len(cases)==177 and caseobj['Fresh6_read'] is False and caseobj['source_groups_distinct_law_provenance'] is True,'case support')
sources=[];controls=[]
for role,z,names in [
 ('old_preparation',op,['freeze_support_bytes.py','source/support_contract.py','source/value177_worker.py','source/actual_actor.py','source/value_io.py']),
 ('e6_preparation',ep,['source/saved_value_support.py','source/single_candidate_binding.py','source/single_value177_worker.py','source/capture_observer.py'])]:
 for name in names:
  b=raw(z,name)
  if role=='e6_preparation':match(b,protocol['source_pins'][Path(name).name],'E6 source pin')
  sources.append({'archive_role':role,'member':name,**save(ROOT/'source_originals'/role/name,b)})
for name,p in binding['original_sources'].items():sources.append({'archive_role':'nested_bundle','member':p['name'],**save(ROOT/'source_originals'/'original_source'/name,raw(bz,p['name'],p))})
for role,z,names in [
 ('old_venue',ov,['ai395_preparation_v1/INPUT_BYTES_BINDING.json','ai395_preparation_v1/PROTOCOL_FROZEN.json']),
 ('old_control',oc,['control/PROCESS_RECEIPT.json','work/ENTRY_RESULT.json','work/scientific/RESULT.json','work/scientific/NUMERIC_PROFILE_BEFORE.json']),
 ('e6_preparation',ep,['PROTOCOL_FROZEN.json']),('e6_control',ec,['producer_original/PROCESS_RECEIPT.json'])]:
 for name in names:controls.append({'archive_role':role,'member':name,**save(ROOT/'producer_originals'/role/name,raw(z,name))})
controls.append({'archive_role':'nested_bundle','member':'CASES_FROZEN.json',**save(ROOT/'CASES_FROZEN.json',cases_bytes)})
rows=[];restored=[];expected_tar={}
for ordinal,c in enumerate(cases):
 caseid=c['case_id'];prefix='cases/%03d_%s'%(ordinal,caseid)
 world_copy=save(REC/'worlds'/caseid/'INPUTS.json.gz',raw(bz,c['world']['name'],c['world']));restored.append(world_copy)
 bpname=prefix+'/SAVED_BASELINE_PINS.json';saved=obj(ez,'scientific/'+bpname,e6_artifacts[bpname])
 need(saved['old_values_recomputed'] is False and saved['original_three_endpoint_models']==binding['models'] and len(saved['original_outputs'])==12,'saved baseline identity')
 for p in saved['original_outputs']:
  base=protocol['old_execution_root']+'/work/scientific/';need(p['path'].startswith(base),'old exact original path')
  rel=p['path'][len(base):]
  need(rel.startswith(prefix+'/') and {k:p[k] for k in ('bytes','sha256')}=={k:old_artifacts[rel][k] for k in ('bytes','sha256')},'saved pin/result')
  if '/reference_r3_' in rel:expected_tar['work/scientific/'+rel]=p
 hn=prefix+'/H48_IDENTITY.json';hi=obj(ez,'scientific/'+hn,e6_artifacts[hn])
 need(hi['ordinal']==ordinal and hi['case_id']==caseid and hi['world_input']==c['world'] and hi['states']==c['states'],'same world/state axis')
 need(hi['state_order']=='original raw states list index' and hi['same_tanh_return_object'] is True,'same-call original state order')
 policies={}
 for role,stem in [('r3','reference_r3'),('e6','candidate')]:
  items={}
  for suffix in ['ACTIONS.u8','independent_VALUES.json.gz','learned_VALUES.json.gz']:
   rel=prefix+'/'+stem+'_'+suffix;p=(old_artifacts if role=='r3' else e6_artifacts)[rel]
   items[suffix]={'archive_role':'old_results' if role=='r3' else 'e6_results','member':('work/scientific/' if role=='r3' else 'scientific/')+rel,**{k:p[k] for k in ('bytes','sha256')},'recovered_path':str(REC/role/rel)}
   if role=='e6':restored.append(save(REC/role/rel,raw(ez,'scientific/'+rel,p)))
  policies[role]=items
 rows.append({'ordinal':ordinal,'case_id':caseid,'source_group':c['source_group'],'stratum':c['stratum'],'states':c['states'],'root':c['root'],'public_id':c['public_id'],'original_exposure':c['original_exposure'],
  'world':{'archive_role':'old_preparation','nested_archive_member':'INPUTS_FROZEN.zip',**c['world'],'recovered_path':world_copy['path'],'contains_by_original_producer_schema':['states','masks','public','root','raw_laws.independent','raw_laws.learned']},
  'policies':policies,'e6_H48_identity_member':'scientific/'+hn,'r3_forward_pin':old_artifacts[prefix+'/reference_r3_FORWARD.f64le']})
provenance=[{'archive_role':'old_preparation','nested_archive_member':'INPUTS_FROZEN.zip','member':n,**{k:p[k] for k in ('bytes','sha256')},'origin':p['origin']} for n,p in inventory.items() if n.startswith('provenance/')]
bz.close()
for z in zips.values():z.close()
seen=set();tar_members=0;verified_bytes=0
with tarfile.open(archives['old_results']['path'],'r|xz') as t:
 for m in t:
  tar_members+=1
  if m.name not in expected_tar:continue
  need(m.isfile() and m.name not in seen,'unique regular R3 member')
  b=t.extractfile(m).read();match(b,expected_tar[m.name],'original R3 bytes '+m.name)
  seen.add(m.name);verified_bytes+=len(b)
  if not m.name.endswith('_FORWARD.f64le'):restored.append(save(REC/'r3'/m.name.removeprefix('work/scientific/'),b))
need(seen==set(expected_tar) and len(seen)==708,'all177 R3 actions/two VALUES/forward originals')
need(tar_members==2905 and len(restored)==1239,'complete selected byte restoration')
summary={
 'schema':'wsp.fixed177.envelope.source-and-byte-provenance-audit.v1','status':'ALL_REQUIRED_ORIGINAL_BYTES_LOCATED_AND_BOUND',
 'scope':'Archive/hash/manifest/producer-source audit only; no world/value numerical decoding, Bellman substitution, policy scan, or optimization.',
 'archive_sources':archives,'nested_input_bundle':{'archive_role':'old_preparation','member':'INPUTS_FROZEN.zip',**pin(bundle_bytes)},
 'input_inventory_members_verified':len(input_pins),'input_inventory_bytes_verified':sum(p['bytes'] for p in input_pins),
 'original_binding_to_ai395_differing_keys':binding_diff,'same_bundle_bytes':True,'old_and_e6_parent_entry_scientific_success_bound':True,
 'same177_cases_world_state_order_bound':True,'cases':len(rows),'states_metadata':binding['states'],'cohort_metadata':binding['cohort_counts'],
 'r3_tar_members_verified':len(seen),'r3_tar_bytes_verified':verified_bytes,'recovered_essential_files':len(restored),'recovered_essential_bytes':sum(p['bytes'] for p in restored),
 'all_world_and_value_vectors_remain_opaque_original_compressed_bytes':True,'new_Fraction_parses':0,'new_law_normalizations':0,'new_Bellman_rows':0,'new_DP':0,'new_Actor':0,'new_training':0,'new_native':0,'new_candidate':0,
 'Fresh6_read':False,'source_groups_distinct_law_provenance':True,'evaluation_law_claimed_candidate_own':False,
 'baseline_source':'Completed same-profile original R3 values/actions, not the older NPZ/VALUES historical slots in INPUTS_FROZEN.zip.',
 'future_envelope_requires_separate_frozen_numerical_protocol':True,'existing_177_scientific_rejections_unchanged':True,
 'unresolved_required_byte_sources':[],
 'not_established_here':['fresh Bellman residual equality','new policy feasibility or synthesis','two-law envelope/action-set values','root gain','global NDU including costs or changed law','new deployment admission']}
jsave('ARCHIVE_SOURCES.json',archives)
jsave('ORIGINAL_INPUT_MEMBER_PINS.json',input_pins)
jsave('ALL177_REQUIRED_INPUT_LOCATORS.private.json',{'schema':'wsp.fixed177.required-input-locators.v1','rows':rows,'source_groups_distinct_law_provenance':True})
jsave('ORIGINAL_LAW_PROVENANCE_LOCATORS.private.json',{'files':provenance,'original_three_models':binding['models'],'note':'The raw laws are frozen per case; parent/source-group identities are not conflated.'})
jsave('RECOVERED_ESSENTIAL_FILE_PINS.private.json',restored)
jsave('SOURCE_AND_CONTROL_ORIGINAL_PINS.json',{'sources':sources,'controls':controls})
jsave('RESULT_SOURCE_AND_BYTE_AUDIT.json',summary)
print(json.dumps(summary,ensure_ascii=False))
