import datetime,hashlib,json,os,resource,signal,subprocess,sys,time
from pathlib import Path
os.umask(0o077)
root=Path("/Users/qianqi/hepta-circuit-communication-ed6d/v1")
review=json.load(sys.stdin)
with (root/"INDEPENDENT_SOURCE_REVIEW.json").open("x") as f:
    json.dump(review,f,ensure_ascii=False,indent=2);f.write("\n")
freeze_raw=(root/"SOURCE_FREEZE.json").read_bytes()
freeze=json.loads(freeze_raw)
def verify():
    rows=[]
    for item in freeze["files"]:
        p=Path(item["path"]);raw=p.read_bytes()
        if len(raw)!=item["bytes"] or hashlib.sha256(raw).hexdigest()!=item["sha256"]:
            raise RuntimeError("frozen source changed: "+p.name)
        rows.append({"name":p.name,"sha256":item["sha256"],"bytes":len(raw)})
    return rows
before=verify()
assert hashlib.sha256((root/"run_controls.py").read_bytes()).hexdigest()==review["source_sha256"]
protocol=json.loads((root/"PROTOCOL.json").read_text())
assert protocol["expected_methods"]==15 and protocol["resource_limits"]=={"cpu_soft_seconds":40,"cpu_hard_seconds":45,"file_bytes":4194304,"wall_seconds":60}
out=root/"execution_001";out.mkdir(mode=0o700)
argv=["/usr/bin/python3","-B",str(root/"run_controls.py")]
intent={"argv":argv,"cwd":str(out),"started_utc":datetime.datetime.now(datetime.timezone.utc).isoformat(),"source_freeze_sha256":hashlib.sha256(freeze_raw).hexdigest(),"review_sha256":hashlib.sha256((root/"INDEPENDENT_SOURCE_REVIEW.json").read_bytes()).hexdigest(),"source_before":before,"protocol_resource_limits":protocol["resource_limits"],"prior_scientific_executions":0}
(out/"INTENT.json").write_text(json.dumps(intent,indent=2)+"\n")
def limits():
    resource.setrlimit(resource.RLIMIT_CPU,(40,45))
    resource.setrlimit(resource.RLIMIT_FSIZE,(4194304,4194304))
    resource.setrlimit(resource.RLIMIT_CORE,(0,0))
start=time.monotonic();cpu0=resource.getrusage(resource.RUSAGE_CHILDREN)
timed_out=False
with (out/"stdout.log").open("xb") as stdout,(out/"stderr.log").open("xb") as stderr:
    child=subprocess.Popen(argv,cwd=out,stdout=stdout,stderr=stderr,start_new_session=True,preexec_fn=limits)
    try:
        code=child.wait(timeout=60)
    except subprocess.TimeoutExpired:
        timed_out=True
        os.killpg(child.pid,signal.SIGKILL)
        code=child.wait(timeout=10)
cpu1=resource.getrusage(resource.RUSAGE_CHILDREN);wall=time.monotonic()-start
after=verify()
result=json.loads((out/"RESULT.json").read_text()) if (out/"RESULT.json").exists() else None
rows=[]
for p in sorted(out.iterdir()):
    if p.is_file():
        raw=p.read_bytes();rows.append({"name":p.name,"bytes":len(raw),"sha256":hashlib.sha256(raw).hexdigest()})
receipt={"exit_code":code,"timed_out":timed_out,"finished_utc":datetime.datetime.now(datetime.timezone.utc).isoformat(),"wall_seconds":wall,"child_cpu_seconds":cpu1.ru_utime+cpu1.ru_stime-cpu0.ru_utime-cpu0.ru_stime,"child_maxrss_bytes_macos":cpu1.ru_maxrss,"source_unchanged":before==after,"actual_scientific_executions":1,"model_forwards":0,"native_compilations":0,"network_messages":0,"parameter_writes":0,"protocol_resources_applied":True,"aggregate_memory_limit_claimed":False,"files":rows,"passed":code==0 and not timed_out and before==after and result is not None and result["tests_run"]==15 and result["passed"]}
(out/"EXECUTION_RECEIPT.json").write_text(json.dumps(receipt,indent=2)+"\n")
print(json.dumps({"receipt":receipt,"result":result},sort_keys=True),flush=True)
sys.exit(0 if receipt["passed"] else 1)
