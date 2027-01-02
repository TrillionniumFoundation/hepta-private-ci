#!/usr/bin/env python3
"""HOST-only exact-source public additions; never signs, installs or contacts the phone."""
from pathlib import Path
import json,hashlib
R=Path('/home/qq/hepta-razr-daf91a-20261231/release022');D=Path(__file__).resolve().parent
PREFIX='tools/hcsn/mobile_razr_20261227/candidates/'
BASE='e930655ae40db71f50e6ddbafc0f45563ea6596f'
def ref(p):
 p=Path(p);b=p.read_bytes();return {'path':str(p),'bytes':len(b),'sha256':hashlib.sha256(b).hexdigest()}
def check(p,h):
 p=Path(p);assert p.resolve()==p and not p.is_symlink();assert ref(p)['sha256']==h,str(p);return p
def load(p,h):return json.loads(check(p,h).read_text())
def save(p,v):
 with p.open('x',encoding='utf-8') as f:json.dump(v,f,ensure_ascii=False,indent=2,sort_keys=True);f.write('\n')
bp=check(R/'publication023-024-final-r1/PUBLICATION-TREE-ELEMENTS.json','551ccce1111a9dc7e1f85e722858bfa9c76db557fe8e57be6621995fa125f86a')
base=json.loads(bp.read_text());assert len(base)==97
inventory=load(R/'publication023-024-final-r1/PUBLICATION-INVENTORY.json','c4a6c2b4d3b795615297cac44efd98d4426fa5ecf4ebaf4cd3d38f091ccd2d8a')
index={x['path']:x['source'] for x in inventory['files']}
for row in base:
 r=index[row['path']];p=check(r['path'],r['sha256']);assert ref(p)==r and p.read_bytes()==row['content'].encode()
additions=[];sources=[]
def add(dest,p,role):
 raw=Path(p).read_bytes();text=raw.decode();dest=PREFIX+dest
 assert dest not in {x['path'] for x in base+additions}
 assert not any(x in text for x in ['-----BEGIN '+'PRIVATE KEY-----','-----BEGIN RSA '+'PRIVATE KEY-----','github'+'_pat_','gh'+'p_'])
 additions.append({'path':dest,'mode':'100644','type':'blob','content':text})
 sources.append({'destination':dest,'source':ref(p),'role':role})
