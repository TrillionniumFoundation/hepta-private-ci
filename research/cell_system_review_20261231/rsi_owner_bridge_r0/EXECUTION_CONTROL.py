import sys,json,hashlib,pathlib,tempfile,subprocess,time,resource,datetime
payload=json.load(sys.stdin)
expected={"rsi_owner_bridge_r0/contracts.py","rsi_owner_bridge_r0/replay.py","rsi_owner_bridge_r0/test_replay.py","rsi_acceptance_anytime_carry_r2/reference.py"}
if {f["name"] for f in payload["files"]} != expected: raise ValueError("source set")
root=pathlib.Path(tempfile.mkdtemp(prefix="hepta-owner-bridge-r0-"))
hashes={}
for f in payload["files"]:
 data=f["content"].encode()
 digest=hashlib.sha256(data).hexdigest()
 if digest != f["sha256"]: raise ValueError("source identity")
 path=root/f["name"]
 path.parent.mkdir(parents=True,exist_ok=True)
 with path.open("xb") as stream: stream.write(data)
 hashes[f["name"]]=digest
before=resource.getrusage(resource.RUSAGE_CHILDREN)
started=datetime.datetime.now(datetime.timezone.utc).isoformat()
clock=time.monotonic_ns()
run=subprocess.run([sys.executable,"test_replay.py"],cwd=root/"rsi_owner_bridge_r0",capture_output=True,timeout=30,check=False)
elapsed=time.monotonic_ns()-clock
after=resource.getrusage(resource.RUSAGE_CHILDREN)
(root/"REPLAY_STDOUT.json").write_bytes(run.stdout)
(root/"REPLAY_STDERR.txt").write_bytes(run.stderr)
if run.returncode != 0 or run.stderr: raise ValueError("execution failed: "+run.stderr.decode("utf-8","replace"))
stdout_hash=hashlib.sha256(run.stdout).hexdigest()
if stdout_hash != payload["expected_stdout_sha256"]: raise ValueError("result byte mismatch")
for name,digest in hashes.items():
 if hashlib.sha256((root/name).read_bytes()).hexdigest() != digest: raise ValueError("source mutated")
summary={"schema":"hepta.owner-bridge.frozen-execution.v0","started_utc":started,"python_version":sys.version.split()[0],"returncode":run.returncode,"source_sha256":hashes,"source_bytes_unchanged":True,"stdout_sha256":stdout_hash,"stdout_bytes":len(run.stdout),"stderr_bytes":len(run.stderr),"local_result_byte_equal":True,"child_wall_ns":elapsed,"child_user_cpu_seconds":after.ru_utime-before.ru_utime,"child_system_cpu_seconds":after.ru_stime-before.ru_stime,"child_maxrss_kib":after.ru_maxrss,"real_agent_episodes":0,"production_adoptions":0,"native_hia_executed":False}
(root/"EXECUTION_SUMMARY.json").write_text(json.dumps(summary,sort_keys=True,indent=2)+"\n")
print(json.dumps({"execution":summary,"result":json.loads(run.stdout),"retained_directory":str(root)},sort_keys=True,indent=2))
