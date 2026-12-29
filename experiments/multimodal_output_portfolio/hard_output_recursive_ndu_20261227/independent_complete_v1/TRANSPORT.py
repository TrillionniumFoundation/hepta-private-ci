import gzip,hashlib,io,json,os,zipfile
from pathlib import Path
root=Path('/home/qian-qi/work/ndu-hard-native-credit-readonly-29c21622-20261226-v1')
p=root/'first_readback_v1.original.zip';raw=p.read_bytes()
assert len(raw)==9996716 and hashlib.sha256(raw).hexdigest()=='fde4e52f2635bd8e25761681e20f067106bd45ed8df689ee0af4fb458d9008b3'
compressed=gzip.compress(raw,compresslevel=9,mtime=0);target=root/'first_readback_v1.original.zip.transport.gz'
with target.open('xb') as f:f.write(compressed);f.flush();os.fsync(f.fileno())
actual=target.read_bytes();restored=gzip.decompress(actual)
assert actual==compressed and restored==raw
with zipfile.ZipFile(io.BytesIO(restored),'r') as z:
 names=z.namelist();assert len(names)==len(set(names))==59
 mf_raw=z.read('FILE_MANIFEST.json');mf=json.loads(mf_raw)
 assert set(names)==set(mf['files'])|{'FILE_MANIFEST.json'} and mf['inventory_errors']==[]
 for name,pin in mf['files'].items():
  b=z.read(name);assert len(b)==pin['bytes'] and hashlib.sha256(b).hexdigest()==pin['sha256']
assert p.read_bytes()==raw
report={'schema':'ndu.hard-native-credit.readonly.transport.v1','original_archive':{'path':str(p),'bytes':len(raw),'sha256':hashlib.sha256(raw).hexdigest()},'transport':{'path':str(target),'bytes':len(actual),'sha256':hashlib.sha256(actual).hexdigest(),'gzip_mtime':0,'level':9},'restored_archive_exact':True,'members_checked':59,'all_member_sha_and_eof_crc':True,'new_scientific_calls':0,'original_archive_unchanged':True}
b=(json.dumps(report,sort_keys=True,indent=2)+'\n').encode()
with (root/'TRANSPORT_REPORT.json').open('xb') as f:f.write(b);f.flush();os.fsync(f.fileno())
fd=os.open(root,os.O_RDONLY|os.O_DIRECTORY);os.fsync(fd);os.close(fd)
print(json.dumps(report,sort_keys=True),flush=True)
