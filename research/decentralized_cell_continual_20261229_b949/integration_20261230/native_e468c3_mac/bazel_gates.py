import datetime,hashlib,json,os,pathlib,subprocess,sys,time
spec=json.load(sys.stdin)
root=pathlib.Path("/Users/qianqi/hepta-continuation-b949-provider-library-20261230")
out=root/spec["evidence_directory"]
def git(*args): return subprocess.check_output(["/usr/bin/git",*args],cwd=root).decode().strip()
def identity(path):
 b=path.read_bytes()
 return {"bytes":len(b),"sha256":hashlib.sha256(b).hexdigest(),"git_blob":hashlib.sha1(b"blob "+str(len(b)).encode()+b"\0"+b).hexdigest()}
assert git("rev-parse","HEAD")==spec["head"]
assert not git("status","--porcelain","--untracked-files=no")
assert git("hash-object","codex-rs/Cargo.lock")==spec["cargo_lock_blob"]
before=identity(root/"MODULE.bazel.lock")
env=os.environ.copy()
env.update({"PATH":"/opt/homebrew/bin:/opt/homebrew/opt/rustup/bin:/Users/qianqi/.cargo/bin:/usr/bin:/bin:/usr/sbin:/sbin","RUSTUP_TOOLCHAIN":"1.96.0","GIT_TERMINAL_PROMPT":"0","CARGO_BUILD_JOBS":"2","CARGO_TARGET_DIR":"/Users/qianqi/hepta-continuation-b949-cargo-target-20261230","CARGO_TERM_COLOR":"never"})
results=[]
for name,argv in [("00-bazel-lock-update",["/opt/homebrew/bin/just","bazel-lock-update"]),("00-bazel-lock-check",["/opt/homebrew/bin/just","bazel-lock-check"])]:
 start=time.monotonic();record={"name":name,"argv":argv,"source_head":spec["head"],"source_tree":spec["tree"],"started_utc":datetime.datetime.now(datetime.timezone.utc).isoformat(),"cwd":str(root)}
 path=out/(name+".log")
 print(json.dumps({"stage_start":record}),flush=True)
 with path.open("xb") as f:
  process=subprocess.Popen(argv,cwd=root,env=env,stdout=subprocess.PIPE,stderr=subprocess.STDOUT)
  while True:
   chunk=process.stdout.read1(16384)
   if not chunk: break
   f.write(chunk);f.flush();sys.stdout.buffer.write(chunk);sys.stdout.buffer.flush()
  rc=process.wait();f.flush();os.fsync(f.fileno())
 record.update({"exit_code":rc,"elapsed_seconds":time.monotonic()-start,"completed_utc":datetime.datetime.now(datetime.timezone.utc).isoformat(),"log":identity(path)})
 with (out/(name+".json")).open("x") as f: json.dump(record,f,indent=2)
 results.append(record);print(json.dumps({"stage_complete":record}),flush=True)
 if rc!=0: break
after=identity(root/"MODULE.bazel.lock")
record={"source_head":spec["head"],"source_tree":spec["tree"],"before":before,"after":after,"cargo_lock":identity(root/"codex-rs/Cargo.lock"),"stages":results,"tracked_changes_after":git("status","--porcelain","--untracked-files=no"),"diff_stat":git("diff","--stat"),"all_bazel_gates_passed":len(results)==2 and all(x["exit_code"]==0 for x in results)}
with (out/"BAZEL_LOCK_STAGE.json").open("x") as f:json.dump(record,f,indent=2)
print(json.dumps({"bazel_result":record}),flush=True)
sys.exit(0 if record["all_bazel_gates_passed"] else 100)
