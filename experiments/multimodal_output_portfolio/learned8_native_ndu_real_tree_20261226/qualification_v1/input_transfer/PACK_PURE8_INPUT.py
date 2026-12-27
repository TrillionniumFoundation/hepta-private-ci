import gzip,hashlib,json,os,stat
from pathlib import Path
src=Path('/home/qian-qi/HeptaRuntimeTasks/ndu-adaptive-readout-pure-29c21622-20261226-v1/first_qualification_v1.original.zip')
out=Path('/home/qian-qi/HeptaRuntimeTasks/ndu-learned8-native-real-tree-input-transfer-29c21622-20261226-v1')
expected={'bytes':4540890,'sha256':'e09f39abec1896d462d25945235fc8e985728f070ce6b5088876733b0053301c'}
def pin(b):return {'bytes':len(b),'sha256':hashlib.sha256(b).hexdigest()}
def token(s):return s.st_dev,s.st_ino,s.st_size,s.st_mtime_ns,s.st_ctime_ns
if any(x.is_symlink() for x in (src,*src.parents)):raise ValueError('No link source')
with src.open('rb') as f:
 a=os.fstat(f.fileno());raw=f.read((8<<20)+1);b=os.fstat(f.fileno())
if not stat.S_ISREG(a.st_mode) or a.st_nlink!=1 or token(a)!=token(b) or pin(raw)!=expected:raise ValueError('Exact original archive')
os.umask(0o077);out.mkdir(parents=False,exist_ok=False)
packed=gzip.compress(raw,mtime=0)
with (out/'PURE8_OUTER.original.zip.gz').open('xb') as f:f.write(packed);f.flush();os.fsync(f.fileno())
if (out/'PURE8_OUTER.original.zip.gz').read_bytes()!=packed:raise ValueError('Complete transport readback')
report={'passed':True,'source_path':str(src),'source':expected,'transport_path':str(out/'PURE8_OUTER.original.zip.gz'),'transport':pin(packed),'archive_members_decoded':0,'model_qualification_calls':0,'operation':'byte-preserving compression only'}
text=json.dumps(report,sort_keys=True)+'\n'
with (out/'TRANSFER_RESULT.json').open('xb') as f:f.write(text.encode());f.flush();os.fsync(f.fileno())
print(text,end='')
