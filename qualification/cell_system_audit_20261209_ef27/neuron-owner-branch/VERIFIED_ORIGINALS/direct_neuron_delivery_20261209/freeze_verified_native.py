from pathlib import Path
import sys,json,hashlib,os,time,tarfile,io
b=Path(__file__).resolve().parent; n=sys.argv[1]; d=b/('native-'+n);m=json.loads((d/'command.json').read_text())
assert m['exit_code']==0 and len(m['observed'])==len(m['expected_names']) and not(m['missing'] or m['extra'] or m['not_passed'])
out=b/('frozen-native-'+n);out.mkdir(mode=0o700)
debug=Path(m['environment']['CARGO_TARGET_DIR'])/'debug'
def hf(p):
 with p.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
def record(x):return dict(path=str(x),size=x.stat().st_size,mtime_ns=x.stat().st_mtime_ns,inode=x.stat().st_ino,sha256=hf(x))
def dump(p,v):p.write_text(json.dumps(v,indent=2)+'\n')
row=[];byhash={};source_dep={}
required={'hepta-infer-worker','hepta-neuron-envelope-service','test_final_use_issuer'}
products=[debug/name for name in sorted(required)]
names=['codex_hepta_infer_worker_host','hepta_infer_worker','final_use_process']
for stem in names:
 for p in sorted((debug/'deps').glob(stem+'-*')):
  if p.is_file() and p.suffix=='' and os.access(p,os.X_OK) and p.stat().st_mtime_ns>=m['started_ns']:products.append(p)
for p in products:
 with p.open('rb') as f:assert f.read(4)==b'\x7fELF',p
 z=record(p);row.append(z);digest=z['sha256']
 if digest not in byhash:byhash[digest]=p
 dep=p.with_suffix('.d')
 if dep.exists():
  data=dep.read_bytes();(out/(p.name+'.d')).write_bytes(data)
  source_dep[p.name]={'dep_sha256':hashlib.sha256(data).hexdigest(),'direct_process_tests':b'neuron_direct_process_tests.rs' in data,'new_local_task':b'neuron_local_task.rs' in data}
logs=(d/'stderr').read_text(errors='replace');has_compile='Compiling codex-hepta-infer-worker-host ' in logs
assert has_compile and any('codex_hepta_infer_worker_host-' in x and v['direct_process_tests'] for x,v in source_dep.items()),(has_compile,source_dep)
testj=(d/'junit.xml').read_text(errors='replace');lines=(d/'stdout').read_text(errors='replace').splitlines()+logs.splitlines()
wanted=[x.partition('DIRECT_NEURON_PROCESS ')[2] for x in lines if 'DIRECT_NEURON_PROCESS {' in x]
positive=None
for x in wanted:
 try:positive=json.loads(x.strip());break
 except ValueError:pass
if positive is None:
 import xml.etree.ElementTree as E
 for node in E.parse(d/'junit.xml').iter('system-out'):
  for l in (node.text or '').splitlines():
   if 'DIRECT_NEURON_PROCESS {' in l:positive=json.loads(l.partition('DIRECT_NEURON_PROCESS ')[2]);break
assert positive and positive['numeric_forwards']==1 and positive['cold_forwards']==0
for name,reporting_side in [('hepta-infer-worker','service'),('hepta-neuron-envelope-service','worker')]:
 assert hf(debug/name)==positive[reporting_side]['peer_executable_sha256']
# Preserve one compressed copy per unique executable. Exact copies already
# retained by this experiment's ancestors are referenced only after re-hashing.
old={}
for loc in ['neuron-issuer-client-v1','final-use-controlled-v1','preapproved-neuron-delivery-v1']:
 for g in (b.parent/loc).glob('frozen-native-v*/IDENTITIES.json'):
  t=json.loads(g.read_text())
  for v in (t.get('artifacts',[]) if isinstance(t,dict) else t):
   if not isinstance(v,dict):continue
   h=v.get('sha256');p=g.parent/Path(v.get('path','')).name
   if h in byhash and p.is_file() and hf(p)==h:old[h]=str(p)
t=time.monotonic();archive=out/'ELF.originals.tar.gz'
with tarfile.open(archive,'w:gz',compresslevel=1) as ar:
 for h,p in byhash.items():
  if h not in old:ar.add(p,arcname=h,recursive=False)
with tarfile.open(archive,'r:gz') as ar:
 seen=set()
 for member in ar:
  f=ar.extractfile(member);assert hashlib.file_digest(f,'sha256').hexdigest()==member.name;seen.add(member.name)
 assert seen==set(byhash)-set(old)
final=dict(rows=row,distinct_elves=len(byhash),already_retained=old,archive=dict(name=archive.name,size=archive.stat().st_size,sha256=hf(archive),seconds=time.monotonic()-t),compiler_new_worker=has_compile,depfiles=source_dep,source_manifest_sha256=m['source_manifest_sha256'],junit_sha256=m['junit_sha256'])
dump(out/'IDENTITIES.json',final);dump(out/'OBSERVED_DIRECT_PROCESSES.json',positive);print(json.dumps({'distinct':len(byhash),'compressed':final['archive'],'measurement':positive}))
