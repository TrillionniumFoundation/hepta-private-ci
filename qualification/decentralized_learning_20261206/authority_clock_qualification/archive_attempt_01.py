import pathlib,json,hashlib,tarfile,io,gzip,base64,stat
root=pathlib.Path('/home/qian-qi/hepta-authority-clock-dcd208d0bfcd')
out=root/'archive'
out.mkdir(mode=0o700)
paths=sorted(p for p in (root/'attempt_01').rglob('*') if p.is_file())
paths+=sorted(p for p in (root/'staging').rglob('*') if p.is_file())
paths.append(root/'run_attempt_01.py')
entries=[]
memory=io.BytesIO()
with tarfile.open(fileobj=memory,mode='w',format=tarfile.USTAR_FORMAT) as archive:
 for path in sorted(paths):
  m=path.lstat()
  if not stat.S_ISREG(m.st_mode) or m.st_nlink!=1: raise RuntimeError('nonregular or linked evidence: '+str(path))
  data=path.read_bytes(); name=str(path.relative_to(root))
  entry={'path':name,'bytes':len(data),'sha256':hashlib.sha256(data).hexdigest()}
  entries.append(entry)
  info=tarfile.TarInfo(name);info.size=len(data);info.mode=0o600;info.mtime=0;info.uid=0;info.gid=0;info.uname='';info.gname=''
  archive.addfile(info,io.BytesIO(data))
payload=gzip.compress(memory.getvalue(),compresslevel=9,mtime=0)
(out/'native_clock_attempt_01.tar.gz').write_bytes(payload)
encoded=base64.b64encode(payload).decode()
parts=[]
for i,offset in enumerate(range(0,len(encoded),60000)):
 content=encoded[offset:offset+60000]+'\n';name=f'archive.part{i:02d}.b64'
 (out/name).write_text(content)
 parts.append({'name':name,'bytes':len(content),'sha256':hashlib.sha256(content.encode()).hexdigest()})
manifest={'schema':'hepta.host-clock.full-native-archive.v1','job_id':'1a24b4c3da4-e37d-13d54','member_count':len(entries),'uncompressed_tar_bytes':len(memory.getvalue()),'archive_bytes':len(payload),'archive_sha256':hashlib.sha256(payload).hexdigest(),'parts':parts,'files':entries}
(out/'MANIFEST.json').write_text(json.dumps(manifest,indent=2)+'\n')
print(json.dumps({'archive_bytes':len(payload),'archive_sha256':manifest['archive_sha256'],'member_count':len(entries),'parts':parts}),flush=True)
