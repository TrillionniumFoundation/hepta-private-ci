import os,sys,json,sqlite3,hashlib,stat,gzip,tarfile,io,time,resource
from pathlib import Path
from hepta.hia_agent_store import stable_read,MAX_ARTIFACT_BYTES
start=time.perf_counter();cpu=time.process_time();x=json.load(sys.stdin)
root=Path('/home/qian/hepta-hia-faa85-v4-c81-r1/worker-state-mac');art=root/'artifacts';out=Path('/home/qian/HeptaRuntimeTasks/pft-q32-c365e1a1-native-export-v1');out.mkdir(parents=True,exist_ok=True)
for p in [root,art,root/'state.sqlite3']:
 st=p.lstat();assert not p.is_symlink() and st.st_uid==os.geteuid() and not(st.st_mode&0o022)
c=sqlite3.connect('file:'+str(root/'state.sqlite3')+'?mode=ro',uri=True);c.row_factory=sqlite3.Row
rows=[];data_by_sha={};queue=list(x['refs']);seen=set()
while queue:
 item=queue.pop(0);ref=item['ref'];key=(item['name'],ref['id'])
 if key in seen:continue
 seen.add(key)
 row=c.execute('SELECT id,sha256,uri,kind,metadata FROM artifacts WHERE id=? AND sha256=? AND uri=?',(ref['id'],ref['sha256'],ref['uri'])).fetchone();assert row is not None
 raw=stable_read(art/row['sha256'],min(MAX_ARTIFACT_BYTES,16*1024*1024));assert hashlib.sha256(raw).hexdigest()==ref['sha256']
 data_by_sha[ref['sha256']]=raw;rows.append({'name':item['name'],'ref':ref,'kind':row['kind'],'bytes':len(raw)})
 if item['name'].endswith('/build_receipt'):
  b=json.loads(raw);queue.append({'name':item['name'].replace('build_receipt','object_artifact'),'ref':b['object_artifact']})
 if item['name'].endswith('/core_verification') or item['name'].endswith('/encoding_verification'):
  b=json.loads(raw)
  for j,ch in enumerate(b.get('checks',[])):
   for field in ['assumptions_artifact','evidence_artifact']:
    if isinstance(ch.get(field),dict) and 'uri' in ch[field]:queue.append({'name':item['name']+'/'+str(j)+'/'+field,'ref':ch[field]})
c.close()
manifest={'schema':'pft.hia.selected-immutable-artifacts.v1','method':'Read-only SQLite exact id/sha256/uri matching; original installed stable_read; SHA256 check for every original file; no original writes, no HIA execution, no credential export.','source_reader':'/home/qian/hepta-hia-faa85-v4-c81-r1/hepta/hepta/hia_agent_store.py','source_reader_sha256':hashlib.sha256(Path('/home/qian/hepta-hia-faa85-v4-c81-r1/hepta/hepta/hia_agent_store.py').read_bytes()).hexdigest(),'rows':rows,'unique_artifacts':len(data_by_sha),'uncompressed_bytes':sum(map(len,data_by_sha.values()))}
manifest_raw=(json.dumps(manifest,indent=2)+'\n').encode();(out/'ARTIFACT_MANIFEST.json').write_bytes(manifest_raw)
raw_tar=io.BytesIO()
with tarfile.open(fileobj=raw_tar,mode='w') as t:
 for name,raw in [('ARTIFACT_MANIFEST.json',manifest_raw)]+[('artifacts/'+sha+'.bin',v) for sha,v in sorted(data_by_sha.items())]:
  info=tarfile.TarInfo(name);info.size=len(raw);info.mtime=0;info.mode=0o600;t.addfile(info,io.BytesIO(raw))
compressed=gzip.compress(raw_tar.getvalue(),compresslevel=6,mtime=0);p=out/'NATIVE_ARTIFACTS.tar.gz';p.write_bytes(compressed)
cost={'schema':'pft.hia.readonly-collection-cost.v1','wall_seconds':time.perf_counter()-start,'process_cpu_seconds':time.process_time()-cpu,'scientific_execution':False,'archive':str(p),'archive_sha256':hashlib.sha256(compressed).hexdigest(),'archive_bytes':len(compressed),'manifest_sha256':hashlib.sha256(manifest_raw).hexdigest(),'unique_artifacts':len(data_by_sha),'raw_bytes':manifest['uncompressed_bytes']}
(out/'COLLECTION_COST.json').write_text(json.dumps(cost,indent=2)+'\n')
ins=[]
for i in range(5):
 mr=next(r for r in rows if r['name']==f'batch_{i}/measurements');w=next(r for r in rows if r['name']==f'batch_{i}/workload');m=json.loads(data_by_sha[mr['ref']['sha256']]);wl=json.loads(data_by_sha[w['ref']['sha256']]);ins.append({'batch':i,'measurement_bytes':mr['bytes'],'measurement_keys':list(m),'workload_keys':list(wl),'first_case':wl.get('cases',[None])[0],'planned_cases':m.get('planned_cases'),'reference_runs_keys':list(m.get('reference_runs',{})),'native_roles':list(m.get('native_runs',{})),'native_report_counts':{role:{k:v for k,v in z.get('normal',{}).get('report',{}).items() if k!='observations'} for role,z in m.get('native_runs',{}).items()},'reference_preview':str(m.get('reference_runs',{}))[:1600]})
print(json.dumps({'collection':cost,'inspection':ins}))