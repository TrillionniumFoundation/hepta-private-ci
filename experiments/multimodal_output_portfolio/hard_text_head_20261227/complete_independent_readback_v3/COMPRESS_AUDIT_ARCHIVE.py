"""Create-only deterministic transport of the existing independent audit ZIP."""
import gzip,hashlib,json,os,pathlib,resource,time,zipfile
START=time.monotonic()
ROOT=pathlib.Path('/home/qian-qi/work/ndu-missing-text-readonly-29c21622-20261227-v3')
ORIGINAL=ROOT/'first_readback_v3.original.zip'
EXPECTED={'bytes':27528552,'sha256':'1b015f4b822c9190a4687052aa7e80bcec66aa1b201a6b5509197e121db64bdc'}
OUT=ROOT/'transport_v1'
os.umask(0o077);OUT.mkdir(exist_ok=False)
resource.setrlimit(resource.RLIMIT_AS,(512<<20,)*2)
resource.setrlimit(resource.RLIMIT_CPU,(30,35))
resource.setrlimit(resource.RLIMIT_FSIZE,(64<<20,)*2)
resource.setrlimit(resource.RLIMIT_CORE,(0,0))
error=None;result=None
def sha(path):
 h=hashlib.sha256();n=0
 with path.open('rb') as f:
  for b in iter(lambda:f.read(1<<20),b''):h.update(b);n+=len(b)
 return {'bytes':n,'sha256':h.hexdigest()}
def save(path,value):
 b=(json.dumps(value,sort_keys=True,indent=2)+'\n').encode()
 with path.open('xb')as f:f.write(b);f.flush();os.fsync(f.fileno())
 assert path.read_bytes()==b
 return sha(path)
try:
 assert not ORIGINAL.is_symlink() and ORIGINAL.stat().st_nlink==1
 assert sha(ORIGINAL)==EXPECTED
 with zipfile.ZipFile(ORIGINAL) as z:
  members=z.infolist();assert len(members)==86 and len({x.filename for x in members})==86
  manifest=json.loads(z.read('FILE_MANIFEST.json'));assert not manifest['inventory_errors']
  assert set(z.namelist())==set(manifest['files'])|{'FILE_MANIFEST.json'}
  for name,pin in manifest['files'].items():
   h=hashlib.sha256();n=0
   with z.open(name)as f:
    for b in iter(lambda:f.read(1<<20),b''):h.update(b);n+=len(b)
   assert {'bytes':n,'sha256':h.hexdigest()}==pin
 wrapper=OUT/'first_readback_v3.original.zip.gz'
 with wrapper.open('xb') as f:
  with gzip.GzipFile(filename='',mode='wb',fileobj=f,mtime=0,compresslevel=9)as g:
   with ORIGINAL.open('rb')as source:
    for b in iter(lambda:source.read(1<<20),b''):g.write(b)
  f.flush();os.fsync(f.fileno())
 h=hashlib.sha256();n=0
 with gzip.open(wrapper,'rb')as g:
  for b in iter(lambda:g.read(1<<20),b''):h.update(b);n+=len(b)
 assert {'bytes':n,'sha256':h.hexdigest()}==EXPECTED
 assert sha(ORIGINAL)==EXPECTED
 result={'schema':'ndu.missing-text.readonly-archive-transport.v1','passed':True,
         'original':{'path':str(ORIGINAL),**EXPECTED},'members':86,
         'full_member_SHA_and_CRC_verified':True,'original_remains_authority':True,
         'wrapper':{'path':str(wrapper),**sha(wrapper),'gzip_mtime':0},
         'decompressed_original':{'bytes':n,'sha256':h.hexdigest()},
         'source':sha(pathlib.Path(__file__)),'new_scientific_calls':0,'target_source_reads':0,
         'wall_seconds':time.monotonic()-START}
 save(OUT/'TRANSPORT_RESULT.json',result)
except BaseException as e:
 error={'type':type(e).__name__,'message':str(e)}
 save(OUT/'TRANSPORT_FAILURE.json',error)
finally:
 usage=resource.getrusage(resource.RUSAGE_SELF)
 save(OUT/'PROCESS.json',{'passed':result is not None and error is None,'error':error,
      'user_cpu_seconds':usage.ru_utime,'system_cpu_seconds':usage.ru_stime,
      'max_rss_kib':usage.ru_maxrss,'wall_seconds':time.monotonic()-START,
      'new_scientific_calls':0,'original_not_modified':True})
 print(json.dumps({'passed':result is not None and error is None,'error':error,
       'result':None if result is None else str(OUT/'TRANSPORT_RESULT.json')},sort_keys=True),flush=True)
if error:raise SystemExit(1)
