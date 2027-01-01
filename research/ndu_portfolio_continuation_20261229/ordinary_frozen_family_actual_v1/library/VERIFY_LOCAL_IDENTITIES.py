import os,stat,hashlib,json,resource,sys
resource.setrlimit(resource.RLIMIT_AS,(134217728,134217728));resource.setrlimit(resource.RLIMIT_CPU,(10,10))
rows=json.loads("[{\"tag\":\"frozen_family_selection\",\"path\":\"/tmp/ndu-frozen-family-selection-ordinary6-ca8ebade3ce1-v1/host/ORDINARY_TEST_ORIGINALS.zip\",\"bytes\":137473,\"sha256\":\"7d0d9aeb5d3832d387d0fb4f7c0836c5268af3cc8b850ecda58cc534ac1f0155\",\"library_file_id\":\"libfile_fde3_f-48cc3c1ea55481919e062b718eb66163_8da960a3c0b48191a74898256d846263\",\"file_name\":\"ORDINARY_TEST_ORIGINALS(6).zip\",\"version\":0,\"xattrs\":[{\"name\":\"user.library-file-version\",\"value\":\"0\"},{\"name\":\"user.library-file-id\",\"value\":\"libfile_fde3_f-48cc3c1ea55481919e062b718eb66163_8da960a3c0b48191a74898256d846263\"}]}]")
results=[]
for r in rows:
 out={'tag':r['tag'],'path':r['path'],'library_file_id':r['library_file_id'],'version':r['version']}
 try:
  st=os.lstat(r['path'])
  if not stat.S_ISREG(st.st_mode) or st.st_size!=r['bytes'] or st.st_size>2097152: raise ValueError('REGULAR_SIZE')
  fd=os.open(r['path'],os.O_RDONLY|os.O_NOFOLLOW)
  try:
   data=os.read(fd,2097153)
   if len(data)!=r['bytes'] or hashlib.sha256(data).hexdigest()!=r['sha256']: raise ValueError('ORIGINAL_ZIP_IDENTITY')
  finally: os.close(fd)
  attrs={a['name']:a['value'] for a in r['xattrs']}
  for name,value in attrs.items(): os.setxattr(r['path'],name,value.encode('utf-8'),follow_symlinks=False)
  actual={name:os.getxattr(r['path'],name,follow_symlinks=False).decode('utf-8') for name in attrs}
  if actual!=attrs: raise ValueError('XATTR_EXACT')
  out.update(passed=True,bytes=len(data),sha256=hashlib.sha256(data).hexdigest(),actual_xattrs=actual)
 except BaseException as exc: out.update(passed=False,error_type=type(exc).__name__,error=str(exc))
 results.append(out)
print(json.dumps({'schema':'hepta.library-original-zip-identity.v1','results':results,'scientific_calls':0},sort_keys=True,separators=(',',':')),flush=True)
if not all(r['passed'] for r in results): sys.exit(1)
