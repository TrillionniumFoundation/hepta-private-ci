"""Normal CPU600 source template. Unbound protocol constant refuses execution."""
import hashlib,io,json,os,re,stat,sys,zipfile
from pathlib import Path
FROZEN_PROTOCOL_SHA256=None
EXPECTED_PRIVATE_MANIFEST_SHA256=None  # Render after normal metadata and protocol freeze.
SOURCE_ARCHIVE_ID={'bytes': 77229, 'sha256': '443f7a2cb520a0853b655aba60382f7eedce64a6005f53d5a15be08d00995c24'}
def need(v,m):
 if not v:raise ValueError(m)
def canonical(v):return json.dumps(v,sort_keys=True,separators=(',',':'),ensure_ascii=True,allow_nan=False).encode()
def identity(b):return {'bytes':len(b),'sha256':hashlib.sha256(b).hexdigest()}
def read_owned(path,cap,pin=None):
 fd=os.open(path,os.O_RDONLY|os.O_NOFOLLOW|os.O_NONBLOCK)
 try:
  a=os.fstat(fd)
  need(stat.S_ISREG(a.st_mode) and a.st_nlink==1 and a.st_uid==os.getuid() and not a.st_mode&0o077,'Private regular single-link input')
  need(0<a.st_size<=cap,'Input byte cap')
  with os.fdopen(os.dup(fd),'rb') as f:b=f.read(cap+1)
  z=os.fstat(fd)
  need(all(getattr(a,k)==getattr(z,k) for k in ('st_dev','st_ino','st_size','st_mtime_ns','st_ctime_ns')) and len(b)==a.st_size,'Changed input')
  need(pin is None or identity(b)==pin,'Input identity')
  return b
 finally:os.close(fd)
def write_private(root,name,b):
 p=Path(name);need(not p.is_absolute() and '..' not in p.parts and p.as_posix()==name,'Relative archive member')
 for q in p.parts[:-1]:
  root=root/q
  if not root.exists():root.mkdir(mode=0o700)
  need(root.is_dir() and not root.is_symlink(),'Private source directory')
 target=root/p.name
 fd=os.open(target,os.O_WRONLY|os.O_CREAT|os.O_EXCL,0o600)
 with os.fdopen(fd,'wb') as f:
  need(f.write(b)==len(b),'Source write incomplete');f.flush();os.fsync(f.fileno())
def main():
 need(type(FROZEN_PROTOCOL_SHA256) is str and re.fullmatch('[0-9a-f]{64}',FROZEN_PROTOCOL_SHA256),'Frozen protocol is not bound')
 need(type(EXPECTED_PRIVATE_MANIFEST_SHA256) is str and re.fullmatch('[0-9a-f]{64}',EXPECTED_PRIVATE_MANIFEST_SHA256),'Frozen private manifest is not bound')
 private=Path(os.environ['HEPTA_PRIVATE_INPUT_ROOT'])
 need(private.is_absolute() and private.is_dir() and not private.is_symlink(),'Normal private input root')
 raw=read_owned(private/'batch-protocol.json',131072)
 need(hashlib.sha256(raw).hexdigest()==FROZEN_PROTOCOL_SHA256,'Externally pinned protocol')
 p=json.loads(raw);need(canonical(p)==raw,'Canonical protocol')
 need(p['schema']=='pft.real-physical-prior-normal-owner-contract.v2' and p['state']=='FROZEN_OWNER_RECEIPTS_REQUIRED','No execution from prepared protocol')
 parent=p['parent'];index=p['batch_index']
 need(parent in ('configured_parent','latest_retained') and type(index) is int and index in (0,1),'One fixed parent/batch')
 need(p['source_archive']['identity']==SOURCE_ARCHIVE_ID and len(p['sources'])==23,'Frozen science archive')
 arc=read_owned(private/'frozen-sources.zip',4<<20,SOURCE_ARCHIVE_ID)
 z=zipfile.ZipFile(io.BytesIO(arc));names=z.namelist()
 need(len(names)==24 and len(set(names))==24 and set(names)==set(p['sources'])|{'SOURCE_ARCHIVE_MANIFEST.json'},'Exact archive whitelist')
 mi=z.getinfo('SOURCE_ARCHIVE_MANIFEST.json')
 need(0<mi.file_size<=65536 and not mi.is_dir() and not mi.flag_bits&1,'Archive manifest bound')
 with z.open(mi) as f:manifest_raw=f.read(65537)
 need(len(manifest_raw)==mi.file_size,'Archive manifest length')
 manifest=json.loads(manifest_raw)
 need(canonical(manifest)==manifest_raw and manifest==p['source_archive']['manifest'] and manifest['files']==p['sources'],'Archive/source roster binding')
 hi=z.getinfo('owner_receipts.py');hs=p['sources']['owner_receipts.py']
 need(hi.file_size==hs['bytes'] and hi.file_size<=65536 and not hi.is_dir() and not hi.flag_bits&1,'Frozen owner helper member')
 with z.open(hi) as f:hb=f.read(hs['bytes']+1)
 need(identity(hb)==hs,'Frozen owner helper bytes')
 owner={'__file__':'frozen/owner_receipts.py','__name__':'frozen_normal_owner_receipts'}
 exec(compile(hb,owner['__file__'],'exec'),owner)
 link=owner['capture_before'](p,raw,FROZEN_PROTOCOL_SHA256,EXPECTED_PRIVATE_MANIFEST_SHA256,
       Path(__file__).absolute(),Path.cwd(),private)
 root=Path.cwd()/('prior_science_'+parent+'_'+str(index));root.mkdir(mode=0o700,exist_ok=False)
 count=0
 for name,spec in sorted(p['sources'].items()):
  info=z.getinfo(name)
  need(not info.is_dir() and stat.S_ISREG(info.external_attr>>16) and info.file_size==spec['bytes'] and not info.flag_bits&1,'Regular frozen archive source')
  with z.open(info) as f:b=f.read(spec['bytes']+1)
  need(identity(b)==spec,'Frozen member bytes');count+=len(b)
  need(count<=2<<20,'Total source bytes');write_private(root,name,b)
 need(count==manifest['total_bytes'],'Archive aggregate')
 targets={'basis':(parent+'.basis.private.npz','original-basis.npz'),
          'global_contract':(parent+'.global_contract.private.json','global-contract.json'),
          'batch_contract':(parent+'.batch'+str(index)+'.contract.private.json','batch-contract.json')}
 for key,(leaf,flat) in targets.items():
  entry=p['input'][key];need(entry['path']=='inputs/'+leaf,'Fixed source input layout')
  b=read_owned(private/flat,4<<20,entry['identity']);write_private(root,entry['path'],b)
 write_private(root,'BATCH_PROTOCOL.private.json',raw)
 link_raw=canonical(link);need(len(link_raw)<=65536,'Owner observation link bound')
 write_private(root,'OWNER_RECEIPTS.before.private.json',link_raw)
 os.environ['PFT_OWNER_LINK_PATH']=str(root/'OWNER_RECEIPTS.before.private.json')
 os.environ['PFT_OWNER_LINK_SHA256']=hashlib.sha256(link_raw).hexdigest()
 os.execv(sys.executable,[sys.executable,'-I','-B',str(root/'run_one_prior_batch.py'),'BATCH_PROTOCOL.private.json',FROZEN_PROTOCOL_SHA256])
if __name__=='__main__':main()
