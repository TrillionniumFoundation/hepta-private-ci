import sys,os,json,stat,hashlib,errno
payload=json.load(sys.stdin);rows=[];okay=True
for item in payload["entries"]:
 row={"path":item["path"],"library_file_id":item["library_file_id"],"passed":False}
 try:
  fd=os.open(item["path"],os.O_RDONLY|os.O_NOFOLLOW)
  try:
   s=os.fstat(fd)
   if not stat.S_ISREG(s.st_mode) or s.st_uid!=os.getuid() or not 0<=s.st_size<=2<<20:raise ValueError("OWNED_FILE")
   b=bytearray()
   while len(b)<=2<<20:
    x=os.read(fd,min(65536,(2<<20)+1-len(b)))
    if not x:break
    b.extend(x)
  finally:os.close(fd)
  if len(b)!=item["expected_bytes"] or hashlib.sha256(b).hexdigest()!=item["expected_sha256"]:raise ValueError("FILE_IDENTITY")
  try:old=os.getxattr(item["path"],"user.library-file-id").decode("utf-8")
  except OSError as e:
   if e.errno==errno.ENODATA:old=None
   else:raise
  if old is not None and old!=item["library_file_id"]:raise ValueError("DIFFERENT_LIBRARY_IDENTITY")
  attrs=item["xattrs"]
  if type(attrs) is not list or any(type(a) is not dict or type(a.get("name")) is not str or type(a.get("value")) is not str for a in attrs):raise ValueError("XATTR_SCHEMA")
  desired={a["name"]:a["value"] for a in attrs};desired["user.library-file-id"]=item["library_file_id"]
  for name,value in desired.items():os.setxattr(item["path"],name,value.encode("utf-8"))
  observed={name:os.getxattr(item["path"],name).decode("utf-8") for name in desired}
  if observed!=desired:raise ValueError("XATTR_READBACK")
  row.update(passed=True,bytes=len(b),sha256=hashlib.sha256(b).hexdigest(),xattrs=observed)
 except BaseException as e:
  row.update(error_type=type(e).__name__,error=str(e));okay=False
 rows.append(row)
print(json.dumps({"schema":"hepta.ordinary.library-local-identity.v1","passed":okay,"files":rows,"scientific_calls":0},sort_keys=True))
raise SystemExit(0 if okay else 1)
