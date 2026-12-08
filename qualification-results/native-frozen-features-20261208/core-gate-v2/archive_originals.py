from pathlib import Path
import hashlib,json,os,stat,tarfile,time
base=Path('/home/qian-qi')
out=base/'hepta-cell-closure-ca1a-native-core-complete-20261208-v1'
names=["hepta-cell-closure-ca1a-native-isolated-source-20261208-v1","hepta-cell-closure-ca1a-native-isolated-build-closure-20261208-v2","hepta-cell-closure-ca1a-native-tool-parser-stage-20261208-v1","hepta-cell-closure-ca1a-native-tool-parser-stage-20261208-v2","hepta-cell-closure-ca1a-native-tool-parser-stage-20261208-v3","hepta-cell-closure-ca1a-native-fresh-readout-core-20261208-v1","hepta-cell-closure-ca1a-native-fresh-readout-core-20261208-v2","hepta-cell-closure-ca1a-native-fresh-readout-failure-isolation-20261208-v1"]
began=time.perf_counter_ns();assert not out.exists()
files=[]
for name in names:
 root=base/name;assert root.is_dir()
 for p in sorted(root.rglob('*')):
  mode=p.lstat().st_mode
  assert not stat.S_ISLNK(mode),p
  if stat.S_ISREG(mode):files.append(p)
records=[{'name':str(p.relative_to(base)),'bytes':p.stat().st_size,'sha256':hashlib.sha256(p.read_bytes()).hexdigest()} for p in files]
assert len(records)==76 and sum(x['bytes'] for x in records)==27929101
out.mkdir(mode=0o700)
index={'schema':'hepta.complete-native-build-closure-and-core-failure-originals.v1','members':records,'original_directories':names,'numeric_experiment_reexecution':0,'includes_original_failures':True,'scope':'exact archived build inputs inventory, synchronization payloads, outputs and test receipts; no compiled cache or external toolchain bytes','pending_old_namespace_formatter_not_included':True}
index_path=out/'INDEX.json'
with index_path.open('xb') as f:f.write((json.dumps(index,indent=2)+'\n').encode());f.flush();os.fsync(f.fileno())
tar=out/'FULL_ARTIFACT.tar.gz'
with tar.open('xb') as raw:
 with tarfile.open(fileobj=raw,mode='w:gz') as archive:
  for p in files+[index_path]:archive.add(p,arcname=str(p.relative_to(base)),recursive=False)
 raw.flush();os.fsync(raw.fileno())
expected={r['name']:r for r in records};expected[str(index_path.relative_to(base))]={'bytes':index_path.stat().st_size,'sha256':hashlib.sha256(index_path.read_bytes()).hexdigest()}
with tarfile.open(tar,'r:gz') as archive:
 assert len(archive.getmembers())==len(expected)
 for m in archive:
  assert m.isfile() and not m.issym() and not m.islnk()
  raw=archive.extractfile(m).read();e=expected.pop(m.name)
  assert len(raw)==e['bytes'] and hashlib.sha256(raw).hexdigest()==e['sha256'],m.name
assert not expected
result={'schema':'hepta.complete-native-build-closure-and-core-failure-return.v1','archive':str(tar),'bytes':tar.stat().st_size,'sha256':hashlib.sha256(tar.read_bytes()).hexdigest(),'members':len(files)+1,'indexed_originals':len(records),'original_bytes':sum(x['bytes'] for x in records),'index_sha256':hashlib.sha256(index_path.read_bytes()).hexdigest(),'wall_ns':time.perf_counter_ns()-began,'new_fits':0,'new_programs':0,'new_scientific_cohorts':0,'adoption':'NO_ADOPTION'}
with (out/'COMPLETE.json').open('xb') as f:f.write((json.dumps(result,indent=2)+'\n').encode());f.flush();os.fsync(f.fileno())
print(json.dumps(result),flush=True)

