"""Build a bounded, exact-byte export transport preparation request."""
from pathlib import Path
import base64,json,hashlib
B=Path(__file__).resolve().parent;P=B/'root_modal4_checkpoint_export_actual_v2'
R='/home/qian-qi/work/ndu-modal4-prospective-bridge-source-29c21622-20261226-v2'
CODE=r'''import os,sys,json,hashlib,gzip,time,stat,resource
from pathlib import Path
start=time.monotonic();os.umask(0o077)
resource.setrlimit(resource.RLIMIT_AS,(256<<20,256<<20));resource.setrlimit(resource.RLIMIT_CPU,(60,90));resource.setrlimit(resource.RLIMIT_FSIZE,(64<<20,64<<20))
payload=json.loads(sys.stdin.buffer.read(1048576));root=Path(payload['root']);source=root/'first_checkpoint_export_v2.original.zip';out=root/'root_checkpoint_transport_source_v1'
assert root.is_absolute() and not root.is_symlink();out.mkdir(exist_ok=False)
def pin(b):return {'bytes':len(b),'sha256':hashlib.sha256(b).hexdigest()}
def save(p,b):
 with Path(p).open('xb') as f:f.write(b);f.flush();os.fsync(f.fileno())
files={}
import base64
for name,item in payload['normal_originals'].items():
 b=base64.b64decode(item['data_base64'],validate=True);assert pin(b)=={k:item[k] for k in ('bytes','sha256')};save(out/name,b);files[name]=pin(b)
before=source.stat();assert stat.S_ISREG(before.st_mode) and before.st_nlink==1 and before.st_size==16544849
dest=out/'EXPORT.original.zip.gz';h=hashlib.sha256();total=0
with source.open('rb') as inp,dest.open('xb') as raw:
 with gzip.GzipFile(filename='',mode='wb',fileobj=raw,compresslevel=6,mtime=0) as zipped:
  while True:
   block=inp.read(1048576)
   if not block:break
   h.update(block);total+=len(block);zipped.write(block)
 raw.flush();os.fsync(raw.fileno())
assert total==16544849 and h.hexdigest()=='562be4437d2a7459cd51b827daaf43cea5b46ca24c441ffeff0afb258f592235'
after=source.stat();assert all(getattr(before,k)==getattr(after,k) for k in ('st_dev','st_ino','st_size','st_mtime_ns','st_ctime_ns','st_nlink'))
h2=hashlib.sha256();count=0
with gzip.open(dest,'rb') as inp:
 while True:
  block=inp.read(1048576)
  if not block:break
  h2.update(block);count+=len(block)
assert count==total and h2.hexdigest()==h.hexdigest()
packed=dest.read_bytes();files[dest.name]=pin(packed)
receipt={'passed':True,'original_archive':{'path':str(source),'bytes':total,'sha256':h.hexdigest()},'transport_gzip':{'path':str(dest),**pin(packed)},'complete_gzip_roundtrip_SHA_checked':True,'normal_originals':files,'new_model_target_calls':0,'elapsed_seconds':time.monotonic()-start}
save(out/'RECEIPT.json',(json.dumps(receipt,sort_keys=True,indent=2)+'\n').encode());print(json.dumps(receipt,sort_keys=True))
'''
def main():
 originals={}
 for role,name in {'REQUEST':'NORMAL_REQUEST.actual.json','START':'START.original.tool.json','STATUS':'STATUS.latest.tool.json','LOGS':'LOGS.latest.tool.json'}.items():
  b=(P/name).read_bytes();originals[role+'.original.json']={'bytes':len(b),'sha256':hashlib.sha256(b).hexdigest(),'data_base64':base64.b64encode(b).decode()}
 for name in ('first_checkpoint_export_v2.RECEIPT.json',):
  b=(P/'export_originals'/name).read_bytes();originals['EXPORT.RECEIPT.original.json']={'bytes':len(b),'sha256':hashlib.sha256(b).hexdigest(),'data_base64':base64.b64encode(b).decode()}
 request={'host':'rog','executable':'/usr/bin/python3.14','args':['-I','-B','-c',CODE],
  'stdin':json.dumps({'root':R,'normal_originals':originals},sort_keys=True),'cwd':R,
  'idempotency_key':'ndu-modal4-checkpoint-transport-source-29c21622-20261226-v1',
  'timeout_seconds':120,'cpu_quota_percent':100,'memory_max_bytes':268435456,'nice':15}
 target=P/'TRANSPORT_SOURCE_REQUEST.json'
 with target.open('x') as f:json.dump(request,f,indent=2,sort_keys=True);f.write('\n')
 print(json.dumps({'request':str(target),'normal_originals':len(originals),'source_bytes':16544849,'new_science_calls':0}))
if __name__=='__main__':main()
