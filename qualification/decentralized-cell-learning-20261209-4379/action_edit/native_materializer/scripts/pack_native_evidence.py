import gzip,hashlib,io,json,pathlib,stat,tarfile
root=pathlib.Path('/home/qian-qi/HeptaRuntimeTasks/cellhead-exposed-repair-4379-v1')
paths=[root/'BINARY_FREEZE.json',root/'UNPACK_RECEIPT.json']
for directory in ['inputs','lp-native-v1','slsqp-native-v1']:
 paths.extend(p for p in (root/directory).rglob('*') if p.is_file())
paths=sorted(paths)
assert len(paths)<=512
entries=[];blobs={}
for path in paths:
 st=path.lstat();assert stat.S_ISREG(st.st_mode) and st.st_size<=16777216
 raw=path.read_bytes();digest=hashlib.sha256(raw).hexdigest();blobs.setdefault(digest,raw)
 entries.append({'path':str(path.relative_to(root)),'bytes':len(raw),'sha256':digest,'mode':stat.S_IMODE(st.st_mode)})
notes=[]
try:json.loads((root/'UNPACK_RECEIPT.json').read_bytes())
except ValueError:notes.append('UNPACK_RECEIPT.json contains a literal backslash-n suffix; retained byte-for-byte. The durable successful unpack job stdout and file hashes are the valid receipts.')
manifest={'schema':'hepta.content-addressed-evidence-archive.v1','source_root':str(root),'files':entries,'logical_bytes':sum(x['bytes'] for x in entries),'unique_bytes':sum(len(x) for x in blobs.values()),'unique_blobs':len(blobs),'excluded_executables':True,'notes':notes}
raw_manifest=(json.dumps(manifest,sort_keys=True,indent=2)+'\n').encode()
with (root/'NATIVE_EVIDENCE_V1_INDEX.json').open('xb') as f:f.write(raw_manifest)
out=root/'NATIVE_EVIDENCE_V1.tar.gz'
with out.open('xb') as f:
 with gzip.GzipFile(filename='',fileobj=f,mode='wb',mtime=0) as gz:
  with tarfile.open(fileobj=gz,mode='w') as tar:
   values={'INDEX.json':raw_manifest,**{'blobs/'+k:v for k,v in sorted(blobs.items())}}
   for name,raw in values.items():
    item=tarfile.TarInfo(name);item.size=len(raw);item.mode=0o600;item.mtime=0;tar.addfile(item,io.BytesIO(raw))
with out.open('rb') as f:archive_sha=hashlib.file_digest(f,'sha256').hexdigest()
print(json.dumps({'archive':str(out),'bytes':out.stat().st_size,'sha256':archive_sha,'files':len(entries),'unique_blobs':len(blobs),'logical_bytes':manifest['logical_bytes'],'unique_bytes':manifest['unique_bytes'],'notes':notes}))

