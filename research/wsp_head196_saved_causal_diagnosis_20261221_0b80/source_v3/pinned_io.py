"""Pinned CAS reads and bounded durable outputs for saved-only diagnostics."""
from pathlib import Path
import gzip,hashlib,io,json,os,stat,zipfile
from bounded_arithmetic import count
MAX_FILE=8*1024**2
MAX_DECODED=16*1024**2
MAX_TOTAL=128*1024**2
FAILURE_RESERVE=1024**2
def jb(x):return (json.dumps(x,sort_keys=True,separators=(',',':'),ensure_ascii=False,allow_nan=False)+'\n').encode()
def pin(b):return {'bytes':len(b),'sha256':hashlib.sha256(b).hexdigest()}
class Reader:
 def __init__(self,path,manifest):
  self.path=Path(path);self.manifest=manifest;self.files=manifest['files'];self.read_files=set();self.cache={};self.cache_bytes=0
  self.fd=os.open(self.path,os.O_RDONLY|os.O_NOFOLLOW);self.file=os.fdopen(self.fd,'rb')
  st=os.fstat(self.file.fileno())
  if not stat.S_ISREG(st.st_mode) or st.st_nlink!=1 or st.st_size!=manifest['archive']['bytes']:raise ValueError('archive ordinary file/size')
  self.version=(st.st_dev,st.st_ino,st.st_size,st.st_mtime_ns)
  if hashlib.file_digest(self.file,'sha256').hexdigest()!=manifest['archive']['sha256']:raise ValueError('archive complete SHA')
  self.file.seek(0);self.z=zipfile.ZipFile(self.file)
 def clear_world_cache(self):self.cache.clear();self.cache_bytes=0
 def raw(self,key):
  if key not in self.files:raise ValueError('undeclared input '+key)
  ident=self.files[key];h=ident['sha256']
  if ident['bytes']>MAX_FILE:raise ValueError('compressed input file bound')
  self.read_files.add(key);count('logical_input_reads')
  if h in self.cache:return self.cache[h]
  info=self.z.getinfo('assets/'+h)
  if info.file_size!=ident['bytes']:raise ValueError('asset declared length')
  b=self.z.read(info)
  if pin(b)!=ident:raise ValueError('asset original bytes '+key)
  count('physical_asset_reads');count('physical_asset_bytes',len(b))
  if self.cache_bytes+len(b)<=32*1024**2:self.cache[h]=b;self.cache_bytes+=len(b)
  return b
 def decoded(self,key):
  b=self.raw(key)
  if b[:2]==b'\x1f\x8b':
   with gzip.GzipFile(fileobj=io.BytesIO(b)) as f:b=f.read(MAX_DECODED+1)
  if len(b)>MAX_DECODED:raise ValueError('decoded input byte cap')
  return b
 def json(self,key):return json.loads(self.decoded(key))
 def assert_stable(self):
  s=os.fstat(self.file.fileno())
  if (s.st_dev,s.st_ino,s.st_size,s.st_mtime_ns)!=self.version:raise ValueError('archive changed during diagnosis')
 def close(self):self.z.close();self.file.close()
class Writer:
 def __init__(self,root):
  self.root=Path(root);self.root.mkdir(parents=True,exist_ok=False);self.bytes=0;self.files=[]
 def save(self,name,b,failure=False):
  p=Path(name)
  if p.is_absolute() or '..' in p.parts or len(self.files)>=4096:raise ValueError('output name/count')
  limit=MAX_TOTAL if failure else MAX_TOTAL-FAILURE_RESERVE
  if len(b)>MAX_FILE or self.bytes+len(b)>limit:raise ValueError('write-before output budget')
  self.bytes+=len(b);target=self.root/p;target.parent.mkdir(parents=True,exist_ok=True)
  with target.open('xb') as f:f.write(b);f.flush();os.fsync(f.fileno())
  ident={'name':name,**pin(b)};self.files.append(ident);return ident
 def json(self,name,x,failure=False):
  b=jb(x)
  if name.endswith('.gz'):b=gzip.compress(b,mtime=0)
  return self.save(name,b,failure)
 def failed_identity(self,kind,context,lhs,rhs):
  witness={'kind':kind,'context':context,'lhs_exact':str(lhs),'rhs_exact':str(rhs),
   'no_tolerance_relaxation':True,'full_source_operands_retained_in_pinned_inputs':True}
  self.json('IDENTITY_FAILURE.json',witness,failure=True)
  raise ArithmeticError(kind+' exact identity failed; durable witness saved')
 def finish(self):
  result=self.json('OUTPUT_MANIFEST.json',self.files.copy(),failure=True)
  for d in sorted((p for p in self.root.rglob('*') if p.is_dir()),reverse=True):
   fd=os.open(d,os.O_RDONLY|os.O_DIRECTORY);os.fsync(fd);os.close(fd)
  fd=os.open(self.root,os.O_RDONLY|os.O_DIRECTORY);os.fsync(fd);os.close(fd)
  return result