pins={
'023':['76768cec3ddb0f77fd26a7796614356d29d017ac4df972894ffeeba36c16880b','d63276ba120de2b09a8d2418260a19a641224156f7e81af5e843461a1d7c682a','1bca3754197e2d455963046eafb958eeaac4edb1d651bacd4d7697b83e052b68','d0b2b66cad123173f3845fc96149877338601879a984503524b52bf21221e784','0819ff82fd870a747b0cfffb108949f86cd1ad3596b129e1f25e9a5948bcd7b2','432cdc1784c0c0c6df84bc8063ac8d05ba04e7d4d086d894c230fdc30a825827','b10072d7f3c02d81dfeb2040a232615b8e87b5c64bfb99d695771661045ef816'],
'024':['ff1ab845b70aed09f03a91493995223b4b067ee4c6f63f527eb8241f198f86e6','c0cedfff346698a359764610ea28bf4bc7643e92c06e839d27b75b1997be6d6c','104c1d6ff0ee5366130a8c3336f04904b35ee371d6acc4561eb170e8f57802bb','be994901a077d10b966bbef2f0e90cf4131b5d0a7a5b288660a1b8890af885b3','b35e1ba99d63a85b20759c9b8c382c584f7299432cfdcd6157164a4feec4010d','819bba5c63c78552af859aaa5d4edffb71f8b1a100f5fe860dc9cf052970a73b','56b40c184cb397961fa8bc7400fd8ab257d6a973786dec3ab44b1a657d8cf14b']}
sf='passed signed signer_invocations original_payload_unchanged no_internet_permission credential_values_exported automatic_retry source_recipe_executed phone_operations certificate_sha256 business_phone_qualified'.split()
inf='passed preflight_passed installed install_attempted mode install_outcome runtime_config_preserved accessibility_settings_preserved other_preferences_preserved main_screen_observation_preserved runtime_migrated runtime_migration_attempted package_data_cleared automatic_retry android_inputs activity_launches task_deletions old_model_files_deleted business_phone_qualified in_memory_model_slot_directly_observed old_llm_retirement_device_e2e'.split()
for v,pp in pins.items():
 rd=R/('release568766'+v+'-r1')
 paths=[R/('sign_hcsn_candidate'+v+'.py'),R/('install_hcsn_candidate'+v+'.py'),rd/'sign-r1/RESULT.json',rd/'install-once-r1/RESULT.json',rd/'SIGNING-INPUT.json',rd/'INSTALL-BINDING.json']
 paths=[check(p,h) for p,h in zip(paths,pp)]
 s=json.loads(paths[2].read_text());i=json.loads(paths[3].read_text())
 apk=check(s['actual_signed_apk']['path'],pp[6])
 assert s['passed'] and s['signed'] and s['signer_invocations']==1 and s['original_payload_unchanged'] and s['no_internet_permission']
 assert not s['credential_values_exported'] and not s['automatic_retry'] and s['phone_operations']==0
 assert i['passed'] and i['preflight_passed'] and i['installed'] and i['install_attempted'] and i['signed_apk']['sha256']==pp[6]
 assert i['mode']=='install-once' and i['install_outcome']=='PACKAGE_IDENTITY_OBSERVED'
 for k in 'runtime_config_preserved accessibility_settings_preserved other_preferences_preserved main_screen_observation_preserved'.split():assert i[k] is True
 for k in 'runtime_migrated runtime_migration_attempted package_data_cleared automatic_retry'.split():assert i[k] is False
 for k in 'android_inputs activity_launches task_deletions old_model_files_deleted'.split():assert i[k]==0
 out=D/('RELEASE-'+v+'-PUBLIC-SUMMARY.json')
 save(out,{'schema':'hepta'+v+'.actual-single-sign-install-public-summary.v1','passed':True,'version_code':int('568766'+v),'signed_apk':ref(apk),'signer':ref(paths[0]),'installer':ref(paths[1]),'private_original_receipt_references':{k:ref(p) for k,p in zip(['sign_result','install_result','signing_input','install_binding'],paths[2:])},'signing':{k:s[k] for k in sf},'installation':{k:i[k] for k in inf},'scope':'Once-only signing and observed package upgrade; these original reports do not establish app business goals or retirement.','private_key_values_exported':False,'raw_private_device_census_exported':False,'configuration_values_exported':False,'phone_operations_by_summary_builder':0})
 add(v+'/release/'+paths[0].name,paths[0],'actual signer source')
 add(v+'/release/'+paths[1].name,paths[1],'actual installer source')
 add(v+'/release/ACTUAL-SIGN-INSTALL-SUMMARY.json',out,'selected original receipt facts and hashes')
