import os,sys,json,pathlib,hashlib,stat,subprocess
os.umask(0o077)
raw=sys.stdin.buffer.read(524289);assert len(raw)<=524288
spec=json.loads(raw)
task=pathlib.Path("/home/qian-qi/HeptaRuntimeTasks/f44-threadstore-initialization-lifecycle-v1");root=task/"repo"
def read(path,row):
 p=pathlib.Path(path);s=p.lstat()
 assert p.resolve()==p and stat.S_ISREG(s.st_mode) and s.st_nlink==1 and s.st_size==row["bytes"]
 b=p.read_bytes();t=p.lstat()
 assert (s.st_dev,s.st_ino,s.st_size,s.st_mtime_ns,s.st_ctime_ns)==(t.st_dev,t.st_ino,t.st_size,t.st_mtime_ns,t.st_ctime_ns)
 assert len(b)==row["bytes"] and hashlib.sha256(b).hexdigest()==row["sha256"]
 return b
prior=spec["prior_apply"]
terminal=json.loads(read(pathlib.Path("/home/qian-qi/.local/state/hepta-runtime-mac-worker/jobs")/prior["job"]/"exit.json",prior))
assert terminal["job_id"]==prior["job"] and terminal["exit_code"]==prior["exit_code"]==0
assert terminal["output_complete"] is True and terminal["output_durable"] is True and terminal["cancelled"] is False and terminal["timed_out"] is False
env=dict(os.environ,GIT_NO_LAZY_FETCH="1",GIT_OPTIONAL_LOCKS="0")
r=subprocess.run(["/usr/bin/git","-C",str(root),"rev-parse","HEAD"],env=env,stdout=subprocess.PIPE,stderr=subprocess.PIPE,timeout=30)
assert r.returncode==0 and r.stdout.strip()==b"9b849ab60cb26677831b3fcac409317093e9585e"
r=subprocess.run(["/usr/bin/git","-C",str(root),"status","--porcelain=v1","-z","--untracked-files=all"],env=env,stdout=subprocess.PIPE,stderr=subprocess.PIPE,timeout=30)
assert r.returncode==0 and {x.decode()[3:] for x in r.stdout.split(b"\0") if x}=={p["path"] for p in spec["pins"]}
assert len(spec["pins"])==14 and len(spec["targets"])==8
for p in spec["pins"]:read(root/p["path"],p)
for p in spec["targets"]:
 path=root/p["path"]
 assert path.resolve()==path and root in path.parents and p["path"].startswith("codex-rs/")
 if p["preimage"] is None:assert not path.exists() and not path.is_symlink()
 else:read(path,p["preimage"])
 b=p["content"].encode("utf-8")
 assert len(b)==p["postimage"]["bytes"] and hashlib.sha256(b).hexdigest()==p["postimage"]["sha256"]
out=task/"f49_goal_version_v1";out.mkdir(exist_ok=False)
for index,p in enumerate(spec["targets"]):
 path=root/p["path"];b=p["content"].encode("utf-8")
 if p["preimage"] is not None:
  old=read(path,p["preimage"])
  with (out/f"preimage_{index}.rs").open("xb") as f:f.write(old)
 with (out/f"static_postimage_{index}.rs").open("xb") as f:f.write(b)
 if p["preimage"] is None:
  path.parent.mkdir(parents=True,exist_ok=True)
  assert path.parent.resolve()==path.parent
  with path.open("xb") as f:f.write(b);f.flush();os.fsync(f.fileno())
 else:
  temp=path.with_name(path.name+".f49_goal_new")
  with temp.open("xb") as f:f.write(b);f.flush();os.fsync(f.fileno())
  os.chmod(temp,stat.S_IMODE(path.stat().st_mode));os.replace(temp,path)
 read(path,p["postimage"])
for p in spec["pins"]:read(root/p["path"],p)
record={"schema":"root-f49-goal-version-application-v1","base":"9b849ab60cb26677831b3fcac409317093e9585e","prior_apply_terminal":terminal,"existing_pins":spec["pins"],"targets":[{k:v for k,v in p.items() if k!="content"} for p in spec["targets"]],"author_delivery":spec["author_delivery"],"root_review":spec["root_review"],"independent_peer_status":spec["independent_peer_status"],"native_gate_plan":spec["native_gate_plan"],"formatting_and_fix_not_yet_complete":True}
with (out/"APPLICATION.json").open("x") as f:json.dump(record,f,sort_keys=True)
print(json.dumps({"schema":record["schema"],"previous_fourteen_preserved":True,"applied_targets":8,"total_source_paths":22,"record":str(out/"APPLICATION.json")},sort_keys=True),flush=True)
os.chdir(root/"codex-rs")
r=subprocess.run(["/home/qian-qi/.cargo/bin/just","fmt"],timeout=300)
if r.returncode:raise SystemExit(r.returncode)
os.execv("/home/qian-qi/.cargo/bin/just",["just","fix","-p","codex-state","-p","codex-goal-extension"])
