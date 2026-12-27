import sys,json,os,stat,hashlib,time,datetime
items=json.load(sys.stdin)
start=time.monotonic()
print(json.dumps({"event":"started","timestamp_utc":datetime.datetime.now(datetime.timezone.utc).isoformat(),"count":len(items)}),flush=True)
for item in items:
 r={k:item.get(k) for k in ("index","kind","variant","scale","checkpoint_kind","actual_parameters")}
 p=item["path"]; r["relative_path"]=os.path.relpath(p,"/home/alex/hcsn_stem49878");r["expected_bytes"]=item["bytes"];r["expected_sha256"]=item["sha256"]
 try:
  if not p.startswith("/home/alex/hcsn_stem49878/"):raise ValueError("outside declared root")
  fd=os.open(p,os.O_RDONLY|os.O_CLOEXEC|os.O_NOFOLLOW)
  with os.fdopen(fd,"rb",buffering=0) as f:
   a=os.fstat(f.fileno())
   if not stat.S_ISREG(a.st_mode):raise ValueError("not regular")
   h=hashlib.sha256()
   while True:
    block=f.read(4*1024*1024)
    if not block:break
    h.update(block)
   b=os.fstat(f.fileno())
  current=os.stat(p,follow_symlinks=False)
  r.update(bytes=b.st_size,sha256=h.hexdigest(),stable_open_file=(a.st_ino,a.st_dev,a.st_size,a.st_mtime_ns,a.st_ctime_ns,a.st_nlink)==(b.st_ino,b.st_dev,b.st_size,b.st_mtime_ns,b.st_ctime_ns,b.st_nlink),path_still_same=(b.st_ino,b.st_dev,b.st_size,b.st_mtime_ns)==(current.st_ino,current.st_dev,current.st_size,current.st_mtime_ns),elapsed_seconds=time.monotonic()-start)
  r["matches_index"]=r["stable_open_file"] and r["path_still_same"] and r["bytes"]==item["bytes"] and r["sha256"]==item["sha256"]
 except Exception as e:r.update(matches_index=False,error_type=type(e).__name__,error=str(e))
 print(json.dumps(r,sort_keys=True),flush=True)
print(json.dumps({"event":"finished","timestamp_utc":datetime.datetime.now(datetime.timezone.utc).isoformat(),"elapsed_seconds":time.monotonic()-start}),flush=True)