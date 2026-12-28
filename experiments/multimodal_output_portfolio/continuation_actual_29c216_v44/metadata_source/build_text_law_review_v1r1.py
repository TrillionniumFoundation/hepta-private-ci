from pathlib import Path
import hashlib,json
P=Path(__file__).resolve().parent;BASE=P.parent;R='/home/qian-qi/HeptaRuntimeTasks/ndu-text-output-law-29c21622-v1r1'
def pin(path,raw):return {'path':path,'bytes':len(raw),'sha256':hashlib.sha256(raw).hexdigest()}
review=json.loads((P/'prepared_originals/prepared_metadata/ROOT_REVIEW.template.json').read_bytes());binding=json.loads((P/'prepared_originals/prepared_metadata/DRAFT_BINDING.json').read_bytes())
identity=hashlib.sha256(json.dumps({k:v for k,v in binding.items()if k!='root_review'},sort_keys=True,separators=(',',':'),allow_nan=False).encode()).hexdigest();assert identity==review['input_identity']=='2a033018ab0877840e080a1ee6f0dfb8ed2cdd895404f2a8fe3c85e58c3956fc'
evidence=[]
for u in ('02','03'):
 q=BASE/'root_v5_execution'/u;intent=json.loads((q/'ADMIT_INTENT.json').read_bytes());evidence.extend(intent['actual']['normal'][x]for x in ('request','start','status','logs'));evidence.append(intent['actual']['receipt']);evidence.append(intent['actual']['unit_binding'])
 actual=(q/'ADMIT_RESULT.original.json').read_bytes();admitted=json.loads(actual);assert admitted['passed'] and admitted['action']=='admit' and admitted['scientific_calls']==0
 rq=json.loads((q/'ADMIT_NORMAL_REQUEST.json').read_bytes());out=rq['args'][rq['args'].index('--output')+1];evidence.append(pin(out+'/RESULT.json',actual))
observation=json.loads((P/'prepared_originals/RESULT.json').read_bytes());resources=json.loads((P/'prepared_originals/RESOURCES.json').read_bytes())
assert observation['passed'] and resources['free_disk_bytes']>=64<<30 and resources['memory_bytes']['MemAvailable']>=16<<30
evidence.extend([observation['environment'],observation['resources'],binding['native_compatibility'],binding['parent_point_binding'],resources['source_install_result']])
peer=(BASE/'runtime_hia/text_law_retention_peer_v1/REVIEW_ZH.md').read_bytes();assert len(peer)==10366 and hashlib.sha256(peer).hexdigest()=='b7ac73c5aadeb3994397a2b096e1076717aa757c384d160d04f7f029b2b53e9f'
peer_pin=pin(R+'/ROOT_PEER_REVIEW_ZH.md',peer);evidence.append(peer_pin)
failed_normal=(BASE/'root_B_execution/ACTUAL_TERMINAL_NORMAL.original.json').read_bytes()
assert len(failed_normal)==15477 and hashlib.sha256(failed_normal).hexdigest()=='a07c685cb5f914590461eb75556c9b66be684989332e26ea484b93dcc0accca9'
failed_normal_pin=pin(R+'/PREVIOUS_FAILED_ACTUAL_NORMAL.original.json',failed_normal);evidence.append(failed_normal_pin)
evidence.append({'path':'/home/qian-qi/HeptaRuntimeTasks/ndu-text-output-law-29c21622-v1/first_actual_v1/RECEIPT.json','bytes':3443,'sha256':'ee5106436a4068453c002e1093cd8f6cfe488d326bd7d71ed17d9b2464e6a5b4'})
flags=('source_review_passed','both_actual_F_normals_archives_and_originals_admitted','actual_provider_source_and_environment_admitted','new_current_environment_resources_admitted','actual_native_worker_compatibility_admitted','old_exposed_three_exports_after_new144_authorized','same_key_attempts_reconciled')
review.update({k:True for k in flags});review['evidence']=evidence
assert review['global_first_run_assertion'] is None and review['new_targets_authorized'] is False and 8<=len(evidence)<=64 and sum(x['bytes']for x in evidence)<=16<<20
raw=(json.dumps(review,sort_keys=True,indent=2,allow_nan=False)+'\n').encode();rp=pin(R+'/ROOT_REVIEW.json',raw);(P/'ROOT_REVIEW.json').write_bytes(raw)
packet={'files':[dict(peer_pin,text=peer.decode()),dict(failed_normal_pin,text=failed_normal.decode()),dict(rp,text=raw.decode())]};(P/'FINALIZE_PACKET.json').write_text(json.dumps(packet,sort_keys=True,separators=(',',':'),ensure_ascii=False))
spec=observation['metadata_spec'];rq={'host':'desktop','executable':'/usr/bin/python3','args':['-I','-B','-u',R+'/source/executor/make_request.py','--mode','finalize','--spec',spec['path'],'--spec-sha',spec['sha256'],'--review',rp['path'],'--review-sha',rp['sha256'],'--output',R+'/finalized_metadata_v1r1'],'cwd':R,'idempotency_key':'ndu-text-output-law-finalize-metadata-29c21622-v1r1','timeout_seconds':150,'memory_max_bytes':512<<20,'cpu_quota_percent':100,'nice':15};(P/'FINALIZE_NORMAL_REQUEST.json').write_text(json.dumps(rq,sort_keys=True,separators=(',',':')))
print(json.dumps({'root_review':rp,'peer':peer_pin,'evidence':len(evidence),'evidence_bytes':sum(x['bytes']for x in evidence),'input_identity':identity}))
