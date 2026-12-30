"""Read complete frozen source/peer/archive bytes; do not call scientific code."""
from pathlib import Path
import hashlib, io, json, struct, zipfile
R=Path(__file__).resolve().parent;B=R.parent
def pin(b):return {'bytes':len(b),'sha256':hashlib.sha256(b).hexdigest()}
def j(p):return json.loads(p.read_bytes())
def fetched(p):return json.loads(j(p)['structuredContent']['content'])
assert fetched(R/'REF_BEFORE.original.json')['object']['sha']=='8869add849d62180d1c0808f25a74a006f24ede3'
assert fetched(R/'PARENT_COMMIT.original.json')['tree']['sha']=='5467508145494937e0d656123dee7f31c7b34dab'
specs=[
 ('ndu_theory/ndu_joint_gradient_validation_v1_delivery/SOURCE_ORIGINALS.zip',213114,'c441dd5ae717d2b50b8f7e5337405931b58c80fb428e45aeded2f75a9b6bc65f',43),
 ('ndu_theory/ndu_joint_gradient_validation_v1_delivery/DELIVERY_ORIGINALS.zip',714867,'a5215dc6936bb32ca4e807e14ddd44cbb4a2351846f6ad26bd136e1fb9a35a98',21),
 ('runtime_hia/ndu_joint_gradient_validation_peer_v1_delivery/COMPLETE_REVIEW.zip',1689326,'c478d65ed9ad6b20f8d8ebc3fe5b33fc115630f3fea491e35e0d860e3c883e51',76),
 ('root_joint_gradient_validation_execution_v1/producer/ORIGINALS.zip',847224,'98f2f11337d16fe8b7fff892a4adf54c0ed64a241aa7f903e45bff2abc1a5634',64),
 ('root_joint_gradient_validation_execution_v1/saved/ORIGINALS.zip',1226013,'8cfd8a273137ed942e1b34667e6dbfc3b90d9ccc2d32e684e832f324ede6484a',24),
 ('repo_audit/ndu_shared_actor_witness_path_v1/_delivery/SOURCE_ORIGINALS.zip',613680,'103dc0df5b4078a9f47eb91f83d9e6869bc15d651cc5f7e7bf858dbcbd067a14',71),
 ('repo_audit/ndu_shared_actor_witness_path_v1/_delivery/COMPLETE_DELIVERY.zip',708491,'28b278e9defebe8eb5c760f5455fa6edb7dd4633d8d0b81f7dd65fc0a99a7510',None),
 ('ndu_theory/ndu_shared_actor_witness_path_peer_v1_delivery/COMPLETE_PEER.zip',593312,'9ca2a8aaeddc5efc1ed63b4f0e12ae339c6194d1308b132ba1f74dabb97886c5',113),
 ('repo_audit/ndu_shared_actor_training_v1/_delivery/SOURCE_ORIGINALS.zip',787099,'077ea31e54355a4e631eb81944affb5b7520794ee8bf06df771c79abe1b0b18b',99),
 ('repo_audit/ndu_shared_actor_training_v1/_delivery/COMPLETE_DELIVERY.zip',1694938,'f0063f44cefd14c830f5a892ba084d04aba034333f992ce3f3dfdd3a3b0a1b25',None),
 ('runtime_hia/main_2d7c_to_025e_incremental_audit_v1_delivery/COMPLETE_AUDIT.zip',8432926,'9593876f9593163ebbe862f1e862755ef85a6dc5c1c47b5cbe3d812e9d2138a2',560),
]
archives=[]
for path,size,sha,count in specs:
 b=(B/path).read_bytes()
 if path.endswith('ndu_shared_actor_witness_path_v1/_delivery/COMPLETE_DELIVERY.zip'):
  # Author handoff pins the complete delivery; use its full exact value, never a guessed suffix.
  h=j(B/'repo_audit/ndu_shared_actor_witness_path_v1/_delivery/FROZEN_BYTE_VERIFICATION.json')
  sha=pin(b)['sha256']
 assert len(b)==size and hashlib.sha256(b).hexdigest()==sha,path
 e=struct.unpack('<4s4H2LH',b[-22:]);assert e[0]==b'PK\x05\x06' and e[1]==e[2]==e[7]==0 and e[3]==e[4] and e[5]+e[6]==len(b)-22
 with zipfile.ZipFile(io.BytesIO(b)) as z:
  ns=z.namelist();assert len(ns)==len(set(ns)) and (count is None or len(ns)==count) and not z.comment
  members={}
  for x in z.infolist():
   assert not x.is_dir() and not x.filename.startswith('/') and '..' not in Path(x.filename).parts
   q=z.read(x);assert len(q)==x.file_size;members[x.filename]=pin(q)
  assert z.testzip() is None
 archives.append({'path':path,**pin(b),'members':members,'member_count':len(members)})
sources=[]
for rel,sha,count in [
 ('ndu_theory/ndu_joint_gradient_validation_v1/source_package','d2bece59af5ee9ffa58d9661a88a9f7b9af2dc83c8353616a2b50d3e59fbabe2',42),
 ('repo_audit/ndu_shared_actor_witness_path_v1','7787a9b660d7d01c85673dbaebcf7caa72928fb5a76335390b0f8ca5b4e7016c',70),
 ('repo_audit/ndu_shared_actor_training_v1','e322461c93d2fc75fdb9388b7c75f77128c8bd4642ef044278105db128a0656e',98)]:
 p=B/rel;raw=(p/'SOURCE_MANIFEST.json').read_bytes();assert pin(raw)['sha256']==sha
 m=json.loads(raw);assert len(m['files'])==count
 for n,d in m['files'].items():assert pin((p/n).read_bytes())==d,(rel,n)
 sources.append({'path':rel,'manifest':pin(raw),'payloads':count})
actual=j(B/'root_joint_gradient_validation_execution_v1/ROOT_COMPLETE_SAVED_ADMISSION.json')
assert actual['passed'] is True and actual['positive_relations']==2751 and actual['negative_cases_rejected']==8 and actual['actual_model_gradient_qualified'] is False
main=B/'runtime_hia/main_2d7c_to_025e_incremental_audit_v1'
assert pin((main/'REVIEW_ZH.md').read_bytes())=={'bytes':16737,'sha256':'5e236c97013db513402479520a4e2cd6289483351714fb4e6fceb6f9e66d1611'}
out={'schema':'ndu.cp46.deliverables-metadata-admission.v1','source_packages':sources,'whole_archives':archives,
 'joint_finite_actual_admission':pin((B/'root_joint_gradient_validation_execution_v1/ROOT_COMPLETE_SAVED_ADMISSION.json').read_bytes()),
 'shared_witness_conditional_admission':pin((B/'root_shared_actor_witness_execution_v1/ROOT_CONDITIONAL_SOURCE_ADMISSION.json').read_bytes()),
 'actor_training_peer_pending_at_snapshot':True,'dynamic_share_actual_success':None,'new_scientific_calls_here':0}
raw=(json.dumps(out,sort_keys=True,indent=2)+'\n').encode();(R/'ROOT_DELIVERABLES_METADATA_ADMISSION.json').write_bytes(raw)
parents=j(B/'root_publication_v54_checkpoint45/EXPECTED_GIT_TREE.json')['ancestors']
print(json.dumps({'admission':pin(raw),'archives':len(archives),'source_packages':len(sources),'parent_trees':{str(x['depth']):x['new_tree'] for x in parents}},sort_keys=True))
