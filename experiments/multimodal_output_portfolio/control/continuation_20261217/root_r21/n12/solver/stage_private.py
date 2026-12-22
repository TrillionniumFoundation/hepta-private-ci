"""Stage frozen N12 private inputs and compile sources; no numerical or cloud call."""
import hashlib,json,os,resource,stat,sys,time
from pathlib import Path
start=time.monotonic()
raw=sys.stdin.buffer.read(2097153)
if len(raw)>2097152 or hashlib.sha256(raw).hexdigest()!=sys.argv[1]:raise ValueError("whole fixed staging input")
cfg=json.loads(raw)
root=Path("/home/qian-qi/HeptaRuntimeTasks/ndu-n12-private-colab-minimax-v1")
if cfg["schema"]!="hepta.N12.private-colab-staging.v1" or cfg["root"]!=str(root):raise ValueError("fixed scope")
if not root.parent.is_dir() or root.parent.resolve()!=root.parent or root.exists() or root.is_symlink():raise ValueError("fresh private root")
def read_exact(path,size,digest):
 fd=os.open(path,os.O_RDONLY|getattr(os,"O_NOFOLLOW",0))
 try:
  before=os.fstat(fd)
  if not stat.S_ISREG(before.st_mode) or before.st_size!=size:raise ValueError("bounded ordinary input")
  with os.fdopen(fd,"rb",closefd=False) as handle:body=handle.read(size+1)
  after=os.fstat(fd)
  if len(body)!=size or hashlib.sha256(body).hexdigest()!=digest or (before.st_dev,before.st_ino,before.st_size,before.st_mtime_ns)!=(after.st_dev,after.st_ino,after.st_size,after.st_mtime_ns):raise ValueError("stable whole input")
  return body
 finally:os.close(fd)
for spec in (cfg["cli"],cfg["protocol"]):read_exact(spec["path"],spec["bytes"],spec["sha256"])
names={"private_policy_material.json","guarded_count_union_target.json","original_exact_geometry.py","minimax_count_union.py","N10_actual_private_result.json"}
if len(cfg["files"])!=5 or {r["name"] for r in cfg["files"]}!=names:raise ValueError("five inputs")
if cfg["caller"]["name"]!="n12_private_caller.py" or cfg["declaration"]["name"]!="PRIVATE_INPUTS.json":raise ValueError("fixed route names")
decl=json.loads(cfg["declaration"]["content"])
if decl["owning_task"]!=cfg["request_id"] or decl["is_private"] is not True or decl["total_bytes"]!=1527396:raise ValueError("manifest binding")
for row in cfg["files"]:
 if not any(d["name"]==row["name"] and d["path"]==str(root/"inputs"/row["name"]) and d["bytes"]==row["bytes"] and d["sha256"]==row["sha256"] for d in decl["files"]):raise ValueError("manifest rows")
os.umask(0o077);root.mkdir(mode=0o700);(root/"inputs").mkdir(mode=0o700)
resource.setrlimit(resource.RLIMIT_CORE,(0,0))
records=[];compiled=[]
def create(path,body,spec):
 if len(body)!=spec["bytes"] or hashlib.sha256(body).hexdigest()!=spec["sha256"]:raise ValueError("whole prepared bytes")
 with path.open("xb") as handle:handle.write(body);handle.flush();os.fsync(handle.fileno())
 info=path.lstat()
 if stat.S_IMODE(info.st_mode)!=0o600 or info.st_nlink!=1 or info.st_uid!=os.geteuid() or read_exact(path,spec["bytes"],spec["sha256"])!=body:raise ValueError("private readback")
 records.append(dict(path=str(path),bytes=len(body),sha256=spec["sha256"],mode=stat.S_IMODE(info.st_mode)))
for row in cfg["files"]+[cfg["caller"],cfg["declaration"]]:
 body=row["content"].encode("utf-8")
 if row["name"].endswith(".py"):compile(body,row["name"],"exec",dont_inherit=True);compiled.append(row["name"])
 create((root/"inputs" if row["name"] in names else root)/row["name"],body,row)
if len(compiled)!=3 or time.monotonic()-start>20:raise ValueError("bounded syntax staging")
report=dict(schema="hepta.N12.private-colab-staged-result.v1",request_id=cfg["request_id"],root=str(root),files=records,source_syntax_compiled=compiled,numerical_calls=0,model_calls=0,cloud_allocations=0,inputs_private_0600=True,wall_seconds=time.monotonic()-start)
b=(json.dumps(report,sort_keys=True,indent=2)+"\n").encode()
with (root/"STAGED.json").open("xb") as handle:handle.write(b);handle.flush();os.fsync(handle.fileno())
print(json.dumps(dict(root=str(root),request_id=cfg["request_id"],staged=dict(bytes=len(b),sha256=hashlib.sha256(b).hexdigest()),source_syntax_compiled=3,cloud_allocations=0),sort_keys=True))
