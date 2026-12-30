import hashlib,json,pathlib,subprocess,time
root=pathlib.Path("/home/qian-qi/hepta-decentralized-b949-20261229/quadratic-frozen-cloud-20261230-v1")
label="inspect_05"
request="b949-quadratic-frozen-four-seed-20261230-v1"
safe={"schema":"hepta.original-cloud-inspection.v1","label":label,"request_id":request,"additional_training_submissions":0,"account_values_disclosed":False}
start=time.monotonic()
help_run=subprocess.run(["/home/qian-qi/.local/bin/hepta-compute","inspect","--help"],capture_output=True,timeout=15)
safe["normal_cli_argument_verified"]=help_run.returncode==0 and b"--request-id" in help_run.stdout
if not safe["normal_cli_argument_verified"]:
    safe.update(error_code="INSPECT_ARGUMENT_UNCONFIRMED",help_exit_code=help_run.returncode,help_stdout_sha256=hashlib.sha256(help_run.stdout).hexdigest())
else:
    try:
        run=subprocess.run(["/home/qian-qi/.local/bin/hepta-compute","inspect","--request-id",request],capture_output=True,timeout=45)
        raw,err,code,timed=run.stdout,run.stderr,run.returncode,False
    except subprocess.TimeoutExpired as exc:
        raw,err,code,timed=exc.stdout or b"",exc.stderr or b"",None,True
    for suffix,data in (("stdout.private.json",raw),("stderr.private.txt",err)):
        path=root/(label+"."+suffix)
        with path.open("xb") as handle:
            handle.write(data)
        path.chmod(0o600)
    safe.update(exit_code=code,control_timeout=timed,stdout_sha256=hashlib.sha256(raw).hexdigest(),stderr_sha256=hashlib.sha256(err).hexdigest())
    try:
        value=json.loads(raw)
        error=value.get("error")
        result=value.get("result",{})
        job=result.get("job",result)
        if isinstance(error,dict) and isinstance(error.get("details"),dict):
            job=error["details"].get("job",job)
        safe.update(ok=value.get("ok"),error_code=error.get("code") if isinstance(error,dict) else None,state=job.get("state"),outcome=job.get("outcome"))
        observation=job.get("observation",{})
        if not observation and isinstance(job.get("run"),dict):
            observation=job["run"].get("observation",job["run"])
        safe["observation"]={k:observation[k] for k in ("state","error_code","cloud_execution_stopped","submit_attempts","updated_at","code_sha256","payload_sha256") if k in observation}
        manifest=job.get("artifact_manifest",{})
        safe["artifact_manifest_present"]=bool(manifest)
        safe["artifact_manifest_sha256"]=hashlib.sha256(json.dumps(manifest,sort_keys=True,separators=(",",":")).encode()).hexdigest()
    except (ValueError,TypeError,AttributeError):
        safe["parse_failed"]=True
safe.update(wall_seconds=time.monotonic()-start,observed_unix_seconds=time.time())
path=root/(label+".safe.json")
with path.open("x") as handle:
    handle.write(json.dumps(safe,indent=2)+"\n")
path.chmod(0o600)
print(json.dumps(safe),flush=True)
