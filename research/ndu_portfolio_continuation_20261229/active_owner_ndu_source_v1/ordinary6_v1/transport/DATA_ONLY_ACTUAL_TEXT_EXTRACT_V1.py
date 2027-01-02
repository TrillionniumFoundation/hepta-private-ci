import hashlib,io,json,os,resource,signal,stat,sys,zipfile
def alarm(*args):raise TimeoutError("READ_ONLY_ACTUAL_EXTRACT_30S")
signal.signal(signal.SIGALRM,alarm);signal.setitimer(signal.ITIMER_REAL,30)
resource.setrlimit(resource.RLIMIT_AS,(256<<20,256<<20))
resource.setrlimit(resource.RLIMIT_CPU,(15,15))
path=ARGS["path"];fd=None;primary=None;data=bytearray()
try:
 fd=os.open(path,os.O_RDONLY|os.O_NOFOLLOW);before=os.fstat(fd)
 if not stat.S_ISREG(before.st_mode) or before.st_uid!=os.getuid() or before.st_size!=ARGS["bytes"] or before.st_size>32<<20:raise ValueError("ZIP_DOMAIN")
 while len(data)<=before.st_size:
  block=os.read(fd,min(65536,before.st_size+1-len(data)))
  if not block:break
  data.extend(block)
 after=os.fstat(fd)
 if len(data)!=before.st_size or (before.st_dev,before.st_ino,before.st_size,before.st_mtime_ns)!=(after.st_dev,after.st_ino,after.st_size,after.st_mtime_ns):raise ValueError("ZIP_STABLE")
except BaseException as error:primary=(error,error.__traceback__)
finally:
 if fd is not None:
  try:os.close(fd)
  except BaseException as error:
   if primary is None:primary=(error,error.__traceback__)
if primary:raise primary[0].with_traceback(primary[1])
if hashlib.sha256(data).hexdigest()!=ARGS["sha256"]:raise ValueError("ZIP_SHA")
names=["actual/RUN_ORIGINAL.json","actual/SOURCE_BEFORE.json","actual/ENVIRONMENT_BEFORE.json","actual/SUPERVISOR_COMMAND.json","actual/unittest.stdout.log","actual/unittest.stderr.log","actual/SUPERVISION.json","actual/SOURCE_AFTER.json","actual/TERMINAL.json","ARCHIVE_MANIFEST.json"]
rows=[];z=None;primary=None
try:
 z=zipfile.ZipFile(io.BytesIO(data),"r");infos=z.infolist()
 if len(infos)!=468 or len({i.filename for i in infos})!=468 or sum(i.file_size for i in infos)>32<<20:raise ValueError("COMPLETE_ZIP_COUNTS")
 for name in names:
  info=z.getinfo(name)
  if not 0<=info.file_size<=2<<20:raise ValueError("MEMBER_CAP")
  f=None;first=None;raw=bytearray()
  try:
   f=z.open(info)
   while len(raw)<=info.file_size:
    block=f.read(min(65536,info.file_size+1-len(raw)))
    if not block:break
    raw.extend(block)
   if len(raw)!=info.file_size:raise ValueError("MEMBER_LENGTH")
  except BaseException as error:first=(error,error.__traceback__)
  finally:
   if f is not None:
    try:f.close()
    except BaseException as error:
     if first is None:first=(error,error.__traceback__)
  if first:raise first[0].with_traceback(first[1])
  raw=bytes(raw);rows.append({"path":name,"bytes":len(raw),"sha256":hashlib.sha256(raw).hexdigest(),"git_blob":hashlib.sha1(b"blob "+str(len(raw)).encode()+b"\0"+raw).hexdigest(),"text":raw.decode("utf-8")})
except BaseException as error:primary=(error,error.__traceback__)
finally:
 if z is not None:
  try:z.close()
  except BaseException as error:
   if primary is None:primary=(error,error.__traceback__)
if primary:raise primary[0].with_traceback(primary[1])
manifest=json.loads(rows[-1]["text"]);index={r["path"]:r for r in manifest["originals"]}
for row in rows[:-1]:
 if any(row[k]!=index[row["path"]][k] for k in ("bytes","sha256")):raise ValueError("MANIFEST_MATCH")
print(json.dumps({"schema":"hepta.active455.original-actual-texts.v1","zip":ARGS,"member_count":len(infos),"actual_originals":rows,"source_map":[r for r in manifest["originals"] if r["path"].startswith("source/")],"no_new_science":True},sort_keys=True,ensure_ascii=True,separators=(",",":")),flush=True)
