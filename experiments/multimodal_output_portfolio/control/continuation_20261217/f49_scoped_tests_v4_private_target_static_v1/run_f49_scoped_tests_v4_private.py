import os,sys,json,pathlib,hashlib,subprocess,stat,time
os.umask(0o077)
spec=json.loads(sys.stdin.read(131073))
assert spec["execution_binding_complete"] is True and len(spec["pins"])==27 and len(spec["artifacts"])==7
root=pathlib.Path("/home/qian-qi/HeptaRuntimeTasks/f44-threadstore-initialization-lifecycle-v1/repo")
target=root.parent/"f49_native_target_v1"
assert os.environ.get("CARGO_TARGET_DIR")==str(target) and target.is_dir() and not target.is_symlink()
def pin(path):
 p=pathlib.Path(path);s=p.lstat();assert stat.S_ISREG(s.st_mode) and s.st_nlink==spec["expected_links"].get(str(p),1)
 h=hashlib.sha256()
 with p.open("rb") as f:
  while True:
   b=f.read(1048576)
   if not b:break
   h.update(b)
 t=p.lstat();assert (t.st_dev,t.st_ino,t.st_size,t.st_mtime_ns,t.st_ctime_ns,t.st_nlink)==(s.st_dev,s.st_ino,s.st_size,s.st_mtime_ns,s.st_ctime_ns,s.st_nlink)
 return {"bytes":s.st_size,"sha256":h.hexdigest()}
def check(p,row):
 x=pin(p);assert x["bytes"]==row["bytes"] and x["sha256"]==row["sha256"],str(p)
env=dict(os.environ,GIT_NO_LAZY_FETCH="1",GIT_OPTIONAL_LOCKS="0")
r=subprocess.run(["/usr/bin/git","-C",str(root),"rev-parse","HEAD"],env=env,stdout=subprocess.PIPE,stderr=subprocess.PIPE,timeout=30)
assert r.returncode==0 and r.stdout.strip()==b"9b849ab60cb26677831b3fcac409317093e9585e"
r=subprocess.run(["/usr/bin/git","-C",str(root),"status","--porcelain=v1","-z","--untracked-files=all"],env=env,stdout=subprocess.PIPE,stderr=subprocess.PIPE,timeout=30)
assert r.returncode==0
status=[x.decode() for x in r.stdout.split(b"\0") if x]
assert {x[3:] for x in status}=={x["path"] for x in spec["pins"]}
for row in spec["pins"]:check(root/row["path"],row)
for row in spec["artifacts"]:
 check(row["path"],row);assert os.access(row["path"],os.X_OK)
 assert pathlib.Path(row["path"]).is_absolute() and os.path.commonpath((row["path"],str(target)))==str(target)
 for name in ("CARGO_BIN_EXE_"+row["name"],"CARGO_BIN_EXE_"+row["name"].replace("-","_")):
  if name in os.environ:assert pathlib.Path(os.environ[name]).resolve()==pathlib.Path(row["path"]).resolve(),name
for row in spec["v8_pair"]:
 check(row["path"],row);assert os.environ[row["name"]]==row["path"]
check(spec["bwrap_resource"]["path"],spec["bwrap_resource"])
assert pathlib.Path(spec["bwrap_resource"]["path"]).is_absolute() and os.path.commonpath((spec["bwrap_resource"]["path"],str(target)))==str(target)
assert "CODEX_SKIP_BWRAP_BUILD" not in os.environ
check(spec["module_lock"]["path"],spec["module_lock"])
assert spec["native_build_result"]["path"]==str(root.parent/"f49_native_dependency_build_v4"/"RESULT.json")
check(spec["native_build_result"]["path"],spec["native_build_result"])
check(spec["native_build_terminal"]["path"],spec["native_build_terminal"])
built=json.loads(pathlib.Path(spec["native_build_result"]["path"]).read_text())
terminal=json.loads(pathlib.Path(spec["native_build_terminal"]["path"]).read_text())
assert built["schema"]=="f49-native-dependency-build-result-v4" and built["normal"] is True and built["exit"]==0 and built["source_pins"]==spec["pins"]
assert {a["name"]:(a["bytes"],a["sha256"]) for a in spec["artifacts"]}=={n:(a["bytes"],a["sha256"]) for n,a in built["artifacts"].items()}
assert terminal["job_id"]==spec["native_build_terminal"]["job_id"] and terminal["exit_code"]==0 and terminal["output_complete"] is True and terminal["output_durable"] is True and terminal["cancelled"] is False and terminal["timed_out"] is False
out=root.parent/"f49_original_scoped_tests_v4_private_target_v1"
out.mkdir(exist_ok=False)
argv=["/home/qian-qi/.cargo/bin/just","test","-p","codex-state","-p","codex-goal-extension","-p","codex-agent-extension","--test-threads=2"]
record={"schema":"f49-original-scoped-tests-v4-private-target-v1","source_pins":spec["pins"],"artifacts":spec["artifacts"],"v8_pair":spec["v8_pair"],"bwrap_resource":spec["bwrap_resource"],"module_lock":spec["module_lock"],"native_build_result":spec["native_build_result"],"native_build_terminal":spec["native_build_terminal"],"argv":argv,"test_timeout_retry_skip_unchanged":True,"full_selected_crates":True,"native_build_job":terminal["job_id"],"native_target":str(target),"observed_expected_native_links":spec["expected_links"],"prior_failures_retained_at_research_commit":"f197d4db597cb7681bd2c00b9c78cb6b7c94e765","build_jobs":os.environ.get("CARGO_BUILD_JOBS"),"test_threads":2,"unix_start":time.time()}
with (out/"ADMISSION.json").open("x") as f:json.dump(record,f,sort_keys=True)
print(json.dumps({"schema":record["schema"],"admission":str(out/"ADMISSION.json"),"source_pins":len(spec["pins"]),"native_artifacts":len(spec["artifacts"]),"argv":argv,"timeout_retry_skip_unchanged":True}),flush=True)
os.chdir(root/"codex-rs")
os.execv(argv[0],argv)
