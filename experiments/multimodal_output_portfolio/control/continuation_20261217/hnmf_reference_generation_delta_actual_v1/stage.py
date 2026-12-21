import os,sys,json,pathlib,hashlib,stat,subprocess,time,traceback
os.umask(0o077)
spec=json.loads(sys.stdin.read(1048577))
task=pathlib.Path("/home/qian-qi/HeptaRuntimeTasks/ndu-f52-hnmf-generation-delta-v1")
origin=pathlib.Path("/home/qian-qi/HeptaRuntimeTasks/f44-threadstore-initialization-lifecycle-v1/repo")
repo=task/"repo"
env=dict(os.environ,GIT_NO_LAZY_FETCH="1",GIT_OPTIONAL_LOCKS="0")
started=time.monotonic()
def digest(p):
 s=p.lstat()
 assert stat.S_ISREG(s.st_mode) and s.st_nlink==1,str(p)
 h=hashlib.sha256()
 with p.open("rb") as f:
  while True:
   b=f.read(1048576)
   if not b:break
   h.update(b)
 t=p.lstat()
 assert (s.st_dev,s.st_ino,s.st_size,s.st_mtime_ns,s.st_ctime_ns)==(t.st_dev,t.st_ino,t.st_size,t.st_mtime_ns,t.st_ctime_ns)
 return {"bytes":s.st_size,"sha256":h.hexdigest()}
def same(p,row):
 value=digest(p)
 assert (value["bytes"],value["sha256"])==(row["bytes"],row["sha256"]),str(p)
 return value
def git(where,*args):
 p=subprocess.run(["/usr/bin/git","-C",str(where),*args],env=env,stdout=subprocess.PIPE,stderr=subprocess.PIPE,timeout=120)
 assert p.returncode==0,p.stderr.decode("utf-8","replace")[-4096:]
 return p.stdout
def origin_guard():
 assert git(origin,"rev-parse","HEAD").strip().decode()==spec["base"]
 status=git(origin,"status","--porcelain=v1","-z","--untracked-files=all")
 assert {v[3:].decode() for v in status.split(b"\0") if v}=={r["path"] for r in spec["origin_pins"]}
 for row in spec["origin_pins"]:same(origin/row["path"],row)
 return status
assert not task.exists() and not task.is_symlink(),"new task only"
before=origin_guard()
disk=os.statvfs(origin.parent)
assert disk.f_bavail*disk.f_frsize>=2147483648,"2 GiB free required for isolated checkout and reference gate"
task.mkdir()
(task/"INPUT.json").write_text(json.dumps(spec,sort_keys=True),encoding="utf-8")
record={"schema":"f52-isolated-stage-v1","base":spec["base"],"normal":False,"project_commands_executed":0}
try:
 git(origin,"worktree","add","--detach",str(repo),spec["base"])
 assert git(repo,"rev-parse","HEAD").strip().decode()==spec["base"]
 assert git(repo,"status","--porcelain=v1","-z","--untracked-files=all")==b""
 for row in spec["context_pins"]:same(repo/row["path"],row)
 assert len(spec["production"])==2
 staged=[]
 for row in spec["production"]:
  p=repo/row["path"]
  assert p.resolve().is_relative_to(repo.resolve())
  if row["preimage"] is None:
   assert not p.exists() and not p.is_symlink()
  else:same(p,row["preimage"])
  b=row["content"].encode("utf-8")
  assert (len(b),hashlib.sha256(b).hexdigest())==(row["bytes"],row["sha256"])
  if row["preimage"] is None:
   with p.open("xb") as f:f.write(b)
  else:
   with p.open("wb") as f:f.write(b)
  staged.append({"path":row["path"],**same(p,row)})
 gate=repo/".audit_tmp/f52-gate-v2/nextest.toml"
 assert not gate.exists() and not gate.is_symlink()
 gate.parent.mkdir(parents=True)
 b=spec["gate_config"]["content"].encode("utf-8")
 assert (len(b),hashlib.sha256(b).hexdigest())==(spec["gate_config"]["bytes"],spec["gate_config"]["sha256"])
 with gate.open("xb") as f:f.write(b)
 same(gate,spec["gate_config"])
 state=git(repo,"status","--porcelain=v1","-z","--untracked-files=all")
 observed={v[3:].decode() for v in state.split(b"\0") if v}
 required={r["path"] for r in spec["production"]}
 assert required<=observed and observed<=required|{".audit_tmp/f52-gate-v2/nextest.toml"},observed
 for row in spec["context_pins"]:same(repo/row["path"],row)
 assert origin_guard()==before
 record.update(normal=True,production=staged,gate_config={"path":str(gate),**digest(gate)},new_status=state.decode(),origin_27_paths_unchanged=True)
except Exception as exc:
 record["error"]={"type":type(exc).__name__,"message":str(exc),"traceback":traceback.format_exc()}
record["wall_seconds"]=time.monotonic()-started
(task/"ROOT_STAGE.json").write_text(json.dumps(record,sort_keys=True),encoding="utf-8")
print(json.dumps(record),flush=True)
raise SystemExit(0 if record["normal"] else 1)
