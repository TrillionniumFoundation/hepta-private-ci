from pathlib import Path
from datetime import datetime, timezone
import base64, hashlib, json, os, resource, subprocess, tarfile, time
root=Path('/home/qian-qi/hepta-receiver-information-dcd208d0bfcd')
folder=root/'fit-attempt-01'
sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
seal_path=folder/'CANDIDATES.json';seal=json.loads(seal_path.read_text());seal_sha=sha(seal_path)
if set(seal)!={p.name for p in folder.iterdir() if p.is_file() and p.name!='CANDIDATES.json'}: raise RuntimeError('closure member set differs')
for name,digest in seal.items():
 if Path(name).name!=name or sha(folder/name)!=digest: raise RuntimeError('fit closure differs')
f=json.loads((folder/'FIT.json').read_text());e=json.loads((folder/'EXECUTION.json').read_text());outer=json.loads((root/'fit-attempt-01-outer/OUTER_EXECUTION.json').read_text())
expected={'instrumented_forward32':144,'canonical_forward32':0,'transcript_replay32':144,'drive_replay32':144,'instrumented_episodes':92160,'canonical_episodes':0,'transcript_replay_episodes':92160,'drive_replay_episodes':92160,'svd_decompositions':1152,'candidate_heads':1728,'candidate_predictions':3456}
if not f['complete'] or f['fresh_access'] or len(f['rows'])!=576 or len(f['selected'])!=576 or e['status']!='complete' or e['counts']!=expected or outer['exit_code']!=0: raise RuntimeError('fit completion/count mismatch')
guards=[json.loads(p.read_text()) for p in folder.glob('*_guard.json')]
if len(guards)!=144 or any(not g['all_bitwise'] or not all(g['checks'].values()) for g in guards): raise RuntimeError('development replay guard failure')
summary={'schema':'hepta.receiver-fit-completion.v1','source_commit':'35d9496f8ac5bf6a92db458d7eed7f0263a19159','qualification_commit':'53941f8814ba8ffc7279a2d01b2ddfc8940f5f0d','original_job':'1a24bd1c2e1-e37d-14092','complete':True,'fresh_started':False,'fit_manifest_sha256':seal_sha,'closure_members':len(seal),'basis_grids':len(f['rows']),'selected_heads':len(f['selected']),'unique_training_episodes':12288,'unique_validation_episodes':3072,'development_bitwise_checks':sum(len(g['checks']) for g in guards),'counts':e['counts'],'outer':outer,'raw_fit_bytes':sum(p.stat().st_size for p in folder.iterdir() if p.is_file())}
(root/'FIT_SUMMARY.json').write_text(json.dumps(summary,indent=2)+'\n')
print(json.dumps(summary),flush=True)
env=os.environ.copy();env.update({n:'1' for n in ('OPENBLAS_NUM_THREADS','OMP_NUM_THREADS','MKL_NUM_THREADS','NUMEXPR_NUM_THREADS')})
audit_output=root/'fit-readonly-audit-01'; audit_outer=root/'fit-readonly-audit-01-outer';audit_outer.mkdir(mode=0o700,exist_ok=False)
cmd=[str(root/'venv/bin/python'),str(root/'audit_fit_01.py'),'--fit',str(folder),'--expected-seal',seal_sha,'--output',str(audit_output)]
start=time.perf_counter();before=resource.getrusage(resource.RUSAGE_CHILDREN)
with (audit_outer/'STDOUT.log').open('xb') as out,(audit_outer/'STDERR.log').open('xb') as err:
 child=subprocess.run(cmd,env=env,stdout=out,stderr=err,check=False)
