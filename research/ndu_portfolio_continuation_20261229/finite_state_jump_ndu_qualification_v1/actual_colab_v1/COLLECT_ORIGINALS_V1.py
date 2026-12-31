import hashlib,json,os,stat,sys,zipfile
from pathlib import Path
cfg=json.load(sys.stdin)
root=Path(cfg['output']);root.mkdir(exist_ok=False)
private=root/'private_route';private.mkdir(mode=0o700)
public=root/'public_review';public.mkdir()
retained=root/'retained_artifacts';retained.mkdir()
def identity(p):
 b=p.read_bytes();return {'path':str(p),'bytes':len(b),'sha256':hashlib.sha256(b).hexdigest()}
def put(p,b):
 p.parent.mkdir(parents=True,exist_ok=True)
 with p.open('xb') as f:f.write(b)
 return identity(p)
def save(p,x):return put(p,(json.dumps(x,ensure_ascii=False,sort_keys=True,indent=2)+'\n').encode())
def exact(p,row):
 z=identity(p);assert z['bytes']==row['bytes'] and z['sha256']==row['sha256'],str(p);return z
for name,text in cfg['private_phase_stdout'].items():
 p=private/name;put(p,text.encode());p.chmod(0o600)
safe=save(root/'PUBLIC_LIFECYCLE_V1.json',cfg['safe_lifecycle'])
before=[];copies=[]
for row in cfg['outputs']['files']:
 p=Path(row['path']);before.append(exact(p,row))
 q=retained/p.name;put(q,p.read_bytes());copies.append(exact(q,row))
for stream,row in cfg['outputs']['logs'].items():
 p=Path(row['path']);before.append(exact(p,row));q=retained/('provider_'+stream+'.log')
 put(q,p.read_bytes());copies.append(exact(q,row))
 assert row['bytes']<=8*1024*1024 and row['complete'] is True
manifest_path=retained/'delivery_manifest.json';M=json.loads(manifest_path.read_text())
assert M['schema']=='hepta.finite-jump-public-delivery.v1'
assert M['complete_tree_quiescent'] is True
assert M['own_bytes']==manifest_path.stat().st_size
expected={x['member']:x for x in M['originals']};assert len(expected)==len(M['originals'])
observed=[];seen=set()
for archive_name in ('finite_jump_results.zip','finite_jump_transport.zip'):
 archive=retained/archive_name
 assert archive.stat().st_size<=32*1024*1024
 with zipfile.ZipFile(archive) as z:
  assert len(z.infolist())<=512 and len(set(z.namelist()))==len(z.namelist())
  for member in z.infolist():
   rel=Path(member.filename)
   assert not rel.is_absolute() and '..' not in rel.parts and member.filename.isascii()
   assert not member.is_dir() and not stat.S_ISLNK(member.external_attr>>16)
   assert member.filename in expected and member.filename not in seen
   row=expected[member.filename];assert member.file_size==row['bytes']
   data=z.read(member);assert len(data)==row['bytes'] and hashlib.sha256(data).hexdigest()==row['sha256']
   dst=public/rel;pin=put(dst,data)
   observed.append({'member':member.filename,'archive':archive_name,**pin});seen.add(member.filename)
  assert z.testzip() is None
assert seen==set(expected)
artifact_total=sum(x['bytes'] for x in cfg['outputs']['files'])
collect_total=artifact_total+sum(x['bytes'] for x in cfg['outputs']['logs'].values())
assert artifact_total==M['returned_user_artifacts_including_manifest_bytes']<=40*1024*1024
assert collect_total<=64*1024*1024
assert M['worker_tree_bytes_including_originals_archives_and_manifest']<=80*1024*1024
assert M['scientific_original_bytes']<=24*1024*1024
assert all(x['bytes']<=3*1024*1024 for x in observed if x['member'].startswith('results/'))
assert all(identity(Path(x['path']))==x for x in before)
R=json.loads((public/'transport/RUN_RECEIPT.json').read_text())
Q=json.loads((public/'results/QUALIFICATION.json').read_text())
report={'schema':'hepta.finite-jump-collected-original-review.v1','artifact_identity_passed':True,
 'archives_crc_and_all_members_passed':True,'original_files_unchanged':True,'public_member_count':len(observed),
 'files':observed,'artifacts':copies,'safe_lifecycle':safe,'provider_submit_attempts':cfg['safe_lifecycle']['scientific_submit_attempts'],
 'release':cfg['safe_lifecycle']['release'],'scientific_passed':R['scientific_passed'],'scientific_exit_code':R.get('scientific_exit_code'),
 'qualification_passed':Q.get('passed'),'case_count':Q.get('case_count'),'work':Q.get('work'),'roundoff_bound':Q.get('roundoff_bound'),
 'complete_tree_quiescent':R['complete_tree_quiescent'],'source_unchanged':R['source_unchanged'],
 'returned_user_artifacts_bytes':artifact_total,'platform_log_bytes':collect_total-artifact_total,
 'collected_total_bytes':collect_total,'worker_originals_archives_manifest_bytes':M['worker_tree_bytes_including_originals_archives_and_manifest'],
 'capacity_scopes_distinguished':True,'new_scientific_executions':0}
rp=save(root/'ARTIFACT_REVIEW_V1.json',report)
summary={k:v for k,v in report.items() if k not in ('files','artifacts')}
summary.update({'artifact_review':rp,'qualification':identity(public/'results/QUALIFICATION.json'),'run_receipt':identity(public/'transport/RUN_RECEIPT.json'),'delivery_manifest':identity(manifest_path),'public_root':str(public)})
sp=save(root/'RESULT_SUMMARY_V1.json',summary)
print(json.dumps({'summary':sp,'artifact_review':rp,'scientific_passed':summary['scientific_passed'],'case_count':summary['case_count'],'public_members':len(observed),'collected_total_bytes':collect_total,'work':summary['work'],'qualification':summary['qualification'],'run_receipt':summary['run_receipt']}))
