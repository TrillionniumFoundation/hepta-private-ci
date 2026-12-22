import os,sys,stat,hashlib,json,zipfile,resource,signal,time
start=time.monotonic()
resource.setrlimit(resource.RLIMIT_CPU,(2,3));resource.setrlimit(resource.RLIMIT_AS,(128<<20,128<<20));resource.setrlimit(resource.RLIMIT_NOFILE,(16,16));signal.alarm(5)
os.sched_setaffinity(0,{min(os.sched_getaffinity(0))})
pin=json.loads(sys.argv[1]); fd=os.open(pin['path'],os.O_RDONLY|os.O_NOFOLLOW|os.O_CLOEXEC)
with os.fdopen(fd,'rb') as f:
 a=os.fstat(f.fileno());assert stat.S_ISREG(a.st_mode) and a.st_nlink==1 and a.st_size==pin['bytes']
 h=hashlib.sha256();n=0
 while True:
  b=f.read(65536)
  if not b:break
  n+=len(b);assert n<=pin['bytes'];h.update(b)
 assert h.hexdigest()==pin['sha256'];f.seek(0)
 with zipfile.ZipFile(f)as z:
  names=z.namelist();assert len(names)<=12000
  selected={k:[x for x in names if x.endswith('.dist-info/'+k)]for k in ('RECORD','METADATA','WHEEL')}
  root={k:('setuptools-80.9.0.dist-info/'+k in names)for k in selected}
 b=os.fstat(f.fileno());assert all(getattr(a,k)==getattr(b,k)for k in('st_dev','st_ino','st_size','st_mtime_ns','st_ctime_ns'))
result={'event':'wsp0b80-setuptools-root-metadata-inspection-v1','complete':True,'input':pin,'archive_members':len(names),'all_suffix_metadata':selected,'exact_root_metadata_present':root,'package_imports':0,'installs':0,'model_calls':0,'CPU':time.process_time(),'wall':time.monotonic()-start}
raw=json.dumps(result,sort_keys=True);assert len(raw.encode())<=16384;print(raw,flush=True)
assert time.process_time()<2 and time.monotonic()-start<5
