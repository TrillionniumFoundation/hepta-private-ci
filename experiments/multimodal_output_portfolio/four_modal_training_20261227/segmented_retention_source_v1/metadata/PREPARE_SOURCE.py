"""Create-only source materialization and AST. No candidate import/execution."""
import argparse,ast,hashlib,json,os,resource,stat,sys,time,traceback,zipfile
from pathlib import Path
ROOT=Path('/home/qian-qi/work/ndu-modal4-fragmentation-storage-29c21622-20261226-v1')
ZIP={'bytes':258124,'sha256':'4ac8cad6faa0358d073eb4ae4589a89dc68df0ad71f1a0c0be30dfb1503172b5'}
MF={'bytes':2778,'sha256':'e7facd4e91171cc12c9371f66c3e89c0aa95e45f3f36b3ea4ee09d033af9c12e'}
PY={'bytes':7477160,'sha256':'52e0a13e60a981d8c4b6478be2ba5176f69da07948a056bf49cf6f077e30cb41'}
def pin(b):return {'bytes':len(b),'sha256':hashlib.sha256(b).hexdigest()}
def raw(v):return (json.dumps(v,sort_keys=True,indent=2,allow_nan=False)+'\n').encode()
def read(p,cap):
 p=Path(p)
 if not p.is_absolute() or any(q.is_symlink() for q in (p,*p.parents)):raise ValueError('Absolute nonsymlink source')
 with p.open('rb') as f:
  a=os.fstat(f.fileno())
  if not stat.S_ISREG(a.st_mode) or a.st_nlink!=1 or not 0<=a.st_size<=cap:raise ValueError('Bounded original')
  b=f.read(cap+1);c=os.fstat(f.fileno())
 t=lambda s:(s.st_dev,s.st_ino,s.st_size,s.st_mtime_ns,s.st_ctime_ns,s.st_nlink)
 if len(b)!=a.st_size or t(a)!=t(c):raise ValueError('Original changed')
 return b
def write(p,b):
 p=Path(p);p.parent.mkdir(parents=True,exist_ok=True)
 if any(q.is_symlink() for q in (p,*p.parents)):raise ValueError('Owned regular output')
 fd=os.open(p,os.O_WRONLY|os.O_CREAT|os.O_EXCL,0o600)
 try:
  v=memoryview(b)
  while v:
   n=os.write(fd,v)
   if n<=0:raise OSError('Nonprogressing write')
   v=v[n:]
  os.fsync(fd)
 finally:os.close(fd)
 if read(p,len(b))!=b:raise OSError('Complete readback differs')
 fd=os.open(p.parent,os.O_RDONLY|os.O_DIRECTORY)
 try:os.fsync(fd)
 finally:os.close(fd)
 return pin(b)
