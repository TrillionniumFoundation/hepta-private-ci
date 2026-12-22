import os,pathlib,json,hashlib,subprocess,time,resource,shutil,sys
root=pathlib.Path("/private/tmp/hepta-readout-g4-authorization-d01ae8c518bc-v1")
src=root/"source"; out=root/"gate-attempt2"; out.mkdir(exist_ok=False)
sha=lambda b:hashlib.sha256(b).hexdigest()
manifest_bytes=(root/"candidate-v1/FULL_SOURCE_MANIFEST.json").read_bytes()
assert sha(manifest_bytes)=="04ae84f8d979d78de913f02ffb2012ed4f273980a96147eafd88db07a8d7f09f"
manifest=json.loads(manifest_bytes)
for e in manifest["files"]:
    p=src/e["path"];b=os.fsencode(os.readlink(p)) if e["mode"]=="120000" else p.read_bytes()
    assert sha(b)==e["sha256"] and len(b)==e["bytes"],e["path"]
cleanup=pathlib.Path("/private/tmp/hepta-detached-readout-fit-d01ae8c518bc-v1/GENERATED_CARGO_TARGET_RETIRED_CLEANUP795_523.json")
cleanup_bytes=cleanup.read_bytes()
assert sha(cleanup_bytes)=="0c02cf274dc22b1502f3d4f6746aa3376459fcaf85f5a9a07015a044c669bb32"
target=root/"target-c7b-rust196-main";assert not target.exists()
tmp=root/"tmp-c7b-resumed";tmp.mkdir(exist_ok=False)
env=dict(os.environ)
overrides={
"PATH":"/Users/qianqi/.rustup/toolchains/1.96.0-aarch64-apple-darwin/bin:/opt/homebrew/bin:/Users/qianqi/.cargo/bin:/usr/bin:/bin:/usr/sbin:/sbin",
"RUSTUP_TOOLCHAIN":"1.96.0","CARGO_BUILD_JOBS":"1","CARGO_TARGET_DIR":str(target),
"TMPDIR":str(tmp),"TMP":str(tmp),"TEMP":str(tmp),"GIT_NO_LAZY_FETCH":"1","CARGO_NET_OFFLINE":"true"}
env.update(overrides)
def inspect(cmd):
    p=subprocess.run(cmd,capture_output=True,text=True,env=env,cwd=src/"codex-rs",timeout=20)
    return {"command":cmd,"exit_code":p.returncode,"stdout":p.stdout,"stderr":p.stderr}
