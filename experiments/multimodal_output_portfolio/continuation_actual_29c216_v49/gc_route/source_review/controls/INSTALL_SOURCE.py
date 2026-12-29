"""Root-only create-only full source install from bounded formal stdin."""
import time
START=time.monotonic()
import ast,base64,hashlib,io,json,os,signal,stat,sys,zipfile
from pathlib import Path,PurePosixPath
REMOTE=Path('/home/qian-qi/HeptaRuntimeTasks/ndu-sampler-retained-gc-three-routes-29c21622-v1')
TARGET=REMOTE/'source_package'
def timeout(*unused):os._exit(124)
signal.signal(signal.SIGALRM,timeout);signal.setitimer(signal.ITIMER_REAL,max(.000001,START+100-time.monotonic()))
def need(x,m):
 if not x:raise ValueError(m)
def pin(b):return {'bytes':len(b),'sha256':hashlib.sha256(b).hexdigest()}
def sync(p):
 fd=os.open(p,os.O_RDONLY|os.O_DIRECTORY|os.O_NOFOLLOW)
 try:os.fsync(fd)
 finally:os.close(fd)
def write(p,b):
 fd=os.open(p,os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,0o444)
 try:
  at=0
  while at<len(b):
   n=os.write(fd,b[at:]);need(n>0,'Write progress');at+=n
  os.fsync(fd)
 finally:os.close(fd)
 need(p.read_bytes()==b,'Complete installed byte readback')
raw=sys.stdin.buffer.read((1<<20)+1);need(len(raw)<=1<<20,'Formal stdin at most 1 MiB')
d=json.loads(raw);need(set(d)=={'schema','source_manifest_sha256','zip_pin','zip_base64'},'Exact install packet')
need(d['schema']=='ndu.sampler.saved-gc.source-install.v1','Fixed installation family')
zraw=base64.b64decode(d['zip_base64'],validate=True);need(pin(zraw)==d['zip_pin'],'Whole source archive bytes')
need(not TARGET.exists() and not any(p.is_symlink() for p in (REMOTE,*REMOTE.parents)), 'No aliases or overwrite')
need(REMOTE.parent.is_dir(),'Existing task-owned parent')
if not REMOTE.exists():REMOTE.mkdir(mode=0o700);sync(REMOTE.parent)
TARGET.mkdir(mode=0o700);sync(REMOTE)
with zipfile.ZipFile(io.BytesIO(zraw)) as z:
 names=z.namelist();need(len(names)<=97 and len(set(names))==len(names) and not z.comment,'Finite unique source namespace')
 mf=z.read('SOURCE_MANIFEST.json');need(pin(mf)['sha256']==d['source_manifest_sha256'],'Whole source manifest')
 rows=json.loads(mf)['files'];wanted={r['path']:{k:r[k] for k in ('bytes','sha256')} for r in rows}
 need(len(wanted)==len(rows) and set(names)==set(wanted)|{'SOURCE_MANIFEST.json'},'All and only exact source files')
 total=0;py=0;dirs={TARGET}
 for name in names:
  p=PurePosixPath(name);need(not p.is_absolute() and str(p)==name and '..' not in p.parts and '\\' not in name,'Safe source path')
  inf=z.getinfo(name);need(not inf.is_dir() and not inf.flag_bits&1 and inf.file_size<=2<<20,'Bounded complete source member')
  body=z.read(name);total+=len(body);need(total<=8<<20,'Complete source extent')
  if name!='SOURCE_MANIFEST.json':need(pin(body)==wanted[name],'Member full SHA/EOF/CRC')
  dest=TARGET/name
  missing=[];par=dest.parent
  while not par.exists():missing.append(par);par=par.parent
  for par in reversed(missing):par.mkdir(mode=0o700);dirs.add(par)
  write(dest,body)
  if name.endswith('.py'):ast.parse(body,filename=name);compile(body,name,'exec',dont_inherit=True);py+=1
 for par in sorted(dirs,key=lambda p:len(p.parts),reverse=True):sync(par)
 sync(REMOTE)
 actual={p.relative_to(TARGET).as_posix() for p in TARGET.rglob('*') if p.is_file()}
 need(actual==set(names),'Full installed source namespace')
 for name in names:
  p=TARGET/name;s=p.lstat();need(stat.S_ISREG(s.st_mode) and s.st_nlink==1 and not p.is_symlink(),'Real single-link source')
  if name!='SOURCE_MANIFEST.json':need(pin(p.read_bytes())==wanted[name],'Final whole-source identity')
result={'passed':True,'source_manifest_sha256':d['source_manifest_sha256'],'files':len(names),
        'python_AST_compile':py,'source_bytes':total,'candidate_executions':0}
b=json.dumps(result,sort_keys=True,separators=(',',':')).encode();write(REMOTE/'INSTALL_RESULT.json',b);sync(REMOTE)
print(b.decode(),flush=True);os._exit(0)
