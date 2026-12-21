import os,sys,json,pathlib,hashlib,stat,subprocess,time,tomllib,traceback
os.umask(0o077)
spec=json.loads(sys.stdin.read(65537))
task=pathlib.Path("/home/qian-qi/HeptaRuntimeTasks/ndu-f52-hnmf-generation-delta-v1");repo=task/"repo";out=task/"lock_repair_v1"
env=dict(os.environ,GIT_NO_LAZY_FETCH="1",GIT_OPTIONAL_LOCKS="0")
def pin(p):
 s=p.lstat();assert stat.S_ISREG(s.st_mode) and s.st_nlink==1
 b=p.read_bytes();assert len(b)==s.st_size
 return {"path":str(p),"bytes":len(b),"sha256":hashlib.sha256(b).hexdigest()}
def check(p,x):
 y=pin(p);assert (y["bytes"],y["sha256"])==(x["bytes"],x["sha256"]),str(p)
def git(*args):
 r=subprocess.run(["/usr/bin/git","-C",str(repo),*args],env=env,stdout=subprocess.PIPE,stderr=subprocess.PIPE,timeout=30)
 assert r.returncode==0
 return r.stdout
assert git("rev-parse","HEAD").strip().decode()==spec["base"]
before={x[3:].decode() for x in git("status","--porcelain=v1","-z","--untracked-files=all").split(b"\0") if x}
assert before=={"qualification/hnmf-reference/src/lib.rs","qualification/hnmf-reference/src/generation_delta_tests.rs",".audit_tmp/f52-gate-v2/nextest.toml"}
for x in spec["unchanged"]:check(repo/x["path"],x)
lock=repo/"qualification/hnmf-reference/Cargo.lock";check(lock,spec["old_lock"])
old=tomllib.loads(lock.read_text());module_before=pin(repo/"MODULE.bazel.lock")
out.mkdir(exist_ok=False);(out/"Cargo.lock.before").write_bytes(lock.read_bytes())
argv=["/home/qian-qi/.cargo/bin/cargo","update","--manifest-path","qualification/hnmf-reference/Cargo.toml","--workspace","--offline"]
record={"schema":"f52-normal-standalone-lock-repair-v1","argv":argv,"old_lock":pin(lock),"normal":False,"project_tests_executed":0};start=time.monotonic()
try:
 with (out/"stdout.log").open("xb") as so,(out/"stderr.log").open("xb") as se:
  run=subprocess.run(argv,cwd=repo,env=env,stdin=subprocess.DEVNULL,stdout=so,stderr=se,timeout=180)
 record["exit_code"]=run.returncode
 for x in spec["unchanged"]:check(repo/x["path"],x)
 assert pin(repo/"MODULE.bazel.lock")==module_before
 now={x[3:].decode() for x in git("status","--porcelain=v1","-z","--untracked-files=all").split(b"\0") if x}
 assert before<=now and now<=before|{"qualification/hnmf-reference/Cargo.lock"}
 new=tomllib.loads(lock.read_text())
 identity=lambda x:(x["name"],x["version"],x.get("source"),x.get("checksum"))
 previous={identity(x) for x in old["package"]};current={identity(x) for x in new["package"]}
 record.update(old_packages=len(previous),new_packages=len(current),removed_identities=sorted(previous-current,key=str),added_identities=sorted(current-previous,key=str),existing_identities_retained=previous<=current)
 assert run.returncode==0,"normal Cargo update failed"
 assert previous<=current,"existing package identities changed; stop for review"
 record["normal"]=True
except Exception as exc:record["error"]={"type":type(exc).__name__,"message":str(exc),"traceback":traceback.format_exc()}
record.update(new_lock=pin(lock),module_before=module_before,module_after=pin(repo/"MODULE.bazel.lock"),stdout=pin(out/"stdout.log"),stderr=pin(out/"stderr.log"),wall_seconds=time.monotonic()-start)
(out/"Cargo.lock.after").write_bytes(lock.read_bytes())
(out/"RESULT.json").write_text(json.dumps(record,sort_keys=True),encoding="utf-8")
print(json.dumps(record),flush=True)
raise SystemExit(0 if record["normal"] else 1)
