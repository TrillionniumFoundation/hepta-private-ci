import hashlib,json,os,sys
from pathlib import Path
sys.dont_write_bytecode=True
p=Path('/home/qian-qi/work/ndu-missing-text-readonly-29c21622-20261227-v3.SOURCE_PACKET.json')
raw=p.read_bytes()
assert len(raw)==245007 and hashlib.sha256(raw).hexdigest()=='60d78a485145ffdd8729aa2e787c8919f8bc00a457796b450428daa3cc2827ac'
x=json.loads(raw);root=Path(x['root'])
assert str(root)=='/home/qian-qi/work/ndu-missing-text-readonly-29c21622-20261227-v3' and not root.exists() and x['new_scientific_calls']==0
root.mkdir(mode=0o700)
def write(p,b):
 p.parent.mkdir(parents=True,exist_ok=True)
 with p.open('xb') as f:f.write(b);f.flush();os.fsync(f.fileno())
 assert p.read_bytes()==b
for name,text in x['source_files'].items():
 rel=Path(name);assert not rel.is_absolute() and '..' not in rel.parts
 write(root/'source'/rel,text.encode())
for name,text in x['input_files'].items():
 assert Path(name).name==name
 write(root/'inputs'/name,text.encode())
write(root/'INPUT_BINDING.json',x['input_binding'].encode())
assert hashlib.sha256((root/'source/SOURCE_MANIFEST.json').read_bytes()).hexdigest()==x['source_manifest_sha256']
assert hashlib.sha256((root/'INPUT_BINDING.json').read_bytes()).hexdigest()==x['input_binding_sha256']
fd=os.open(root,os.O_RDONLY|os.O_DIRECTORY);os.fsync(fd);os.close(fd)
os.execv('/usr/bin/python3.14',['/usr/bin/python3.14','-I','-B',str(root/'source/run_missing_text_readonly.py'),'--source-manifest',x['source_manifest_sha256'],'--input-sha256',x['input_binding_sha256']])
