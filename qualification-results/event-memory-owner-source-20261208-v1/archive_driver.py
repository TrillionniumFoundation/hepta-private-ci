from pathlib import Path
import hashlib,json,tarfile,io
roots={f'gate-v{i}':Path(f'/home/qian-qi/hepta-cell-closure-ca1a-event-memory-owner-source-gate-20261208-v{i}') for i in range(1,5)}
roots['runtime-qualification']=Path('/home/qian-qi/hepta-cell-closure-ca1a-event-memory-source-20261208-v1/runtime-qualification')
extras={'packages/native-source-and-originals.tar.gz':Path('/home/qian-qi/.local/state/hepta-cell-research/event-memory-native-source-and-owner-pretest-ca1a-20261208-v1.tar.gz'),'packages/protocol-byte-domain-correction.tar.gz':Path('/home/qian-qi/hepta-cell-closure-ca1a-runtime-20261208-recovery/protocol-byte-domain-correction-pretest-v1.tar.gz')}
out=Path('/home/qian-qi/.local/state/hepta-cell-research/event-memory-owner-source-complete-evidence-ca1a-20261208-v1.tar.gz')
assert json.loads((roots['gate-v4']/'RESULT.json').read_text())['result']=='PASS'
assert json.loads((roots['gate-v4']/'FIX.json').read_text())['returncode']==0
assert json.loads((roots['gate-v4']/'FMT.json').read_text())['returncode']==0
files={}
for label,root in roots.items():
 for path in sorted(root.rglob('*')):
  if path.is_file():
   assert not path.is_symlink()
   files[label+'/'+path.relative_to(root).as_posix()]=path
files.update(extras)
members={name:{'size':path.stat().st_size,'sha256':hashlib.sha256(path.read_bytes()).hexdigest()} for name,path in files.items()}
manifest=json.dumps({'schema':'hepta.complete-owner-source-gates.v1','members':members,'new_independent_science_n':0,'tests_after_format':0},sort_keys=True,indent=2).encode()+b'\n'
with tarfile.open(out,'x:gz') as archive:
 for name,path in files.items(): archive.add(path,arcname=name,recursive=False)
 info=tarfile.TarInfo('MEMBERS.json');info.size=len(manifest);archive.addfile(info,io.BytesIO(manifest))
with tarfile.open(out) as archive:
 assert len(archive.getmembers())==len(files)+1
 for name,row in members.items():
  data=archive.extractfile(name).read();assert len(data)==row['size'] and hashlib.sha256(data).hexdigest()==row['sha256']
result={'path':str(out),'size':out.stat().st_size,'sha256':hashlib.sha256(out.read_bytes()).hexdigest(),'members':len(files),'member_payload_bytes':sum(x['size'] for x in members.values()),'result':'COMPLETE_ORIGINAL_GATES_PRESERVED'}
print(json.dumps(result,sort_keys=True))
