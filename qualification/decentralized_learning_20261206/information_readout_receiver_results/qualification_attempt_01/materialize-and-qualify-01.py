from pathlib import Path, PurePosixPath
import hashlib, io, json, os, subprocess, sys, tarfile, time
root=Path('/home/qian-qi/hepta-receiver-information-dcd208d0bfcd')
raw=(root/'input-source-01.tar.gz').read_bytes()
if hashlib.sha256(raw).hexdigest() != 'd1f3f3cffad470a218a26cecb1dad3ebce4b2ddf28e865d7d5ed8309c8e475ae': raise RuntimeError('source bundle differs')
target=root/'materialized-01'
target.mkdir(mode=0o700,exist_ok=False)
with tarfile.open(fileobj=io.BytesIO(raw),mode='r:gz') as archive:
 members=archive.getmembers()
 names=[m.name for m in members]
 if len(names)!=len(set(names)) or len(members)!=29: raise RuntimeError('archive cardinality differs')
 manifest=json.loads(archive.extractfile('MATERIALIZATION_MANIFEST.json').read())
 if set(names)!=set(manifest)|{'MATERIALIZATION_MANIFEST.json'}: raise RuntimeError('member set differs')
 for member in members:
  rel=PurePosixPath(member.name)
  if not member.isfile() or rel.is_absolute() or '..' in rel.parts: raise RuntimeError('unsafe archive member')
  content=archive.extractfile(member).read()
  if member.name in manifest and (len(content)!=manifest[member.name]['bytes'] or hashlib.sha256(content).hexdigest()!=manifest[member.name]['sha256']): raise RuntimeError('member hash differs')
  path=target/member.name;path.parent.mkdir(mode=0o700,parents=True,exist_ok=True)
  with path.open('xb') as stream: stream.write(content)
  os.chmod(path,0o600)
for name,expected in manifest.items():
 content=(target/name).read_bytes()
 if len(content)!=expected['bytes'] or hashlib.sha256(content).hexdigest()!=expected['sha256']: raise RuntimeError('materialized readback differs')
receipt={'archive_sha256':'d1f3f3cffad470a218a26cecb1dad3ebce4b2ddf28e865d7d5ed8309c8e475ae','archive_git_blob':'052b6bf49da359501093c1bbc2ec430e72623d7a','source_commit':'35d9496f8ac5bf6a92db458d7eed7f0263a19159','members':len(members),'checked_files':len(manifest),'mismatches':0,'target':str(target)}
(root/'MATERIALIZATION_RECEIPT.json').write_text(json.dumps(receipt,indent=2)+'\n')
print(json.dumps(receipt),flush=True)
python=root/'venv/bin/python'
study=target/'source/qualification/decentralized_learning_20261206/information_readout_receiver'
command=[str(python),str(study/'outer_run.py'),str(root/'qualify-attempt-01-outer'),'qualify','--upstream',str(target/'upstream'),'--parent-fit',str(target/'parent_fit'),'--output',str(root/'qualify-attempt-01'),'--source-commit','35d9496f8ac5bf6a92db458d7eed7f0263a19159']
raise SystemExit(subprocess.run(command,check=False).returncode)
