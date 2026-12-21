import os,sys,json,pathlib,hashlib,subprocess,stat,time
os.umask(0o077)
spec=json.loads(sys.stdin.read(131073))
root=pathlib.Path("/home/qian-qi/HeptaRuntimeTasks/f44-threadstore-initialization-lifecycle-v1/repo")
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
for row in spec["v8_pair"]:
 check(row["path"],row);assert os.environ[row["name"]]==row["path"]
check(spec["bwrap_resource"]["path"],spec["bwrap_resource"])
assert "CODEX_SKIP_BWRAP_BUILD" not in os.environ
out=root.parent/"f46_extension"/"native_original_tests_verified_v8_v4"
out.mkdir(exist_ok=False)
argv=["/home/qian-qi/.cargo/bin/just","test","-p","codex-core","-p","codex-app-server","--test-threads=4"]
record={"schema":"f44-f46-original-tests-with-native-dependencies-v4","source_pins":spec["pins"],"artifacts":spec["artifacts"],"v8_pair":spec["v8_pair"],"bwrap_resource":spec["bwrap_resource"],"argv":argv,"test_timeout_retry_skip_unchanged":True,"prior_core_failure_job":"1a297e65ded-d253-3044","prior_native_build_failure_job":"1a2980b3420-d253-319e","verified_native_build_job":"1a2981afdcd-d253-3243","preflight_v2_job":"1a298273780-d253-32ca","preflight_v2_tests_executed":False,"observed_native_links":spec["expected_links"],"prior_oom_job":"1a29828805a-d253-32df","build_jobs":os.environ.get("CARGO_BUILD_JOBS"),"test_threads":4,"unix_start":time.time()}
with (out/"ADMISSION.json").open("x") as f:json.dump(record,f,sort_keys=True)
print(json.dumps({"schema":record["schema"],"admission":str(out/"ADMISSION.json"),"source_pins":len(spec["pins"]),"native_artifacts":len(spec["artifacts"]),"argv":argv,"timeout_retry_skip_unchanged":True}),flush=True)
os.chdir(root/"codex-rs")
os.execv(argv[0],argv)
