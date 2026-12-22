import hashlib, json, os, pathlib, resource, subprocess, time
B=pathlib.Path("/private/tmp/hepta-fixed-anchor-state-d01ae8c518bc"); S=B/"source"; G=B/"gate-initial-v1"
TMP=pathlib.Path("/private/tmp/hfa-d01ae8c518bc-v1")
assert not G.exists() and not TMP.exists(), "new gate paths required"
manifest_path=B/"candidate-v1/MANIFEST.json"
assert hashlib.sha256(manifest_path.read_bytes()).hexdigest()=="a25bf96ee112dd39c8aab891213ddadb76820fc6c9c5d56632e4e51cdd795a67"
manifest=json.loads(manifest_path.read_text())
def check_source():
 for item in manifest["files"]:
  data=(S/item["path"]).read_bytes()
  assert len(data)==item["size"] and hashlib.sha256(data).hexdigest()==item["sha256"],item["path"]
check_source();G.mkdir(mode=0o700);TMP.mkdir(mode=0o700)
env=os.environ.copy()
env.update({"PATH":"/Users/qianqi/.rustup/toolchains/1.96.0-aarch64-apple-darwin/bin:/opt/homebrew/bin:/Users/qianqi/.cargo/bin:"+env.get("PATH",""),"RUSTUP_TOOLCHAIN":"1.96.0","CARGO_BUILD_JOBS":"2","CARGO_TARGET_DIR":str(B/"target-rust196-macos"),"CARGO_NET_OFFLINE":"true","TMPDIR":str(TMP),"TMP":str(TMP),"TEMP":str(TMP)})
commands=[
("decision-replay",["/opt/homebrew/bin/just","test","-p","codex-hepta-agentd","--test","decision_replay_binding","--locked","--offline"]),
("codec-unit",["/opt/homebrew/bin/just","test","-p","codex-hepta-agentd","--lib","-E","test(fixed_anchor::codec::tests::)","--locked","--offline"]),
]
def write(path,value):
 with path.open("x") as f:
  json.dump(value,f,indent=2,sort_keys=True);f.write("\n");f.flush();os.fsync(f.fileno())
start={"schema":"hepta.fixed-anchor.normal-gates-start.v1","cwd":str(S/"codex-rs"),"candidate_manifest_sha256":hashlib.sha256(manifest_path.read_bytes()).hexdigest(),"candidate_tree":manifest["candidate_tree"],"commands":commands,"files":manifest["files"],"build_environment":{k:env.get(k) for k in ("PATH","RUSTUP_TOOLCHAIN","CARGO_BUILD_JOBS","CARGO_TARGET_DIR","CARGO_NET_OFFLINE","TMPDIR","TMP","TEMP","RUSTFLAGS","CARGO_ENCODED_RUSTFLAGS","RUSTC_WRAPPER","RUSTC_WORKSPACE_WRAPPER","CARGO_BUILD_TARGET","CARGO_PROFILE_DEV_DEBUG","CARGO_INCREMENTAL")},"shared_target_mutated":False}
write(G/"START.json",start)
results=[];all_began=time.monotonic()
for name,command in commands:
 check_source();childdir=G/name;childdir.mkdir()
 print("NORMAL_GATE_START "+json.dumps({"gate":name,"command":command}),flush=True)
 began=time.monotonic();before=resource.getrusage(resource.RUSAGE_CHILDREN)
 with (childdir/"combined.log").open("x") as log:
  child=subprocess.Popen(command,cwd=S/"codex-rs",env=env,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True,bufsize=1)
  for line in child.stdout:
   log.write(line);log.flush();print(line,end="",flush=True)
  code=child.wait();log.flush();os.fsync(log.fileno())
 after=resource.getrusage(resource.RUSAGE_CHILDREN)
 result={"gate":name,"command":command,"exit_code":code,"wall_seconds":time.monotonic()-began,"children_user_seconds_delta":after.ru_utime-before.ru_utime,"children_system_seconds_delta":after.ru_stime-before.ru_stime,"children_maxrss_bytes_darwin_cumulative":after.ru_maxrss,"log_bytes":(childdir/"combined.log").stat().st_size,"log_sha256":hashlib.sha256((childdir/"combined.log").read_bytes()).hexdigest()}
 write(childdir/"RESULT.json",result);results.append(result)
 print("NORMAL_GATE_RESULT "+json.dumps(result),flush=True)
 check_source()
 if code:break
summary={"schema":"hepta.fixed-anchor.normal-gates-result.v1","exit_code":results[-1]["exit_code"],"all_planned_commands_executed":len(results)==len(commands),"wall_seconds":time.monotonic()-all_began,"results":results,"source_hashes_unchanged":True}
write(G/"RESULT.json",summary)
print("NORMAL_GATES_COMPLETE "+json.dumps(summary),flush=True)
raise SystemExit(summary["exit_code"])
