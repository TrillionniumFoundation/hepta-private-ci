from pathlib import Path
import hashlib,json,tarfile
root=Path('/home/qian-qi/hepta-receiver-information-dcd208d0bfcd')
folder=root/'qualify-attempt-01'
sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
seal=json.loads((folder/'CANDIDATES.json').read_text())
if set(seal)!={p.name for p in folder.iterdir() if p.is_file() and p.name!='CANDIDATES.json'}: raise RuntimeError('closure member set differs')
for name,value in seal.items():
 if Path(name).name!=name or sha(folder/name)!=value: raise RuntimeError('closure differs')
q=json.loads((folder/'QUALIFICATION.json').read_text())
e=json.loads((folder/'EXECUTION.json').read_text())
o=json.loads((root/'qualify-attempt-01-outer/OUTER_EXECUTION.json').read_text())
if not q['complete'] or len(q['cases'])!=72 or not all(r['all_bitwise'] and all(r['checks'].values()) and len(r['sink_step_sha256'])==40 for r in q['cases']) or not all(q['rejected'].values()): raise RuntimeError('qualification mismatch')
if e['status']!='complete' or o['exit_code']!=0 or q['counts']['candidate_heads'] or q['counts']['svd_decompositions']: raise RuntimeError('execution mismatch')
expected={'instrumented_forward32':72,'canonical_forward32':72,'transcript_replay32':72,'drive_replay32':72,'instrumented_episodes':2304,'canonical_episodes':2304,'transcript_replay_episodes':2304,'drive_replay_episodes':2304,'svd_decompositions':0,'candidate_heads':0,'candidate_predictions':0}
if q['counts']!=expected: raise RuntimeError('counts differ')
summary={'schema':'hepta.receiver-qualification-readonly-audit.v1','source_commit':'35d9496f8ac5bf6a92db458d7eed7f0263a19159','complete':True,'qualification_job':'1a24bc8c8c0-e37d-14061','source_mutations':0,'new_forward_or_fit_in_this_audit':0,'qualification_manifest_sha256':sha(folder/'CANDIDATES.json'),'closure_members':len(seal),'cases':72,'boolean_bitwise_checks':sum(len(r['checks']) for r in q['cases']),'boundary_rejections':q['rejected'],'unique_task_episodes':384,'counts':q['counts'],'original_policy_counts':e['original_policy_counts'],'outer':o,'packet_max_by_policy':{name:max(r['packets_max'] for r in q['cases'] if r['prefix'].endswith('_'+name)) for name in ('dense','periodic8','rise1')}}
(root/'QUALIFICATION_READONLY_AUDIT.json').write_text(json.dumps(summary,indent=2)+'\n')
paths=sorted(folder.iterdir())+sorted((root/'qualify-attempt-01-outer').iterdir())+[root/'ENVIRONMENT_SETUP.json',root/'MATERIALIZATION_RECEIPT.json',root/'materialize-and-qualify-01.py',root/'QUALIFICATION_READONLY_AUDIT.json']
manifest={str(p.relative_to(root)):{'bytes':p.stat().st_size,'sha256':sha(p)} for p in paths if p.is_file()}
archive=root/'qualification-complete-01.tar.gz'
with tarfile.open(archive,'w:gz') as out:
 for name in manifest: out.add(root/name,arcname=name,recursive=False)
for name,row in manifest.items():
 if sha(root/name)!=row['sha256']: raise RuntimeError('file changed while archiving')
data=archive.read_bytes()
meta={'schema':'hepta.receiver-qualification-archive.v1','archive':archive.name,'archive_bytes':len(data),'archive_sha256':hashlib.sha256(data).hexdigest(),'archive_git_blob':hashlib.sha1(b'blob '+str(len(data)).encode()+b'\0'+data).hexdigest(),'members':manifest}
(root/'QUALIFICATION_ARCHIVE_MANIFEST.json').write_text(json.dumps(meta,indent=2)+'\n')
print(json.dumps({'summary':summary,'archive':{k:v for k,v in meta.items() if k!='members'},'archive_member_count':len(manifest)},indent=2))