cp=check(R/'read_mobi048_recovery024.py','2d162b536aa39c3a2249dc1036fa7ad3c64bd44cf35d272df72eeb32550385a1')
crp=check(R/'mobi048-recovery024-original-records-r1/RESULT.json','09f1f9563d7b5df0dcc652b95f9baab07770a45b72b4410b644dfbde6221265d')
rrp=check(R/'mobi048-recovery024-host-replay-r2/replay-r1/RESULT.json','1cb81b1e0d3d65176475a61f490a6e91e2702c15b2734ebe01d5d111d9d52788')
cr=json.loads(crp.read_text());rr=json.loads(rrp.read_text())
assert cr['passed'] and cr['phone_writes']==cr['phone_inputs']==cr['activity_launches']==0 and cr['current_sidecars_and_pending_barriers_absent']
assert rr['passed'] and rr['phone_operations']==0 and not rr['inputs_rewritten'] and rr['historical_native_cleanup']=='unknown' and not rr['live_current_process_absence_claimed']
rp=D/'RECOVERY-COLLECTOR-PUBLIC-SUMMARY.json'
save(rp,{'schema':'hepta024.actual-original-recovery-collector-public-summary.v1','passed':True,'collector_source':ref(cp),'private_original_collection':ref(crp),'original_class_replay':ref(rrp),'collection_phone_writes':0,'collection_phone_inputs':0,'collection_activity_launches':0,'current_sidecars_and_pending_barriers_absent_at_collection':True,'original_native_archive_ready_quiescence_and_idle_replay_passed':True,'historical_native_cleanup':'unknown','inputs_rewritten':False,'live_current_process_absence_claimed_by_host_replay':False,'later_cold_startup_pass_claimed':False,'required_retained_dependencies':['current mobi048 idle recovery journal','entire linked mobi048-acknowledgements transaction directory'],'raw_private_recovery_records_exported':False})
add('024/recovery/read_mobi048_recovery024.py',cp,'actual read-only collector source')
add('024/recovery/COLLECTOR-ORIGINAL-RECORD-SUMMARY.json',rp,'collector and original-class replay evidence pins')
np=check(R/'npu024-current-task-public-summary-r3/PUBLIC-SUMMARY.json','187a7460f3ed4c6c97af4e6de6dd16e78cc8501440af3f40e836d1190ecb1a22')
ns=check(R/'npu024-current-task-public-summary-r3/summarize_npu024.py','8d25f0e0ee110fc684052343ea1b72916d64586890d9794bb4eb3213a39a8b20')
nv=json.loads(np.read_text());assert nv['passed'] and not nv['raw_private_observations_included'] and nv['phone_operations_by_summarizer']==0
add('024/device/npu-notally/summarize_npu024.py',ns,'read-only exact current-task summary source')
add('024/device/npu-notally/ACTUAL-NPU-TASK-SUMMARY.json',np,'current task NPU execution, goal, cleanup and boundary evidence')
readme=D/'ACTUAL-EVIDENCE-ADDITIONS.md'
readme.write_text('''# Actual release and NPU024 evidence additions

These additions follow the 97-file publication at e930655ae40db71f50e6ddbafc0f45563ea6596f. Those original 97 contents are unchanged.

The 023/024 signer and installer files are the exact sources used. Summaries retain original receipt hashes and observed single invocation, package identity, runtime/preferences/accessibility/main-screen preservation gates. Credentials and raw private device census records are excluded. Signing or installation alone is not business qualification.

The actual recovery collector supplements the already published production-class replay. Original READY/archive/quiescence and idle predicates passed on the collected bytes. Historical native cleanup remains unknown; current linked idle journal and the entire acknowledgement archive remain cold-start dependencies. No later cold-start pass is claimed.

One current NPU024 NotallyX task ran on owned helper display 1028 and business display 1029: 12 business NPU forwards, one additional readiness probe, six numeric decisions, five accepted typed children, four typed-effect state commits and one terminal-goal commit. Fresh owned AX title/body hashes matched after save, leave and unique-title reopen. Native and business cleanup plus the later independent outer-helper release passed. QNN accelerator event 3004 timings are reported without summing nested events. CPU fallback, GPU inference, old-LLM inference and external model requests were absent in this task.

This is a locally authored and weight-edited 4092-parameter checkpoint with 32 inputs, 64 state values and 28 heads. It does not establish general-language-model ability, all-app completion, universal numerical bounds or sustained hardware throughput. Text contents and raw observations remain private; exact source hashes are retained.
''',encoding='utf-8')
add('024/release/ACTUAL-EVIDENCE-ADDITIONS.md',readme,'scope and evidence interpretation')
add('024/release/build_actual_evidence_publication.py',__file__,'HOST-only exact-source publication builder')
mp=D/'PUBLICATION-DELTA-MAP.json'
save(mp,{'schema':'hepta023-024.actual-evidence-publication-delta.v1','pass':True,'base_commit':BASE,'base_tree_bundle':ref(bp),'base_file_count':97,'files':sources.copy(),'raw_private_phone_observations_included':False,'private_key_values_exported':False,'all_content_matches_reviewed_source_bytes':True,'phone_operations':0,'published':False})
add('024/release/PUBLICATION-DELTA-MAP.json',mp,'incremental source mapping')
assert len(additions)==13
save(D/'DELTA-TREE-ELEMENTS.json',additions)
save(D/'PUBLICATION-TREE-ELEMENTS.json',base+additions)
save(D/'PUBLICATION-INVENTORY.json',{'schema':'hepta023-024.actual-evidence-publication-inventory.v1','pass':True,'base_commit':BASE,'parent':ref(bp),'unchanged_base_files':97,'new_files':13,'file_count':110,'files':inventory['files']+[{'path':x['destination'],'mode':'100644','type':'blob','bytes':x['source']['bytes'],'sha256':x['source']['sha256'],'source':x['source']} for x in sources],'all_content_matches_reviewed_source_bytes':True,'raw_private_phone_observations_included':False,'phone_operations':0,'published':False})
print(json.dumps({'passed':True,'base_commit':BASE,'unchanged_base_files':97,'new_files':13,'delta_tree':ref(D/'DELTA-TREE-ELEMENTS.json'),'full_tree':ref(D/'PUBLICATION-TREE-ELEMENTS.json'),'inventory':ref(D/'PUBLICATION-INVENTORY.json'),'delta_map':ref(mp),'builder':ref(__file__),'npu_summary':ref(np)},ensure_ascii=False),flush=True)
