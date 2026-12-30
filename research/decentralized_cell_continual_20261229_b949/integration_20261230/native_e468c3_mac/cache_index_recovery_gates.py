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
cache_markers=[{"name":"v8+","path":"/Users/qianqi/Library/Caches/bazel/_bazel_qianqi/7ad03fff0514d7f47effb663bb6916f5/external/v8+","target":"/Users/qianqi/.cache/bazel-repo-contents-cache/7a6089ff7a110d3f78d49619df606f65c9d671e5484708f3e0f6e61574e8135c/ad963bc8-afdb-4e29-81e4-de707d8e48f6","expected_inputs":"7a6089ff7a110d3f78d49619df606f65c9d671e5484708f3e0f6e61574e8135c\nFILE:@@//patches/v8_module_deps.patch ae064039eeba7a97b0f161e0ece8ae03212266face9068e61d31f75569f6bf8e\nFILE:@@//patches/v8_bazel_rules.patch 3537c097f1c7b28f7023660265b3720e62ece0d7f22d188b55b23ab6d4d78f22\nFILE:@@//patches/v8_source_portability.patch 0491c08e2a58cf187ff674c3837850530c8e415441757750e62f113342752573\n"},{"name":"rules_perl+","path":"/Users/qianqi/Library/Caches/bazel/_bazel_qianqi/7ad03fff0514d7f47effb663bb6916f5/external/rules_perl+","target":"/Users/qianqi/.cache/bazel-repo-contents-cache/4d8044fe6046bebc4865b39fcb901cc92bd378fb22271760a7fc40c8d452d1de/c1ccb73e-0aa4-4683-b679-cdd4651aab7f","expected_inputs":"4d8044fe6046bebc4865b39fcb901cc92bd378fb22271760a7fc40c8d452d1de\n"}]
quarantine_root=pathlib.Path("/Users/qianqi/.cache/hepta-bazel-cache-quarantine-b949-20261230")
record=[]
for item in cache_markers:
 target=pathlib.Path(item["target"]);marker=target.with_name(target.name+".recorded_inputs")
 assert marker.is_file() and not marker.is_symlink()
 body=marker.read_bytes();assert body==item["expected_inputs"].encode()
 destination=quarantine_root/(item["name"]+"-"+target.parent.name+"-"+target.name+".recorded_inputs")
 assert not destination.exists()
 marker.rename(destination)
 link=pathlib.Path(item["path"])
 if link.is_symlink():
  assert os.readlink(link)==item["target"]
  link.unlink()
 record.append({"source":str(marker),"quarantine":str(destination),"bytes":len(body),"sha256":hashlib.sha256(body).hexdigest(),"entry":item["name"]})
with (out/"BAZEL_CACHE_INDEX_QUARANTINE.json").open("x") as f:json.dump(record,f,indent=2);f.flush();os.fsync(f.fileno())
print(json.dumps({"exact_cache_index_quarantine":record}),flush=True)

before=identity(root/"MODULE.bazel.lock")
env=os.environ.copy()
env.update({"PATH":"/opt/homebrew/bin:/opt/homebrew/opt/rustup/bin:/Users/qianqi/.cargo/bin:/usr/bin:/bin:/usr/sbin:/sbin","RUSTUP_TOOLCHAIN":"1.96.0","GIT_TERMINAL_PROMPT":"0","CARGO_BUILD_JOBS":"2","CARGO_TARGET_DIR":"/Users/qianqi/hepta-continuation-b949-cargo-target-20261230","CARGO_TERM_COLOR":"never"})
results=[]
for name,argv in [("00-bazel-server-shutdown-retry4",["/opt/homebrew/bin/bazel","shutdown"]),("00-bazel-lock-update-retry4",["/opt/homebrew/bin/just","bazel-lock-update"]),("00-bazel-lock-check-retry4",["/opt/homebrew/bin/just","bazel-lock-check"])]:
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
record={"source_head":spec["head"],"source_tree":spec["tree"],"before":before,"after":after,"cargo_lock":identity(root/"codex-rs/Cargo.lock"),"stages":results,"tracked_changes_after":git("status","--porcelain","--untracked-files=no"),"diff_stat":git("diff","--stat"),"all_bazel_gates_passed":len(results)==3 and all(x["exit_code"]==0 for x in results)}
with (out/"BAZEL_LOCK_RETRY4_STAGE.json").open("x") as f:json.dump(record,f,indent=2)
print(json.dumps({"bazel_result":record}),flush=True)
sys.exit(0 if record["all_bazel_gates_passed"] else 100)
