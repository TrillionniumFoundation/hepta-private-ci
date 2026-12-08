import hashlib,json,os,pathlib,resource,subprocess,time,sys
ROOT=pathlib.Path("/Users/qianqi/hepta-live-dcd208/local-deadline-inputs-v1")
BUNDLE=pathlib.Path("/Users/qianqi/hepta-live-dcd208/local-deadline-inputs-v1.bundle.json")
BINARY=pathlib.Path("/Users/qianqi/hepta-live-dcd208/native-live-memory-780177fc-01/target/debug/hepta-operator-self-imitation")
EXPECTED="0b298090e76dc8dab4df2e3c25feeace0c1b67d7755f300021108095bb0c6003"
def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()
def write_new(path,data):
    fd=os.open(str(path),os.O_WRONLY|os.O_CREAT|os.O_EXCL,0o600)
    with os.fdopen(fd,"wb") as out:
        out.write(data);out.flush();os.fsync(out.fileno())
before=time.monotonic();usage0=resource.getrusage(resource.RUSAGE_CHILDREN)
bundle=json.loads(BUNDLE.read_bytes())
if ROOT.exists(): raise RuntimeError("original validation directory already exists; do not retry")
if digest(BINARY)!=EXPECTED: raise RuntimeError("exact qualified binary changed")
ROOT.mkdir(mode=0o700)
for name,value in bundle["files"].items():
    if pathlib.PurePath(name).name!=name: raise RuntimeError("nonlocal file")
    data=value["content"].encode("utf-8")
    if len(data)!=value["bytes"] or hashlib.sha256(data).hexdigest()!=value["sha256"]:
        raise RuntimeError("source bundle identity")
    write_new(ROOT/name,data)
cfg=ROOT/"NONLIVE_VALIDATION_CONFIG.json"
write_new(cfg,(json.dumps(bundle["carrier_configuration"],indent=2)+"\n").encode())
command=[str(BINARY),"--validate-config",str(cfg)]
write_new(ROOT/"INTENT.json",(json.dumps({"schema":"hepta.local-deadline-input-validation-intent.v1",
    "command":command,"binary_sha256":EXPECTED,"config_sha256":digest(cfg),
    "task_inputs_sha256":digest(ROOT/"TASK_INPUTS.json"),
    "nonlive_carrier_only":True,"provider_calls":0,"authority_created":False,
    "must_not_reuse_as_actual_runtime_binding":True},indent=2)+"\n").encode())
result={"schema":"hepta.local-deadline-input-validation-execution.v1",
    "command":command,"binary_sha256_before":EXPECTED,"provider_calls":0,
    "authority_created":False,"fits":0,"nonlive_carrier_only":True}
code=1
try:
    call=subprocess.run(command,capture_output=True,timeout=45)
    write_new(ROOT/"STDOUT.json",call.stdout)
    write_new(ROOT/"STDERR.log",call.stderr)
    result["exit_code"]=call.returncode
    if call.returncode!=0: raise RuntimeError("native validation refused")
    value=json.loads(call.stdout)
    if value.get("status")!="valid_structured_inputs" or value.get("planned_tasks")!=16 or value.get("distinct_q24_inputs")!=16:
        raise RuntimeError("native validation counts/status")
    if value.get("provider_calls")!=0 or value.get("authority_created") is not False or value.get("live_endpoint_verified") is not False:
        raise RuntimeError("unexpected native side-effect declaration")
    if (ROOT/"never-created-runtime").exists() or (ROOT/"never-created-custody").exists():
        raise RuntimeError("validation wrote a runtime or custody root")
    result["binary_sha256_after"]=digest(BINARY)
    if result["binary_sha256_after"]!=EXPECTED: raise RuntimeError("binary changed")
    result["result"]=value
    result["status"]="succeeded"
    code=0
except Exception as error:
    result["status"]="refused_or_unknown";result["error"]=str(error)
finally:
    usage1=resource.getrusage(resource.RUSAGE_CHILDREN)
    result.update({"wall_seconds":time.monotonic()-before,
        "child_user_seconds":usage1.ru_utime-usage0.ru_utime,
        "child_system_seconds":usage1.ru_stime-usage0.ru_stime,
        "runner_sha256":digest(pathlib.Path(__file__)),
        "original_bundle_sha256":digest(BUNDLE)})
    write_new(ROOT/"EXECUTION.json",(json.dumps(result,indent=2)+"\n").encode())
    print(json.dumps({"status":result["status"],"exit_code":result.get("exit_code"),
        "wall_seconds":result["wall_seconds"],"directory":str(ROOT)}),flush=True)
sys.exit(code)
