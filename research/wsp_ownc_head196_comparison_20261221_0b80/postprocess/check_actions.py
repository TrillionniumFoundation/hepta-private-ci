from pathlib import Path
import json,hashlib,time,os
started=time.monotonic();cpu=time.process_time()
r=Path('/home/qian-qi/wsp0b80-ownc-head196-continuation-v3');out=Path('/home/qian-qi/wsp0b80-ownc-head196-v3-postprocess-20261221')
def rd(p,sha=None):
 b=p.read_bytes()
 if sha:assert hashlib.sha256(b).hexdigest()==sha
 return b
seal=json.loads(rd(r/'applied/SEALED_ACTIONS.json','71b01ce92212853bec8efe2e10c2a841cb5ac92e4d26c7d912f25477f2a2c92d'))
manifest=json.loads(rd(r/'INPUT_MANIFEST.json','9befdfc51df8ad9ddd74362041a842a6cb052589bd3742e742c4511d29da1368'))
arms=['direct_q147','direct_belief49','direct_joint196','pgd20','pgd100','pgd500','pgd2000'];groups={}
rows=[]
for c in manifest['cases']:
 actions={}
 for a in arms:
  n=c['output_name']+'/'+a+'_ACTIONS.u8';p=seal['actions'][n];b=rd(r/'applied'/n,p['sha256']);assert len(b)==p['bytes']==c['states'];actions[a]=b
 row={'output_name':c['output_name'],'group':c['group'],'states':c['states'],'disagreements':{a:sum(x!=y for x,y in zip(actions['direct_joint196'],actions[a])) for a in arms}}
 rows.append(row)
 for g in ['all',c['group']]:
  z=groups.setdefault(g,{'worlds':0,'states':0,'different_states':{a:0 for a in arms},'different_worlds':{a:0 for a in arms}});z['worlds']+=1;z['states']+=c['states']
  for a in arms:z['different_states'][a]+=row['disagreements'][a];z['different_worlds'][a]+=row['disagreements'][a]>0
result={'schema':'hepta.own-c-head196.saved-action-comparison.v1','compared_to':'direct_joint196','all_actual_bytes_sha_verified':True,'action_seal_sha256':hashlib.sha256(rd(r/'applied/SEALED_ACTIONS.json')).hexdigest(),'groups':groups,'rows':rows,'new_model_calls':0,'fit_steps':0,'DP':0,'cpu_seconds':time.process_time()-cpu,'wall_seconds':time.monotonic()-started}
b=(json.dumps(result,sort_keys=True,separators=(',',':'))+'\n').encode();p=out/'SAVED_ACTION_COMPARISON.json'
with p.open('xb') as f:f.write(b);f.flush();os.fsync(f.fileno())
print(json.dumps({'groups':groups,'bytes':len(b),'sha256':hashlib.sha256(b).hexdigest(),'CPU':result['cpu_seconds'],'wall':result['wall_seconds']}),flush=True)
