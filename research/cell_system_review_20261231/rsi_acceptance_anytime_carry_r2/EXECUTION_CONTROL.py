import sys,json,hashlib,pathlib,tempfile,subprocess,time,resource,datetime
payload=json.load(sys.stdin)
expected_names={"reference.py","test_carry.py","THEORY_ZH.md"}
if {f["name"] for f in payload["files"]}!=expected_names: raise ValueError("source set")
root=pathlib.Path(tempfile.mkdtemp(prefix="hepta-rsi-carry-r2-"))
source_hashes={}
for f in payload["files"]:
 data=f["content"].encode("utf-8")
 digest=hashlib.sha256(data).hexdigest()
 if digest!=f["sha256"]: raise ValueError("input source identity")
 with (root/f["name"]).open("xb") as stream: stream.write(data)
 source_hashes[f["name"]]=digest
before=resource.getrusage(resource.RUSAGE_CHILDREN)
started=datetime.datetime.now(datetime.timezone.utc).isoformat()
clock=time.monotonic_ns()
run=subprocess.run([sys.executable,"test_carry.py"],cwd=root,capture_output=True,timeout=90,check=False)
elapsed=time.monotonic_ns()-clock
after=resource.getrusage(resource.RUSAGE_CHILDREN)
(root/"REFERENCE_STDOUT.json").write_bytes(run.stdout)
(root/"REFERENCE_STDERR.txt").write_bytes(run.stderr)
for name,digest in source_hashes.items():
 if hashlib.sha256((root/name).read_bytes()).hexdigest()!=digest: raise ValueError("mutated source")
if run.returncode!=0 or run.stderr:
 print(json.dumps({"returncode":run.returncode,"stderr":run.stderr.decode("utf-8","replace"),"retained_directory":str(root)}))
 raise SystemExit(1)
result=json.loads(run.stdout)
stdout_hash=hashlib.sha256(run.stdout).hexdigest()
if stdout_hash!=payload["expected_local_stdout_sha256"]: raise ValueError("local/remote result mismatch")
summary={"schema":"hepta.carry-r2.frozen-reference-execution.v1","started_utc":started,"python_version":sys.version.split()[0],"source_sha256":source_hashes,"source_bytes_unchanged":True,"returncode":run.returncode,"stderr_bytes":len(run.stderr),"stdout_bytes":len(run.stdout),"stdout_sha256":stdout_hash,"local_result_byte_equal":True,"child_wall_ns":elapsed,"child_user_cpu_seconds":after.ru_utime-before.ru_utime,"child_system_cpu_seconds":after.ru_stime-before.ru_stime,"child_maxrss_kib":after.ru_maxrss,"agent_episodes":0,"model_updates":0,"production_adoptions":0}
(root/"EXECUTION_SUMMARY.json").write_text(json.dumps(summary,sort_keys=True,indent=2)+"\n")
print(json.dumps({"execution":summary,"result":result,"retained_directory":str(root)},sort_keys=True,indent=2))
