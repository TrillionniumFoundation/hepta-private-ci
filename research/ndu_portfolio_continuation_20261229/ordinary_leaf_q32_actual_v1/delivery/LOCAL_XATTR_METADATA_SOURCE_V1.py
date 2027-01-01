import os,json,base64,hashlib,errno,stat,resource
from pathlib import Path
resource.setrlimit(resource.RLIMIT_AS,(268435456,268435456));resource.setrlimit(resource.RLIMIT_CPU,(10,10));os.umask(0o077)
rows=json.loads(base64.b64decode("W3sidGFnIjoiam9pbnRfbGVhZiIsInBhdGgiOiIvdG1wL25kdS1qb2ludC1ib3VuZGVkLWxlYWYtb3JkaW5hcnk5LWNhOGViYWRlM2NlMS12MS9ob3N0L09SRElOQVJZX1RFU1RfT1JJR0lOQUxTLnppcCIsImJ5dGVzIjo3NjI3MCwic2hhMjU2IjoiZjBjZDY2OWMwNmJkYTI3NjlhMDdhY2U4NWI5NjNjYmJmNGM1M2Q0YWU0NTNkMDdhMGM0NzE5NzI2NjI1NWY5OSIsImxpYnJhcnkiOnsib3BlcmF0aW9uIjoiY3JlYXRlX2xpYnJhcnlfZmlsZSIsInN0YXR1cyI6InN1Y2NlZWRlZCIsInBhdGgiOiIvT1JESU5BUllfVEVTVF9PUklHSU5BTFMoMikuemlwIiwiZmlsZV9pZCI6ImZpbGVfMDAwMDAwMDBhMjE4OTFmNTg5YjZmNmE0NmQ3NmNjMWMiLCJsaWJyYXJ5X2ZpbGVfaWQiOiJsaWJmaWxlX2ZkZTNfZi1lN2VmOTU3YmVjNDQ4MTkxYjI4OTQzYTY3NmIwMWUyMV84ZGE5NjBhM2MwYjQ4MTkxYTc0ODk4MjU2ZDg0NjI2MyIsImZpbGVfbmFtZSI6Ik9SRElOQVJZX1RFU1RfT1JJR0lOQUxTKDIpLnppcCIsImN1cnJlbnRfdmVyc2lvbl9udW1iZXIiOjAsInJlc3RvcmVkX2Zyb21fdmVyc2lvbl9udW1iZXIiOm51bGwsInhhdHRycyI6W3sibmFtZSI6InVzZXIubGlicmFyeS1maWxlLXZlcnNpb24iLCJ2YWx1ZSI6IjAifV0sImRpcmVjdG9yeV9pZCI6InBlcnNvbmFsLXJvb3Q6djEiLCJtaW1lX3R5cGUiOiJhcHBsaWNhdGlvbi96aXAiLCJsaWJyYXJ5X2FydGlmYWN0X3R5cGUiOiJvdGhlciIsImZpbGVfc2l6ZV9ieXRlcyI6NzYyNzAsImV4dGVybmFsX2Nvbm5lY3RvcnNfYWNjZXNzZWQiOmZhbHNlfSwiYXR0cnMiOnsidXNlci5saWJyYXJ5LWZpbGUtdmVyc2lvbiI6IjAiLCJ1c2VyLmxpYnJhcnktZmlsZS1pZCI6ImxpYmZpbGVfZmRlM19mLWU3ZWY5NTdiZWM0NDgxOTFiMjg5NDNhNjc2YjAxZTIxXzhkYTk2MGEzYzBiNDgxOTFhNzQ4OTgyNTZkODQ2MjYzIn19LHsidGFnIjoicTMyX2JyaWRnZSIsInBhdGgiOiIvdG1wL25kdS1wMjU2LXEzMi1vcmRpbmFyeTEwLWNhOGViYWRlM2NlMS12MS9ob3N0L09SRElOQVJZX1RFU1RfT1JJR0lOQUxTLnppcCIsImJ5dGVzIjo3OTgxOCwic2hhMjU2IjoiZTEwOWM1MWRmMTE2MmIyMTYxN2VlMWY5ZWRiYTBjYmY4YzI3ZWI5ZjFiNjRhMjNlZDY1NzQwZWJiMzNiYTEyNSIsImxpYnJhcnkiOnsib3BlcmF0aW9uIjoiY3JlYXRlX2xpYnJhcnlfZmlsZSIsInN0YXR1cyI6InN1Y2NlZWRlZCIsInBhdGgiOiIvT1JESU5BUllfVEVTVF9PUklHSU5BTFMoMykuemlwIiwiZmlsZV9pZCI6ImZpbGVfMDAwMDAwMDA5NjA0OTFmNWJhYzIxNTBkMTIyZGY1YzQiLCJsaWJyYXJ5X2ZpbGVfaWQiOiJsaWJmaWxlX2ZkZTNfZi02MzY3ZjNiZGNlNmM4MTkxYTE4ZDFkZTI0YmYzMjM2N184ZGE5NjBhM2MwYjQ4MTkxYTc0ODk4MjU2ZDg0NjI2MyIsImZpbGVfbmFtZSI6Ik9SRElOQVJZX1RFU1RfT1JJR0lOQUxTKDMpLnppcCIsImN1cnJlbnRfdmVyc2lvbl9udW1iZXIiOjAsInJlc3RvcmVkX2Zyb21fdmVyc2lvbl9udW1iZXIiOm51bGwsInhhdHRycyI6W3sibmFtZSI6InVzZXIubGlicmFyeS1maWxlLXZlcnNpb24iLCJ2YWx1ZSI6IjAifV0sImRpcmVjdG9yeV9pZCI6InBlcnNvbmFsLXJvb3Q6djEiLCJtaW1lX3R5cGUiOiJhcHBsaWNhdGlvbi96aXAiLCJsaWJyYXJ5X2FydGlmYWN0X3R5cGUiOiJvdGhlciIsImZpbGVfc2l6ZV9ieXRlcyI6Nzk4MTgsImV4dGVybmFsX2Nvbm5lY3RvcnNfYWNjZXNzZWQiOmZhbHNlfSwiYXR0cnMiOnsidXNlci5saWJyYXJ5LWZpbGUtdmVyc2lvbiI6IjAiLCJ1c2VyLmxpYnJhcnktZmlsZS1pZCI6ImxpYmZpbGVfZmRlM19mLTYzNjdmM2JkY2U2YzgxOTFhMThkMWRlMjRiZjMyMzY3XzhkYTk2MGEzYzBiNDgxOTFhNzQ4OTgyNTZkODQ2MjYzIn19XQ==",validate=True));out=[]
for r in rows:
 p=Path(r["path"])
 if p.is_symlink() or p.resolve()!=p: raise ValueError("LOCAL_PATH")
 fd=os.open(p,os.O_RDONLY|os.O_NOFOLLOW)
 try:
  st=os.fstat(fd)
  if not stat.S_ISREG(st.st_mode) or st.st_size!=r["bytes"] or st.st_size>2097152: raise ValueError("LOCAL_SIZE")
  data=bytearray()
  while len(data)<=2097152:
   part=os.read(fd,min(65536,2097153-len(data)))
   if not part: break
   data.extend(part)
 finally: os.close(fd)
 if len(data)!=r["bytes"] or hashlib.sha256(data).hexdigest()!=r["sha256"]: raise ValueError("LOCAL_ARCHIVE_CHANGED")
 for name,value in r["attrs"].items():
  if not name.startswith("user.") or not isinstance(value,str): raise ValueError("XATTR_TYPE")
  b=value.encode("utf-8")
  try: old=os.getxattr(p,name)
  except OSError as e:
   if e.errno!=errno.ENODATA: raise
   old=None
  if old is not None and old!=b: raise ValueError("EXISTING_IDENTITY_CONFLICT")
  os.setxattr(p,name,b)
  if os.getxattr(p,name)!=b: raise ValueError("XATTR_READBACK")
 out.append({"tag":r["tag"],"path":str(p),"bytes":len(data),"sha256":r["sha256"],"library_file_id":r["library"]["library_file_id"],"version":r["library"]["current_version_number"],"attributes":r["attrs"],"exact":True})
raw=(json.dumps({"schema":"hepta.ordinary-library-identity-readback.v1","files":out,"test_invocations":0},sort_keys=True,separators=(",",":"))+"\n").encode()
path=Path("/tmp/ndu-ordinary-leaf-q32-preparation-ca8ebade3ce1-v1/LIBRARY_IDENTITY_READBACK_V1.json")
f=os.open(path,os.O_WRONLY|os.O_CREAT|os.O_EXCL,0o600)
try:
 view=memoryview(raw)
 while view:
  n=os.write(f,view)
  if n<=0: raise OSError("SHORT_WRITE")
  view=view[n:]
 os.fsync(f)
finally: os.close(f)
print(raw.decode(),end="",flush=True)