versions={name:inspect(cmd) for name,cmd in {
"rustc":["rustc","-Vv"],"cargo":["cargo","-V"],"just":["/opt/homebrew/bin/just","--version"],
"nextest":["cargo","nextest","--version"]}.items()}
assert all(v["exit_code"]==0 for v in versions.values())
assert "rustc 1.96.0 " in versions["rustc"]["stdout"]
ps=inspect(["/bin/ps","-axo","pid=,comm="])
rust_processes=[line for line in ps["stdout"].splitlines() if pathlib.Path(line.split(maxsplit=1)[-1]).name in ["cargo","rustc","rustdoc","cargo-nextest","clippy-driver","rustfmt"]]
free=shutil.disk_usage(root).free
command=["/usr/bin/nice","-n","19","/opt/homebrew/bin/just","test","-p","codex-hepta-agentd","--test","decision_replay_binding","--locked","--offline","--test-threads","1"]
protocol=(root/"resource-recovery-v1/PROTOCOL.md").read_bytes()
assert sha(protocol)=="ab5d1b45b661b1c817985139515dd6bae0e871566055d1b3cc192c4c15c80d4d"
pressure=inspect(["/usr/bin/memory_pressure","-Q"])
import re
match=re.search(r"free percentage:\s*(\d+)%",pressure["stdout"])
pressure_percent=int(match.group(1)) if match else None
retirement_markers=[str(p) for base in [root,src] for p in base.glob("GENERATED*")]
start={"resource_recovery_protocol_sha256":sha(protocol),"previous_preflight_only_job":"1a29d06f48d-d253-91ee","memory_pressure":pressure,"memory_free_percentage":pressure_percent,"current_source_retirement_markers":retirement_markers,"schema":"hepta.c7b.gate-start.v1","command":command,"cwd":str(src/"codex-rs"),"env_overrides":overrides,
"inherited_build_environment":{k:env.get(k) for k in ["RUSTFLAGS","CARGO_ENCODED_RUSTFLAGS","RUSTC_WRAPPER","RUSTC_WORKSPACE_WRAPPER","CARGO_BUILD_TARGET","CARGO_PROFILE_DEV_OPT_LEVEL","CARGO_PROFILE_DEV_DEBUG","CARGO_INCREMENTAL"]},
"versions":versions,"tree":manifest["tree"],"codex_tree":manifest["codex_tree"],"source_manifest_sha256":sha(manifest_bytes),
"source_count":manifest["count"],"source_bytes":manifest["bytes"],"disk_free_bytes":free,"rust_process_names":rust_processes,
"retirement_marker_sha256":sha(cleanup_bytes),"retired_target_not_reused":True,"new_target":str(target),"start_unix_ns":time.time_ns()}
for name,b in [("START.json",(json.dumps(start,indent=2,sort_keys=True)+"\n").encode()),("FULL_SOURCE_MANIFEST.json",manifest_bytes),("OBSERVED_C6_TARGET_RETIREMENT.json",cleanup_bytes)]:
    with (out/name).open("xb") as f:f.write(b);f.flush();os.fsync(f.fileno())
assert pressure["exit_code"]==0 and pressure_percent is not None and pressure_percent>=30,("memory pressure",pressure)
assert not retirement_markers,("new work has retirement markers",retirement_markers)
assert free>25*1024**3,"new build free space bound"
print(json.dumps({"start":str(out/"START.json"),"tree":manifest["tree"],"target":str(target),"command":command}),flush=True)
started=time.monotonic()
with (out/"gate.log").open("xb") as log:
    proc=subprocess.Popen(command,cwd=src/"codex-rs",env=env,stdout=subprocess.PIPE,stderr=subprocess.STDOUT)
    assert proc.stdout is not None
    for line in iter(proc.stdout.readline,b""):
        log.write(line);log.flush()
        sys.stdout.buffer.write(line);sys.stdout.buffer.flush()
    rc=proc.wait();os.fsync(log.fileno())
usage=resource.getrusage(resource.RUSAGE_CHILDREN)
junit=src/"codex-rs/target/nextest/local/junit.xml"
if junit.is_file():shutil.copyfile(junit,out/"junit.xml")
source_changes=[]
for e in manifest["files"]:
    source_path=src/e["path"]
    raw=os.fsencode(os.readlink(source_path)) if e["mode"]=="120000" else source_path.read_bytes()
    if sha(raw)!=e["sha256"] or len(raw)!=e["bytes"]:source_changes.append(e["path"])
result={"junit_source":str(junit),"junit_sha256":sha(junit.read_bytes()) if junit.is_file() else None,"source_changes":source_changes,"schema":"hepta.c7b.gate-result.v1","exit_code":rc,"wall_seconds":time.monotonic()-started,
"child_user_cpu_seconds":usage.ru_utime,"child_system_cpu_seconds":usage.ru_stime,
"child_ru_maxrss_native":usage.ru_maxrss,"ru_maxrss_platform":"macOS native bytes; not summed process-tree RSS",
"end_unix_ns":time.time_ns(),"log_bytes":(out/"gate.log").stat().st_size,"log_sha256":sha((out/"gate.log").read_bytes()),
"junit_present":junit.is_file(),"functional_pass":rc==0 and not source_changes}
with (out/"RESULT.json").open("x") as f:json.dump(result,f,indent=2,sort_keys=True);f.write("\n");f.flush();os.fsync(f.fileno())
print(json.dumps(result,sort_keys=True),flush=True)
sys.exit((rc if rc>=0 else 128-rc) if not source_changes else 1)
