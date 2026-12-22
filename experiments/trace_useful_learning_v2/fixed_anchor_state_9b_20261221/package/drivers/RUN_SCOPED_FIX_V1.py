import hashlib,json,os,pathlib,resource,subprocess,time
B=pathlib.Path("/private/tmp/hepta-fixed-anchor-state-d01ae8c518bc");S=B/"source";G=B/"gate-fix-v1"
assert not G.exists();G.mkdir()
manifest=json.loads((B/"candidate-v1/MANIFEST.json").read_text())
for item in manifest["files"]:
 assert hashlib.sha256((S/item["path"]).read_bytes()).hexdigest()==item["sha256"],item["path"]
prior=json.loads((B/"gate-initial-v1/RESULT.json").read_text());assert prior["exit_code"]==0 and prior["source_hashes_unchanged"]
env=os.environ.copy();env.update(json.loads((B/"gate-initial-v1/START.json").read_text())["build_environment"])
env={k:v for k,v in env.items() if v is not None}
command=["/opt/homebrew/bin/just","fix","-p","codex-hepta-agentd","--locked","--offline"]
def write(p,v):
 with p.open("x") as f:json.dump(v,f,indent=2,sort_keys=True);f.write("\n");f.flush();os.fsync(f.fileno())
write(G/"START.json",{"command":command,"cwd":str(S/"codex-rs"),"tested_candidate_manifest_sha256":hashlib.sha256((B/"candidate-v1/MANIFEST.json").read_bytes()).hexdigest(),"build_environment":json.loads((B/"gate-initial-v1/START.json").read_text())["build_environment"],"no_functional_tests_planned_after_fix_or_fmt":True})
print("SCOPED_FIX_START "+json.dumps(command),flush=True);start=time.monotonic()
with (G/"combined.log").open("x") as log:
 child=subprocess.Popen(command,cwd=S/"codex-rs",env=env,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True,bufsize=1)
 for line in child.stdout:log.write(line);log.flush();print(line,end="",flush=True)
 code=child.wait();log.flush();os.fsync(log.fileno())
usage=resource.getrusage(resource.RUSAGE_CHILDREN)
def git(*a,env=None):return subprocess.check_output(["/usr/bin/git","--no-optional-locks",*a],cwd=S,env=env)
paths=sorted(set(filter(None,(git("diff","--name-only","HEAD","-z")+git("ls-files","--others","--exclude-standard","-z")).decode().split("\0"))))
ge=os.environ.copy();ge["GIT_INDEX_FILE"]=str(G/"after-fix.index");git("read-tree",manifest["candidate_tree"],env=ge);git("add","--force","--",*paths,env=ge);tree=git("write-tree",env=ge).decode().strip()
delta=git("diff","--binary","--full-index",manifest["candidate_tree"],tree,env=ge);(G/"raw-fix-delta.patch").write_bytes(delta)
files=[]
for name in paths:
 data=(S/name).read_bytes();p=G/"after"/name;p.parent.mkdir(parents=True,exist_ok=True);p.write_bytes(data)
 files.append({"path":name,"bytes":len(data),"sha256":hashlib.sha256(data).hexdigest()})
result={"exit_code":code,"wall_seconds":time.monotonic()-start,"children_user_seconds":usage.ru_utime,"children_system_seconds":usage.ru_stime,"children_maxrss_bytes_darwin":usage.ru_maxrss,"raw_log_sha256":hashlib.sha256((G/"combined.log").read_bytes()).hexdigest(),"raw_delta_sha256":hashlib.sha256(delta).hexdigest(),"raw_delta_bytes":len(delta),"after_fix_tree":tree,"files":files}
write(G/"RESULT.json",result);print("SCOPED_FIX_COMPLETE "+json.dumps(result),flush=True);raise SystemExit(code)
