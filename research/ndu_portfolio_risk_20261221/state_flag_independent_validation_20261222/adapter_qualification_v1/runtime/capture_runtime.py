import sys,os,stat,json,hashlib
from pathlib import Path
root=Path('/home/qian-qi/.cache/hepta-ndu-mnist-adapter-qualification-282018167c22-v1')
prior=json.loads((root/'RUNTIME_METADATA.json').read_text())
runtime=prior['runtime']
site=Path(runtime['numpy_site'])
paths=set(runtime['files'])
for p in (site/'numpy').rglob('*'):
 if p.is_file() and (p.suffix=='.py' or p.suffix=='.so'):
  paths.add(str(p.resolve(strict=True)))
assert len(paths)<5000
def identity(name):
 p=Path(name);a=p.lstat();assert stat.S_ISREG(a.st_mode)
 h=hashlib.sha256()
 with p.open('rb') as f:
  for block in iter(lambda:f.read(1024*1024),b''):h.update(block)
 z=p.lstat()
 assert all(getattr(a,k)==getattr(z,k) for k in ('st_dev','st_ino','st_size','st_mtime_ns','st_ctime_ns'))
 return dict(bytes=z.st_size,sha256=h.hexdigest())
files={name:identity(name) for name in sorted(paths)}
assert all(files[k]==v for k,v in runtime['files'].items())
runtime['files']=files
raw=(json.dumps(runtime,sort_keys=True,separators=(',',':'))+'\n').encode()
assert len(raw)<=2*1024*1024
out=root/'RUNTIME_PACKAGE_FILES.json'
with out.open('xb') as f:f.write(raw);f.flush();os.fsync(f.fileno())
receipt=dict(file=str(out),bytes=len(raw),sha256=hashlib.sha256(raw).hexdigest(),selected_files=len(files),candidate_imports=0,numpy_imports=0,adapter_calls=0,model_calls=0,scope='Installed NumPy Python and native module files plus prior selected runtime identities; not a complete ABI or OS closure')
r=(json.dumps(receipt,sort_keys=True,indent=2)+'\n').encode()
with (root/'RUNTIME_PACKAGE_FILES_RECEIPT.json').open('xb') as f:f.write(r);f.flush();os.fsync(f.fileno())
print(json.dumps(receipt,sort_keys=True),flush=True)