after=resource.getrusage(resource.RUSAGE_CHILDREN)
audit_receipt={'command':cmd,'exit_code':child.returncode,'wall_seconds_including_imports':time.perf_counter()-start,'user_seconds':after.ru_utime-before.ru_utime,'system_seconds':after.ru_stime-before.ru_stime,'max_rss_platform_units':after.ru_maxrss}
(audit_outer/'OUTER_EXECUTION.json').write_text(json.dumps(audit_receipt,indent=2)+'\n')
print(json.dumps({'audit_outer':audit_receipt}),flush=True)
publication=root/'fit-publication-01';publication.mkdir(mode=0o700,exist_ok=False)
groups={};assigned=set()
for seed in (65201,65203,65209,65311,65317,65323):
 for law in ('wide','late'):
  members=[p for p in sorted(folder.iterdir()) if p.is_file() and (p.name.startswith(f'{seed}_{law}_') or any(p.name.startswith(f'{seed}_{family}_{law}_') for family in ('frozen','program16_11')))]
  groups[f'fit-{seed}-{law}']=members
  for p in members:
   if p in assigned: raise RuntimeError('duplicate partition')
   assigned.add(p)
remaining=[p for p in sorted(folder.iterdir()) if p.is_file() and p not in assigned]
if len(assigned)+len(remaining)!=len(seal)+1: raise RuntimeError('archive partition incomplete')
groups['fit-shared']=remaining+sorted((root/'fit-attempt-01-outer').iterdir())+sorted(audit_outer.iterdir())+([p for p in sorted(audit_output.iterdir()) if p.is_file()] if audit_output.exists() else [])+[root/'FIT_SUMMARY.json',root/'audit_fit_01.py',root/'post-fit-01.py']
archives=[];archive_wall=time.perf_counter()
for group,paths in groups.items():
 archive=publication/(group+'.tar.xz')
 members={str(p.relative_to(root)):{'bytes':p.stat().st_size,'sha256':sha(p)} for p in paths if p.is_file()}
 start=time.perf_counter()
 with tarfile.open(archive,'w:xz',preset=6) as out:
  for name in members: out.add(root/name,arcname=name,recursive=False)
 for name,value in members.items():
  if sha(root/name)!=value['sha256']: raise RuntimeError('archived member changed')
 data=archive.read_bytes(); member_file=publication/(group+'.MEMBERS.json')
 member_file.write_text(json.dumps(members,indent=2)+'\n')
 transfer=publication/'transfer'/group;transfer.mkdir(mode=0o700,parents=True,exist_ok=False)
 count=0
 for offset in range(0,len(data),45000):
  (transfer/f'chunk-{count:04d}.b64').write_text(base64.b64encode(data[offset:offset+45000]).decode())
  count+=1
 row={'artifact':archive.name,'bytes':len(data),'sha256':hashlib.sha256(data).hexdigest(),'git_blob':hashlib.sha1(b'blob '+str(len(data)).encode()+b'\0'+data).hexdigest(),'member_manifest':member_file.name,'member_manifest_sha256':sha(member_file),'members':len(members),'compression_wall_seconds':time.perf_counter()-start,'transfer_prefix':str(transfer/'chunk-'),'transfer_chunks':count,'transfer_bytes_per_full_chunk':45000}
 archives.append(row);print(json.dumps({'archived':group,'bytes':len(data),'members':len(members),'chunks':count}),flush=True)
for name,value in seal.items():
 if sha(folder/name)!=value: raise RuntimeError('sealed input changed during audit/archive')
index={'schema':'hepta.receiver-fit-archives.v1','fit_manifest_sha256':seal_sha,'fit_files':len(seal)+1,'audit_exit_code':child.returncode,'raw_fit_bytes':summary['raw_fit_bytes'],'total_archive_bytes':sum(a['bytes'] for a in archives),'archive_wall_seconds':time.perf_counter()-archive_wall,'archives':archives}
(publication/'INDEX.json').write_text(json.dumps(index,indent=2)+'\n')
print(json.dumps({'archive_index':str(publication/'INDEX.json'),'total_archive_bytes':index['total_archive_bytes'],'archives':len(archives),'audit_exit_code':child.returncode}),flush=True)
raise SystemExit(child.returncode)
