import os,sys,pathlib,json,hashlib,stat,ast
os.umask(0o077)
raw=sys.stdin.buffer.read(262145);assert len(raw)<=262144
spec=json.loads(raw)
root=pathlib.Path("/home/qian-qi/HeptaRuntimeTasks/ndu-full-theta-phase1-joint-f64-cold-v1")
assert spec["root"]==str(root) and root.resolve()==root and not root.exists()
assert len(spec["files"])==6 and len(spec["copies"])==9
def read(path,size,digest):
 p=pathlib.Path(path);s=p.lstat()
 assert p.resolve()==p and stat.S_ISREG(s.st_mode) and s.st_nlink==1 and s.st_size==size
 b=p.read_bytes();t=p.lstat();assert (s.st_dev,s.st_ino,s.st_size,s.st_mtime_ns,s.st_ctime_ns)==(t.st_dev,t.st_ino,t.st_size,t.st_mtime_ns,t.st_ctime_ns)
 assert len(b)==size and hashlib.sha256(b).hexdigest()==digest
 return b
actual=spec["producer"]
terminal=read("/home/qian-qi/.local/state/hepta-runtime-mac-worker/jobs/"+actual["job_id"]+"/exit.json",actual["terminal"]["bytes"],actual["terminal"]["sha256"])
v=json.loads(terminal)
assert v["job_id"]==actual["job_id"] and v["exit_code"]==0 and v["output_complete"] is True and v["output_durable"] is True and v["cancelled"] is False and v["timed_out"] is False
for role in ("manifest","result"):
 p=actual[role];read(p["path"],p["bytes"],p["sha256"])
assert next(p for p in spec["files"] if p["name"]=="inputs/PRODUCER_TERMINAL.original.json")["content"].encode()==terminal
prepared=[]
for p in spec["files"]:
 b=p["content"].encode("utf-8")
 assert len(b)==p["bytes"] and hashlib.sha256(b).hexdigest()==p["sha256"]
 prepared.append((p,b))
for p in spec["copies"]:prepared.append((p,read(p["source"],p["bytes"],p["sha256"])))
names=set()
for p,b in prepared:
 name=p["name"];assert name not in names and not name.startswith("/") and all(x not in ("",".","..") for x in name.split("/"));names.add(name)
 if name.endswith(".py"):ast.parse(b,filename=name)
root.mkdir(exist_ok=False)
for p,b in prepared:
 dest=root/p["name"];dest.parent.mkdir(parents=True,exist_ok=True)
 assert dest.parent.resolve()==dest.parent
 with dest.open("xb") as f:f.write(b);f.flush();os.fsync(f.fileno())
 read(dest,p["bytes"],p["sha256"])
receipt={"schema":"root-cold-F64-byte-only-stage-v1","normal":True,"producer_job":actual["job_id"],"producer_terminal_original_sha256":actual["terminal"]["sha256"],"files":[{k:v for k,v in p.items() if k!="content"} for p,b in prepared],"bytes":sum(len(b) for p,b in prepared),"ast_only_sources":sum(p["name"].endswith(".py") for p,b in prepared),"project_imports":0,"model_calls":0,"science_executions":0,"source_old_paths_modified":False}
with (root/"ROOT_STAGE.json").open("x") as f:json.dump(receipt,f,sort_keys=True)
print(json.dumps({"normal":True,"files":len(prepared),"bytes":receipt["bytes"],"science_executions":0,"root":str(root)},sort_keys=True))