def main():
 a=argparse.ArgumentParser();a.add_argument('--source-archive',required=True);a.add_argument('--self-sha',required=True)
 a=a.parse_args();began=time.monotonic();created=False;failure=None;errors=[];asts=[];files={};archive_pin=None
 own=read(Path(__file__).resolve(),64<<10)
 if pin(own)['sha256']!=a.self_sha:raise ValueError('Exact source-only preparer')
 if sys.executable!='/usr/bin/python3.14' or pin(read(sys.executable,16<<20))!=PY:raise ValueError('Actual fixed Python')
 resource.setrlimit(resource.RLIMIT_CPU,(45,60));resource.setrlimit(resource.RLIMIT_AS,(512<<20,512<<20))
 resource.setrlimit(resource.RLIMIT_CORE,(0,0));os.umask(0o077)
 try:
  transport=read(a.source_archive,1<<20)
  if pin(transport)!=ZIP:raise ValueError('Exact frozen source ZIP')
  ROOT.mkdir(exist_ok=False);created=True
  write(ROOT/'SOURCE_ARCHIVE.original.zip',transport);write(ROOT/'PREPARER.original.py',own)
  write(ROOT/'PREPARATION_REQUEST.original.json',raw({'argv':sys.argv,'python':sys.executable,
   'normal_job_id':os.environ.get('HEPTA_RUNTIME_JOB_ID'),'source_archive':a.source_archive,
   'source_pin':ZIP,'source_manifest_pin':MF,'source_only':True,'candidate_imports':0}))
  source=ROOT/'source';source.mkdir()
  with zipfile.ZipFile(ROOT/'SOURCE_ARCHIVE.original.zip') as z:
   names=z.namelist()
   if len(names)!=20 or len(names)!=len(set(names)):raise ValueError('Exact20 source members')
   mf=z.read('source/SOURCE_MANIFEST.json')
   if pin(mf)!=MF:raise ValueError('Frozen source manifest')
   table=json.loads(mf)['files'];expected={'source/'+k for k in table}|{'source/SOURCE_MANIFEST.json'}
   if set(names)!=expected:raise ValueError('Exact complete source closure')
   for item in z.infolist():
    if item.is_dir() or item.flag_bits&1 or item.file_size>1<<20 or item.compress_type!=zipfile.ZIP_STORED:
     raise ValueError('Plain bounded source member')
    name=item.filename.removeprefix('source/');p=Path(name)
    if p.is_absolute() or p.as_posix()!=name or '..' in p.parts or '\\' in name:raise ValueError('Canonical source name')
    b=z.read(item)
    if pin(b)!=(MF if name=='SOURCE_MANIFEST.json' else table[name]):raise ValueError('Complete source words')
    write(source/name,b);files[name]=pin(b)
    if name.endswith('.py'):
     tree=ast.parse(b,filename=name);compile(tree,name,'exec',dont_inherit=True);asts.append({'name':name,**pin(b)})
  if len(asts)!=14:raise ValueError('Exactly14 AST/compile-only files')
  observed={p.relative_to(source).as_posix():pin(read(p,1<<20)) for p in sorted(source.rglob('*')) if p.is_file()}
  if observed!=files:raise ValueError('Full source after readback')
  write(ROOT/'STATIC_SOURCE_READBACK.json',raw({'files':observed,'unchanged':True,'source_manifest':MF}))
 except BaseException as e:failure={'type':type(e).__name__,'message':str(e),'traceback':traceback.format_exc()}
 finally:
  if created:
   def attempt(stage,fn):
    try:return fn()
    except BaseException as e:errors.append({'stage':stage,'error':repr(e)});return None
   attempt('static_result',lambda:write(ROOT/'STATIC_RESULT.json',raw({'passed_before_archive':failure is None,
    'error':failure,'AST_compile_only':asts,'candidate_imports':0,'fixture_or_science_execution':0,
    'source_manifest':MF,'normal_job_id':os.environ.get('HEPTA_RUNTIME_JOB_ID'),'wall_seconds':time.monotonic()-began})))
   def archive():
    members={p.relative_to(ROOT).as_posix():pin(read(p,1<<20)) for p in sorted(ROOT.rglob('*')) if p.is_file()}
    if len(members)>32 or sum(v['bytes'] for v in members.values())>8<<20:raise ValueError('Small source-static archive cap')
    target=Path(str(ROOT)+'.source_static.zip')
    with zipfile.ZipFile(target,'x',compression=zipfile.ZIP_STORED) as z:
     for name in members:z.write(ROOT/name,name)
    fd=os.open(target,os.O_RDONLY)
    try:os.fsync(fd)
    finally:os.close(fd)
    with zipfile.ZipFile(target) as z:
     if set(z.namelist())!=set(members) or len(z.namelist())!=len(members):raise ValueError('Exact static archive membership')
     for name,p in members.items():
      if pin(z.read(name))!=p:raise ValueError('Whole static member SHA/CRC/EOF')
    return {'path':str(target),**pin(read(target,8<<20)),'members':members,'full_SHA_CRC_EOF':True}
   archive_pin=attempt('static_archive',archive)
   receipt={'passed':failure is None and not errors,'error':failure,'finalization_errors':errors,
    'AST':len(asts),'archive':archive_pin,'source_manifest':MF,'candidate_imports':0,'fixture_science_executions':0}
   attempt('static_receipt',lambda:write(ROOT/'STATIC_RECEIPT.json',raw(receipt)))
   print(json.dumps({'passed':receipt['passed'] and not errors,'AST':len(asts),'archive':archive_pin and {k:archive_pin[k] for k in ('path','bytes','sha256')},'error':failure,'finalization_errors':errors},sort_keys=True))
 if failure is not None or errors:raise SystemExit(1)
if __name__=='__main__':main()
