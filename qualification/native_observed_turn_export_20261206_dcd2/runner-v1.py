import os,sys,json,pathlib,subprocess,time,fcntl,hashlib,resource,stat
root=pathlib.Path("/home/qian-qi/hepta-observed-turn-dcd208d0bfcd")
source=root/"source"
out=root/"test-attempt-01"
out.mkdir(mode=0o700)
cache=pathlib.Path("/home/qian-qi/hepta-reserved-decision-core-native-5362-v1/target-recovered-v1")
lock=cache.parent/"runner.lock"
delta=json.loads((root/"DELTA_V1.json").read_text())
def hashes():
 return {item["path"]:hashlib.sha256((source/item["path"]).read_bytes()).hexdigest() for item in delta}
before=hashes()
assert all(before[x["path"]]==x["sha256"] for x in delta)
receipt={"schema":"hepta.native.observed-turn-validation.v1","source_baseline_commit":"9c0dd24a40723fb1b4529530eb35d4c2bf11928f","source_projection_commit":"43a9b7eb8f398fc49633fef63c0a701a376b1d08","source":str(source),"source_before":before,"cache":str(cache),"lock":str(lock),"started_utc":time.strftime("%Y-%m-%dT%H:%M:%SZ",time.gmtime()),"stages":[]}
fd=os.open(lock,os.O_RDONLY|os.O_NOFOLLOW)
meta=os.fstat(fd)
assert (meta.st_dev,meta.st_ino)==(2050,55876396) and stat.S_ISREG(meta.st_mode)
receipt["lock_identity"]=[meta.st_dev,meta.st_ino]
try:fcntl.flock(fd,fcntl.LOCK_EX|fcntl.LOCK_NB)
except BlockingIOError:
 receipt.update({"state":"blocked","reason":"original runner lock is busy"})
 (out/"receipt.json").write_text(json.dumps(receipt,indent=2)+"\n")
 print(json.dumps(receipt),flush=True);sys.exit(75)
env=dict(os.environ)
env.update({"PATH":"/home/qian-qi/.rustup/toolchains/1.96.0-x86_64-unknown-linux-gnu/bin:/home/qian-qi/.cargo/bin:"+env["PATH"],"RUSTUP_TOOLCHAIN":"1.96.0","CARGO_TARGET_DIR":str(cache),"CARGO_BUILD_JOBS":"2","CARGO_INCREMENTAL":"0","CARGO_PROFILE_DEV_DEBUG":"0","RUSTFLAGS":"","CARGO_ENCODED_RUSTFLAGS":"","HEPTA_COGNITIVE_TEST_CODEX_EXE":str(cache/"debug/codex"),"GIT_OPTIONAL_LOCKS":"0"})
receipt["rustc"]=subprocess.check_output(["rustc","--version"],env=env,text=True).strip()
receipt["state"]="running"
(out/"started.json").write_text(json.dumps(receipt,indent=2)+"\n")
print(json.dumps({"state":"running","source":str(source),"lock_identity":receipt["lock_identity"],"rustc":receipt["rustc"]}),flush=True)
commands=[
 ("codex-build",["cargo","build","--locked","--offline","-p","codex-cli","--bin","codex"]),
 ("worker-tests",["just","test","--locked","--offline","-p","codex-hepta-infer-worker-host","--bin","hepta-infer-worker","--test","native_observed_turn_export","--test-threads","2","--retries","0"])
]
exit_code=0
for phase,command in commands:
 started=time.monotonic();r0=resource.getrusage(resource.RUSAGE_CHILDREN)
 print(json.dumps({"phase":phase,"command":command,"state":"started"}),flush=True)
 with (out/(phase+".stdout.log")).open("wb") as stdout,(out/(phase+".stderr.log")).open("wb") as stderr:
  result=subprocess.run(command,cwd=source/"codex-rs",env=env,stdout=stdout,stderr=stderr,check=False)
 r1=resource.getrusage(resource.RUSAGE_CHILDREN)
 stage={"phase":phase,"command":command,"exit_code":result.returncode,"wall_seconds":time.monotonic()-started,"child_user_seconds":r1.ru_utime-r0.ru_utime,"child_system_seconds":r1.ru_stime-r0.ru_stime,"logs":{}}
 for stream in ["stdout","stderr"]:
  name=phase+"."+stream+".log";p=out/name
  stage["logs"][name]={"bytes":p.stat().st_size,"sha256":hashlib.sha256(p.read_bytes()).hexdigest()}
 receipt["stages"].append(stage)
 print(json.dumps(stage),flush=True)
 if result.returncode:
  exit_code=result.returncode;break
 if phase=="codex-build":
  binary=cache/"debug/codex"
  receipt["codex_executable"]={"path":str(binary),"bytes":binary.stat().st_size,"sha256":hashlib.sha256(binary.read_bytes()).hexdigest()}
receipt.update({"state":"completed","exit_code":exit_code,"source_after":hashes()})
receipt["source_unchanged"]=receipt["source_before"]==receipt["source_after"]
receipt["git_status"]=subprocess.check_output(["git","-C",str(source),"status","--short"],env=env,text=True)
(out/"receipt.json").write_text(json.dumps(receipt,indent=2)+"\n")
print(json.dumps(receipt),flush=True)
sys.exit(exit_code)
