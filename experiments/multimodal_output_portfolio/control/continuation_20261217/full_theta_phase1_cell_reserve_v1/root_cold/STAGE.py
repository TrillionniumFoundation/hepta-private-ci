import os,sys,json,hashlib,pathlib,stat,resource,signal,time
os.umask(0o077)
resource.setrlimit(resource.RLIMIT_CPU,(12,13))
resource.setrlimit(resource.RLIMIT_FSIZE,(2097152,2097152))
signal.alarm(40)
started=time.monotonic()
raw=sys.stdin.buffer.read(262145)
assert len(raw)<=262144 and hashlib.sha256(raw).hexdigest()==sys.argv[1]
plan=json.loads(raw)
root=pathlib.Path("/home/qian-qi/HeptaRuntimeTasks/ndu-full-theta-phase1-cell-reserve-cold-v1")
assert plan["schema"]=="root-cell-reserve-cold-staging-v1" and plan["task_root"]==str(root)
assert root.parent.resolve()==root.parent and not root.exists()
assert len(plan["inputs"])==15 and len(plan["readonly"])==3
reads=0
def read_exact(path,size,digest):
 global reads
 p=pathlib.Path(path);s=p.lstat()
 assert p.resolve()==p and stat.S_ISREG(s.st_mode) and s.st_nlink==1 and s.st_size==size
 assert 0<=size<=131072
 b=p.read_bytes();t=p.lstat()
 assert (s.st_dev,s.st_ino,s.st_size,s.st_mtime_ns,s.st_ctime_ns)==(t.st_dev,t.st_ino,t.st_size,t.st_mtime_ns,t.st_ctime_ns)
 assert len(b)==size and hashlib.sha256(b).hexdigest()==digest
 reads+=len(b);assert reads<=4194304
 return b
material=[]
targets=set()
for row in plan["inputs"]:
 p=pathlib.Path(row["target"])
 assert p.is_absolute() and p.parent in (root,root/"source",root/"inputs") and p not in targets
 targets.add(p)
 b=read_exact(row["origin"],row["bytes"],row["sha256"]) if "origin" in row else row["text"].encode()
 assert len(b)==row["bytes"] and hashlib.sha256(b).hexdigest()==row["sha256"]
 if "text" in row:assert b==row["text"].encode()
 if p.name=="PRODUCER_TERMINAL.original.json":
  terminal=json.loads(b)
  assert terminal["job_id"]==plan["producer_job_id"] and terminal["exit_code"]==0
  assert not terminal["cancelled"] and not terminal["timed_out"] and terminal["output_complete"] and terminal["output_durable"]
 material.append((row,b))
for row in plan["readonly"]:read_exact(row["path"],row["bytes"],row["sha256"])
root.mkdir(mode=0o700)
(root/"source").mkdir(mode=0o700)
(root/"inputs").mkdir(mode=0o700)
out=[]
for row,b in material:
 with pathlib.Path(row["target"]).open("xb") as f:
  f.write(b);f.flush();os.fsync(f.fileno())
 assert read_exact(row["target"],row["bytes"],row["sha256"])==b
 out.append({k:row[k] for k in ("target","bytes","sha256","git_blob")})
for row in plan["inputs"]:
 if "origin" in row:read_exact(row["origin"],row["bytes"],row["sha256"])
for row in plan["readonly"]:read_exact(row["path"],row["bytes"],row["sha256"])
result={"schema":"root-cell-reserve-cold-staging-result-v1","status":"PASS","plan_sha256":sys.argv[1],"source_count":13,"staged_files":out,"originals_equal_before_and_after":True,"readonly":plan["readonly"],"producer_job_id":plan["producer_job_id"],"scientific_execution":False,"read_bytes":reads,"wall_seconds":time.monotonic()-started}
with (root/"ROOT_STAGE.json").open("x") as f:json.dump(result,f,sort_keys=True,separators=(",",":"));f.write("\n")
print(json.dumps({"status":"PASS","files":len(out),"bytes":sum(x["bytes"] for x in out),"read_bytes":reads,"scientific_execution":False},sort_keys=True),flush=True)
