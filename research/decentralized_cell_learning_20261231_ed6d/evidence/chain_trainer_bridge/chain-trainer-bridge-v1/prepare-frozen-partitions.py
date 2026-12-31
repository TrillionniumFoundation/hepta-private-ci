import pathlib,sys,json,subprocess
repo=pathlib.Path('/home/qian-qi/work/chain-decentral-native-ed6d/repository')
r=subprocess.run(['/usr/bin/bash','scripts/project-preflight.sh','--dev'],cwd=repo,capture_output=True,text=True);print(r.stdout);print(r.stderr)
if r.returncode:raise SystemExit(r.returncode)
sys.path.insert(0,str(repo/'scripts'))
import dev_native_head_evaluation as native
import dev_native_head_partitions_v2 as part
base=repo.parent/'trainer-bridge-v1';base.mkdir(mode=0o700,exist_ok=False)
frozen=base/'frozen';frozen.mkdir(mode=0o700);pd=frozen/'partitions';pd.mkdir(mode=0o700)
Q=native.Q24
parent={'cell_id':'cell:qr-v2-functional','generation':1,'encoder_digest':native.sha(b'controlled-two-integer-supplied-features-v1'),'head_digest':'1'*64,'input_width':2,'action_width':2,'action_ids':['read','search'],'weights_q24':[0,0,0,0,Q//4,-Q//8,0,0],'bias_q24':[Q//32,0,Q//2,Q//16],'abstain_threshold_q24':Q//8}
parent['head_digest']=native.head_digest(parent);native.validate_head(parent)
points={'training':[(x,y) for x in [-3,-1,1,3] for y in [-2,2]],'calibration':[],'future':[(-4,-3),(-2,1),(-1,4),(1,-4),(2,-1),(4,3)],'retention':[(-5,-4),(-2,3),(2,-5),(5,4)],'next_use':[(-6,0),(-2,-3),(2,3),(6,0)]}
manifest={'schema':part.SCHEMA,'partitions':{}}
for role in part.ROLES:
 rows=[]
 for i,(x,y) in enumerate(points[role]):
  features=[x*Q,y*Q];label='read' if x<0 else 'search'
  rows.append({'task_id':f'qrfit-v1:{role}:task:{i}','cluster_id':f'qrfit-v1:{role}:controlled-grid','source_event_sha256':native.sha(f'controlled-qrfit-v1/{role}/event/{i}/{x}/{y}'.encode()),'outcome_receipt_sha256':native.sha(f'controlled-qrfit-v1/{role}/outcome/{i}/{label}'.encode()),'features_q24':features,'feature_digest':native.feature_digest(features),'expected_action_id':label})
 raw=b''.join(native.canonical(row)+bytes([10]) for row in rows);(pd/(role+'.jsonl')).write_bytes(raw)
 manifest['partitions'][role]={'sha256':native.sha(raw),'bytes':len(raw),'rows':len(rows)}
(frozen/'parent.json').write_bytes(native.canonical(parent)+bytes([10]))
(frozen/'partition-set.json').write_bytes(native.canonical(manifest)+bytes([10]))
pins={name:native.sha(('controlled-qrfit-v1/'+name+'/supplied-q24-two-integer-features').encode()) for name in native.PINS}
(frozen/'semantic-pins.json').write_bytes(native.canonical(pins)+bytes([10]))
snapshot=part.read_partitions(pd,manifest,2,['read','search'])
record={'schema':'controlled-qrfit-v1-frozen-partitions','chain_wrapper_commit':'264ee88493062598a507d50c68f8c590554a4cf8','counts':{role:len(snapshot.rows(role)) for role in part.ROLES},'data_kind':'authored-synthetic-two-class-functional-control','label_rule':'read iff first supplied integer feature is negative; otherwise search','feature_encoding':'two integer coordinates multiplied by Q24; supplied features, no learned encoder','training_targets':'centered one-hot action scores; not teacher logits','training_process_has_not_run':True,'training_input_roster':['partitions/training.jsonl','parent.json','trainer-contract.json'],'training_lineage_verified':False,'independent_users':False,'production_activation':False,'parent_sha256':native.sha((frozen/'parent.json').read_bytes()),'partition_set_sha256':native.sha((frozen/'partition-set.json').read_bytes()),'partition_digests':manifest['partitions']}
(frozen/'FREEZE.json').write_bytes(native.canonical(record)+bytes([10]))
print(json.dumps({'directory':str(frozen),'parent_sha256':record['parent_sha256'],'partition_set_sha256':record['partition_set_sha256'],'counts':record['counts'],'training_sha256':manifest['partitions']['training']['sha256']},indent=2))
