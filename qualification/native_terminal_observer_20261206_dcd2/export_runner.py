import base64,hashlib,json,pathlib,zlib
root=pathlib.Path('/home/qian-qi/hepta-observer-server-dcd208d0bfcd');out=root/'export_01';out.mkdir()
source=root/'source'
receipt=json.loads((root/'attempt_02/receipt.json').read_text())
assert receipt['status']=='passed' and receipt['test_started'] is True
files=[]
for p,wanted in receipt['before'].items():
 data=(source/p).read_bytes();assert hashlib.sha256(data).hexdigest()==wanted,p
 files.append({'path':p,'content':data.decode()})
prefix='qualification/native_terminal_observer_20261206_dcd2/'
for directory in ['materialize_01','attempt_01','attempt_02']:
 for p in sorted((root/directory).iterdir()):
  if p.is_file():
   data=p.read_bytes()
   assert len(data)<1_048_576,str(p)
   files.append({'path':prefix+str(p.relative_to(root)),'content':data.decode()})
manifest=[{'path':f['path'],'bytes':len(f['content'].encode()),'sha256':hashlib.sha256(f['content'].encode()).hexdigest()} for f in files]
(out/'MANIFEST.json').write_text(json.dumps(manifest,indent=2)+'\n')
files.append({'path':prefix+'NATIVE_EXPORT_MANIFEST.json','content':(out/'MANIFEST.json').read_text()})
pack=zlib.compress(json.dumps(files,ensure_ascii=False).encode(),9)
with (out/'PACK.zlib').open('xb') as f:f.write(pack)
print(base64.b64encode(pack).decode(),flush=True)
