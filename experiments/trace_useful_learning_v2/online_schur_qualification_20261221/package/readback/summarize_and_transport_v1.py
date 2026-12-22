import pathlib,json,hashlib,tarfile,time
task=pathlib.Path('/home/qian-qi/hepta-online-schur-qualification-d01ae8c518bc-v1')
root=task/'execution-bundle-v1';out=root/'execution-v1';readback=task/'readback-v1'
m=json.loads((out/'OUTPUT_MANIFEST.json').read_bytes())
for row in m['files']:
 p=out/row['path'];b=p.read_bytes()
 if len(b)!=row['bytes'] or hashlib.sha256(b).hexdigest()!=row['sha256']:raise ValueError(row['path'])
rb=json.loads((readback/'READBACK.json').read_bytes())
if rb['status']!='passed_readback' or not all(x['passed'] for x in rb['checks']):raise ValueError('readback')
stages=json.loads((out/'STAGES.json').read_bytes());groups={};rejections=[]
def category(label):
 if '.reject_' in label or '.charge_guard' in label:return 'expected_rejections'
 if '.prior_' in label:return 'prior_controls'
 if '.weighted_' in label:return 'weighted_controls'
 if label.endswith('.faces'):return 'four_faces'
 if '.keep_shard' in label or '.held_shard' in label:return 'initial_row_moments'
 if '.remove' in label:return 'rank_remove'
 if '.append' in label:return 'rank_append'
 if '.rebase' in label:return 'coordinate_rebase_and_reference'
 if '.batch' in label:return 'woodbury'
 if '.merge' in label:return 'raw_moment_merge'
 if '_factor' in label:return 'initial_reductions'
 return 'other'
for s in stages:
 g=groups.setdefault(category(s['label']),{'stages':0,'cpu_seconds':0.,'wall_seconds':0.,'arithmetic_attempts':0})
 g['stages']+=1;g['cpu_seconds']+=s['cpu_seconds'];g['wall_seconds']+=s['wall_seconds'];g['arithmetic_attempts']+=s['arithmetic_attempts']
 if s['status']!='ok':rejections.append(s)
summary={'source':'original execution-v1/STAGES.json','stages_sha256':hashlib.sha256((out/'STAGES.json').read_bytes()).hexdigest(),'status_counts':{k:sum(s['status']==k for s in stages) for k in sorted({s['status'] for s in stages})},'groups':groups,'all_non_ok_stages':rejections,'readback_checks':len(rb['checks']),'readback_cpu_seconds':rb['cpu_seconds'],'baseline_serialization':rb['summary'].get('baseline_serialization'),'output_bytes':rb['summary']['output_bytes'],'no_model_or_solver_execution':True,'cost_groups_are_saved_measurements_not_speed_estimates':True}
(readback/'STAGE_SUMMARY.json').open('x').write(json.dumps(summary,sort_keys=True,indent=2)+'\n')
transport=task/'result-transport-v1';transport.mkdir(exist_ok=False)
rows=[]
def rec(p,rel):
 b=p.read_bytes();return {'path':rel,'bytes':len(b),'sha256':hashlib.sha256(b).hexdigest()}
for p in sorted(out.rglob('*')):
 if p.is_file():rows.append(rec(p,'execution-v1/'+str(p.relative_to(out))))
for name in ('READBACK.json','STAGE_SUMMARY.json'):rows.append(rec(readback/name,'readback/'+name))
manifest={'files':rows,'file_count':len(rows),'science_job':'1a29e90df19-d253-b800','all_bytes':sum(r['bytes'] for r in rows),'native_model_calls':0}
(transport/'TRANSPORT_MANIFEST.json').open('x').write(json.dumps(manifest,sort_keys=True,indent=2)+'\n')
archive=transport/'ONLINE_SCHUR_RESULTS_V1.tar.gz'
with archive.open('xb') as raw:
 with tarfile.open(fileobj=raw,mode='w:gz') as t:
  for r in rows:
   p=(out/r['path'][len('execution-v1/'):]) if r['path'].startswith('execution-v1/') else readback/r['path'][len('readback/'):]
   t.add(p,arcname=r['path'],recursive=False)
  t.add(transport/'TRANSPORT_MANIFEST.json',arcname='TRANSPORT_MANIFEST.json',recursive=False)
b=archive.read_bytes();receipt={'archive':str(archive),'bytes':len(b),'sha256':hashlib.sha256(b).hexdigest(),'files':len(rows)+1,'summary':summary}
(transport/'TRANSPORT_RECEIPT.json').open('x').write(json.dumps(receipt,sort_keys=True,indent=2)+'\n')
print(json.dumps({k:v for k,v in receipt.items() if k!='summary'}))
