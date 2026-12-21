import os,sys,pathlib,json,hashlib,stat,subprocess,time,traceback
os.umask(0o077)
raw=sys.stdin.buffer.read(65537);assert len(raw)<=65536 and hashlib.sha256(raw).hexdigest()==sys.argv[1]
spec=json.loads(raw);root=pathlib.Path(spec["task_root"]);repo=root/"repo"
assert str(root)=="/home/qian-qi/HeptaRuntimeTasks/ndu-f55-mem1-lifecycle-v1" and not root.exists() and root.parent.resolve()==root.parent
assert spec["base_commit"]=="9b849ab60cb26677831b3fcac409317093e9585e" and spec["base_tree"]=="87bc796d1993c52fb13ebd1a45edd7b0cc446af2"
assert spec["origin_repo"]=="/home/qian-qi/HeptaRuntimeTasks/f44-threadstore-initialization-lifecycle-v1/repo"
assert {x["path"] for x in spec["targets"]}=={"scripts/memory_cell_mem1/"+x for x in ("native.py","run.py","test_lifecycle.py")}
root.mkdir(mode=0o700);(root/"logs").mkdir();(root/"tmp").mkdir()
(root/"INPUT.json").write_bytes(raw)
calls=[];started=time.monotonic()
env=dict(os.environ);env.update(GIT_TERMINAL_PROMPT="0",GIT_OPTIONAL_LOCKS="0",GIT_LFS_SKIP_SMUDGE="1")
def command(name,args,timeout=30,input=None):
 start=time.monotonic();p=subprocess.run(args,input=input,stdout=subprocess.PIPE,stderr=subprocess.PIPE,env=env,timeout=timeout)
 assert len(p.stdout)<=1048576 and len(p.stderr)<=1048576
 (root/"logs"/(name+".stdout")).write_bytes(p.stdout);(root/"logs"/(name+".stderr")).write_bytes(p.stderr)
 calls.append({"name":name,"argv":args,"exit_code":p.returncode,"wall_seconds":time.monotonic()-start,"stdout_bytes":len(p.stdout),"stderr_bytes":len(p.stderr)})
 assert p.returncode==0,(name,p.returncode,p.stderr.decode(errors="replace")[:2000])
 return p.stdout
def exact(path,pin):
 a=path.lstat();assert path.resolve()==path and stat.S_ISREG(a.st_mode) and a.st_nlink==1 and a.st_size==pin["bytes"]
 b=path.read_bytes();c=path.lstat();assert (a.st_dev,a.st_ino,a.st_size,a.st_mtime_ns)==(c.st_dev,c.st_ino,c.st_size,c.st_mtime_ns)
 assert len(b)==pin["bytes"] and hashlib.sha256(b).hexdigest()==pin["sha256"]
 return b
result={"schema":"ROOT-f55-isolated-source-staging-result-v1","input_sha256":sys.argv[1],"scientific_execution":False,"tests_executed":0,"calls":calls}
try:
 assert command("source-tree",["/usr/bin/git","-C",spec["origin_repo"],"rev-parse",spec["base_commit"]+"^{tree}"],10).decode().strip()==spec["base_tree"]
 command("clone",["/usr/bin/git","clone","--shared","--no-checkout",spec["origin_repo"],str(repo)],35)
 command("sparse-init",["/usr/bin/git","-C",str(repo),"sparse-checkout","init","--no-cone"],20)
 patterns=b"/scripts/\n/justfile\n/AGENTS.md\n/.gitignore\n/.gitattributes\n/.python-version\n/codex-rs/Cargo.toml\n"
 command("sparse-set",["/usr/bin/git","-C",str(repo),"sparse-checkout","set","--no-cone","--stdin"],30,patterns)
 command("checkout",["/usr/bin/git","-C",str(repo),"checkout","--detach",spec["base_commit"]],35)
 assert command("initial-status",["/usr/bin/git","-C",str(repo),"status","--porcelain=v1","-z","--untracked-files=all"],15)==b""
 for pin in spec["contexts"]:exact(repo/pin["path"],pin)
 for pin in spec["targets"]:
  path=repo/pin["path"]
  if pin["preimage"] is None:assert not path.exists()
  else:exact(path,pin["preimage"])
 for pin in spec["targets"]:
  path=repo/pin["path"];payload=pin["content"].encode()
  assert len(payload)==pin["bytes"] and hashlib.sha256(payload).hexdigest()==pin["sha256"]
  with path.open("wb" if pin["preimage"] is not None else "xb") as f:f.write(payload)
  exact(path,pin)
 status=command("changed-status",["/usr/bin/git","-C",str(repo),"status","--porcelain=v1","-z","--untracked-files=all"],15)
 changed=[v.decode()[3:] for v in status.split(b"\0") if v]
 assert sorted(changed)==sorted(p["path"] for p in spec["targets"]),changed
 for pin in spec["contexts"]:exact(repo/pin["path"],pin)
 result.update(status="PASS",base_commit=spec["base_commit"],base_tree=spec["base_tree"],changed_paths=changed,postimages=[{k:p[k] for k in ("path","bytes","sha256","git_blob")} for p in spec["targets"]],contexts_unchanged=True,isolated_sparse_checkout=True)
except BaseException as e:
 result.update(status="FAIL",error={"type":type(e).__name__,"message":str(e),"traceback":traceback.format_exc()})
result["wall_seconds"]=time.monotonic()-started
(root/"STAGE_RESULT.json").write_text(json.dumps(result,sort_keys=True,separators=(",",":"))+"\n")
print(json.dumps({"status":result["status"],"calls":len(calls),"changed_paths":result.get("changed_paths"),"error":result.get("error")},sort_keys=True),flush=True)
raise SystemExit(0 if result["status"]=="PASS" else 1)
