import gzip,hashlib,io,json,os,stat
from pathlib import Path
root=Path('/home/qian-qi/work/ndu-learned8-native-real-tree-29c21622-20261226-v1')
src=root/'PURE8_OUTER.transfer.gz'
expected={'bytes':4540890,'sha256':'e09f39abec1896d462d25945235fc8e985728f070ce6b5088876733b0053301c'}
def pin(b):return {'bytes':len(b),'sha256':hashlib.sha256(b).hexdigest()}
def token(s):return s.st_dev,s.st_ino,s.st_size,s.st_mtime_ns,s.st_ctime_ns
if any(x.is_symlink() for x in (src,*src.parents)):raise ValueError('No link transport')
with src.open('rb') as f:
 a=os.fstat(f.fileno());packed=f.read((1<<20)+1);b=os.fstat(f.fileno())
if not stat.S_ISREG(a.st_mode) or a.st_nlink!=1 or token(a)!=token(b) or pin(packed)!={'bytes':908826,'sha256':'1ea66bc3c1a2303193ee20648d350ea9c3b50f14bda53a98a3e21639de74a1a6'}:raise ValueError('Transport byte identity')
with gzip.GzipFile(fileobj=io.BytesIO(packed)) as f:raw=f.read((8<<20)+1)
if pin(raw)!=expected:raise ValueError('Exact original uncompressed archive')
os.umask(0o077);dest=root/'inputs';dest.mkdir(parents=False,exist_ok=False)
path=dest/'PURE8_OUTER.original.zip'
with path.open('xb') as f:f.write(raw);f.flush();os.fsync(f.fileno())
if path.stat().st_nlink!=1 or path.read_bytes()!=raw:raise ValueError('Complete readback')
result={'passed':True,'source_transport':pin(packed),'original_destination':str(path),'original':expected,'zip_members_decoded':0,'scientific_calls':0,'original_bytes_preserved':True}
text=json.dumps(result,sort_keys=True)+'\n'
with (root/'INPUT_TRANSFER_RESULT.json').open('xb') as f:f.write(text.encode());f.flush();os.fsync(f.fileno())
print(text,end='')
