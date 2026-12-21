import sys,json,pathlib,hashlib,subprocess,os,stat
spec=json.loads(sys.stdin.read(65537))
assert sys.version_info >= (3,10)
root=pathlib.Path(spec["root"]);repo=pathlib.Path(spec["repo"])
env=dict(os.environ,GIT_NO_LAZY_FETCH="1",GIT_OPTIONAL_LOCKS="0")
head=subprocess.run(["/usr/bin/git","--no-optional-locks","-C",str(repo),"rev-parse","HEAD"],env=env,check=True,stdout=subprocess.PIPE,stderr=subprocess.PIPE,timeout=20)
assert head.stdout.strip().decode()==spec["base_commit"]
rows=[]
for row in spec["targets"]+spec["contexts"]:
 p=repo/row["path"];s=p.lstat();assert stat.S_ISREG(s.st_mode)
 b=p.read_bytes();assert len(b)==row["bytes"] and hashlib.sha256(b).hexdigest()==row["sha256"],row["path"]
 rows.append({"path":row["path"],"bytes":len(b),"sha256":hashlib.sha256(b).hexdigest()})
status=subprocess.run(["/usr/bin/git","--no-optional-locks","-C",str(repo),"status","--porcelain=v1","-z","--untracked-files=all"],env=env,check=True,stdout=subprocess.PIPE,stderr=subprocess.PIPE,timeout=20)
changed=[s.decode() for s in status.stdout.split(b"\0") if s]
assert {s[3:] for s in changed}=={r["path"] for r in spec["targets"]},changed
result={"schema":spec["schema"],"status":"PASS","python_version":sys.version,"python_executable":sys.executable,"python_version_info":list(sys.version_info),"source_commit":spec["base_commit"],"verified_files":rows,"complete_git_status":changed,"formatter_job":spec["formatter_job"],"tests_job":spec["test_job"],"prior_acceptance":spec["prior_acceptance"],"tests_run":0,"project_imports":0,"models_or_gradients":0,"source_mutations":0}
text=json.dumps(result,ensure_ascii=False,sort_keys=True,separators=(",",":"))+"\n"
with (root/"POST_GATE.json").open("x",encoding="utf-8") as f:f.write(text)
print(text,end="",flush=True)
