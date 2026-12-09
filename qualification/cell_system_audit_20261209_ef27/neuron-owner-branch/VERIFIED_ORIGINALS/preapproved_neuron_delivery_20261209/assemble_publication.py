from pathlib import Path
import hashlib, json, sys, shutil, os, io, tarfile, re, subprocess
B=Path(__file__).resolve().parent;S=B/'source';valid=B/sys.argv[1];fmt=B/sys.argv[2];Q='qualification/preapproved_neuron_delivery_20261209'
meta=json.loads((valid/'command.json').read_text());assert meta['exit_code']==0 and len(meta['observed'])==10 and not(meta['not_passed'] or meta['missing'] or meta['extra'])
commands=json.loads((fmt/'commands.json').read_text());assert len(commands)==3 and all(x['exit_code']==0 for x in commands)
review=B/'FINAL_SOURCE_REVIEW.json';assert review.is_file() and json.loads(review.read_text())['reviewed']
P=B/'publication';P.mkdir(mode=0o700,exist_ok=False);D=P/Q;D.mkdir(parents=True);E=D/'evidence';E.mkdir()
def file_sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def gi(b):return hashlib.sha1(b'blob '+str(len(b)).encode()+b'\0'+b).hexdigest()
def dump(p,v):p.write_text(json.dumps(v,indent=2,sort_keys=True)+'\n')
final=json.loads((fmt/'FINAL_MANIFEST.json').read_text())
for f in final:
 inp=fmt/'final'/f['path'];assert file_sha(inp)==f['sha256'];dest=P/f['path'];dest.parent.mkdir(parents=True,exist_ok=True);shutil.copyfile(inp,dest)
for a,z in [('SCOPE.md','SCOPE.md'),('SIGNED_INPUT_SOURCES.json','SIGNED_INPUT_SOURCES.json'),('PLAN_v1.json','PLAN.json'),('FINAL_SOURCE_REVIEW.json','FINAL_SOURCE_REVIEW.json')]:shutil.copyfile(B/a,D/z)
dump(D/'SOURCE_MANIFEST.json',final)
members={}
def add(p):
 if not p.is_file() or p.is_symlink():return
 pp=p.relative_to(B).as_posix()
 if pp.endswith('/.git') or pp.startswith('source/'):raise ValueError(pp)
 if p.stat().st_size>8_000_000:raise ValueError('unexpected large evidence file '+pp)
 members[pp]=p
for p in B.glob('*.json'):add(p)
for p in B.glob('*.md'):add(p)
for p in B.glob('*.py'):add(p)
for p in B.glob('*.patch'):add(p)
for path in B.glob('native-v*'):
 for p in path.glob('*'):add(p)
for path in B.glob('format-native-v*'):
 for p in path.rglob('*'):add(p)
for path in B.glob('frozen-native-v*'):
 for p in path.glob('*'):
  if p.suffix in ['.json','.d']:add(p)
secret=[rb'-----BEGIN [A-Z0-9 ]*PRIVATE KEY-----',rb'(?:ghp_|github_pat_)[A-Za-z0-9_]{28,}',rb'(?i)https?://\S+(?:X-Amz-(?:Signature|Credential)|sig=)[^ \n]{10,}',rb'(?i)Authorization:\s*Bearer\s+[A-Za-z0-9_.-]{18,}']
hits=[]
for k,p in members.items():
 b=p.read_bytes()
 if any(re.search(x,b) for x in secret):hits.append(k)
assert not hits,hits
arc=E/'originals.tar.xz'
with tarfile.open(arc,'w:xz',preset=6) as tar:
 for n,p in sorted(members.items()):
  b=p.read_bytes();z=tarfile.TarInfo(n);z.size=len(b);z.mode=0o600;z.mtime=0;tar.addfile(z,io.BytesIO(b))
with tarfile.open(arc,'r:xz') as tar:
 assert set(tar.getnames())==set(members)
 for z in tar:
  assert z.isfile() and tar.extractfile(z).read()==members[z.name].read_bytes()
manifest={'count':len(members),'uncompressed_bytes':sum(p.stat().st_size for p in members.values()),'archive_size':arc.stat().st_size,'archive_sha256':file_sha(arc),'archive_blob':gi(arc.read_bytes()),'plain_secret_scan_findings':hits,'members':[{'path':n,'size':p.stat().st_size,'sha256':file_sha(p)} for n,p in sorted(members.items())]}
dump(D/'ORIGINALS_MANIFEST.json',manifest)
print(json.dumps({k:manifest[k] for k in ['count','uncompressed_bytes','archive_size','archive_sha256','archive_blob']}))