import hashlib,json,pathlib,subprocess,time
root=pathlib.Path("/home/qian-qi/hepta-decentralized-b949-20261229/quadratic-frozen-cloud-20261230-v1")
request="b949-quadratic-frozen-four-seed-20261230-v1"
start=time.monotonic()
try:
 run=subprocess.run(["/home/qian-qi/.local/bin/hepta-compute","collect","--request-id",request,"--max-bytes","33554432"],capture_output=True,timeout=240)
 raw,err,code,timed=run.stdout,run.stderr,run.returncode,False
except subprocess.TimeoutExpired as exc:
 raw,err,code,timed=exc.stdout or b"",exc.stderr or b"",None,True
for suffix,data in (("stdout.private.json",raw),("stderr.private.txt",err)):
 p=root/("collect_01."+suffix)
 with p.open("xb") as handle:handle.write(data)
 p.chmod(0o600)
safe=dict(label="collect_01",request_id=request,exit_code=code,control_timeout=timed,wall_seconds=time.monotonic()-start,stdout_sha256=hashlib.sha256(raw).hexdigest(),stderr_sha256=hashlib.sha256(err).hexdigest(),account_values_disclosed=False)
try:
 value=json.loads(raw); error=value.get("error")
 result=value.get("result",{})
 job=result.get("job",result)
 if isinstance(error,dict) and isinstance(error.get("details"),dict):
  job=error["details"].get("job",job)
 safe.update(ok=value.get("ok"),error_code=error.get("code") if isinstance(error,dict) else None,state=job.get("state"),outcome=job.get("outcome"),artifact_manifest=job.get("artifact_manifest",{}),output_files=[{k:f[k] for k in ("name","bytes","sha256") if k in f} for f in job.get("outputs",{}).get("files",[])],missing_expected_artifacts=job.get("outputs",{}).get("missing_expected_artifacts"))
except (ValueError,TypeError,AttributeError):safe["parse_failed"]=True
p=root/"collect_01.safe.json"
with p.open("x") as handle:handle.write(json.dumps(safe,indent=2)+"\n")
p.chmod(0o600); print(json.dumps(safe),flush=True)
