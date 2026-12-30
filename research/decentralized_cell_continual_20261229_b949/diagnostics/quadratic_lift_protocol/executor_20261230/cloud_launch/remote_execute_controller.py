import hashlib,json,pathlib,subprocess,time
root=pathlib.Path("/home/qian-qi/hepta-decentralized-b949-20261229/quadratic-frozen-cloud-20261230-v1")
request="b949-quadratic-frozen-four-seed-20261230-v1"
cli="/home/qian-qi/.local/bin/hepta-compute"
plan_envelope=json.loads((root/"plan.stdout.private.json").read_bytes())
plan=plan_envelope["result"]
chosen=json.loads((root/"selected_account.private.json").read_bytes())
assert plan_envelope["ok"] is True and plan["state"]=="PLANNED"
assert plan["request_id"]==request and plan["provider"]=="colab" and plan["account"]==chosen["account"]
assert plan["intent"]["source_sha256"]=="9249d347012d2a13a6cea0a94344ed1ecdc1836331ef8c11da87d27ca63cf88a"
assert plan["intent"]["timeout"]==600 and plan["intent"]["colab_resource_profile"]=="private-ml-cpu600-as16g-art96m-v1"
def call(label,args,timeout):
 began=time.monotonic()
 try:
  run=subprocess.run([cli,*args],capture_output=True,timeout=timeout)
  raw,err,code,timed=run.stdout,run.stderr,run.returncode,False
 except subprocess.TimeoutExpired as exc:
  raw,err,code,timed=exc.stdout or b"",exc.stderr or b"",None,True
 for suffix,data in (("stdout.private.json",raw),("stderr.private.txt",err)):
  path=root/(label+"."+suffix)
  with path.open("xb") as handle:handle.write(data)
  path.chmod(0o600)
 safe=dict(label=label,request_id=request,exit_code=code,control_timeout=timed,wall_seconds=time.monotonic()-began,stdout_sha256=hashlib.sha256(raw).hexdigest(),stderr_sha256=hashlib.sha256(err).hexdigest(),account_values_disclosed=False)
 try:
  value=json.loads(raw)
  error=value.get("error")
  result=value.get("result",{})
  job=result.get("job",result)
  safe.update(ok=value.get("ok"),error_code=error.get("code") if isinstance(error,dict) else None,state=job.get("state"),outcome=job.get("outcome"),result_key_names=sorted(result.keys()))
 except (ValueError,TypeError,AttributeError):safe["parse_failed"]=True
 path=root/(label+".safe.json")
 with path.open("x") as handle:handle.write(json.dumps(safe,indent=2)+"\n")
 path.chmod(0o600)
 print(json.dumps(safe),flush=True)
 return safe
print(json.dumps(dict(stage="one_frozen_execute_invocation_start",request_id=request,source_sha256=plan["intent"]["source_sha256"],selected_account_disclosed=False)),flush=True)
execute=call("execute",["execute","--request-id",request],900)
inspect=call("inspect_after_execute",["inspect","--request-id",request],180)
raise SystemExit(0 if execute.get("ok") is True and execute.get("exit_code")==0 else 2)
