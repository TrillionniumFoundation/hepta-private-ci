import hashlib,json,os,pathlib,subprocess,time,traceback
root=pathlib.Path("/home/qian-qi/hepta-decentralized-b949-20261229/quadratic-frozen-cloud-20261230-v1")
request="b949-quadratic-frozen-four-seed-20261230-v1"
cli="/home/qian-qi/.local/bin/hepta-compute"
artifacts=json.loads("[\"quadratic_BOOTSTRAP.json\",\"quadratic_QUALIFICATION.json\",\"quadratic_PREFLIGHT.json\",\"quadratic_RESULTS.json\",\"quadratic_PROGRESS.json\",\"quadratic_SUPERVISOR.json\",\"quadratic_ARTIFACTS.json\",\"quadratic_qualification.stdout.txt\",\"quadratic_qualification.stderr.txt\",\"quadratic_worker.stdout.txt\",\"quadratic_worker.stderr.txt\",\"quadratic_2941_STATUS.json\",\"quadratic_2941_moments.npz\",\"quadratic_2941_readout.npz\",\"quadratic_2941_validation.npz\",\"quadratic_2942_STATUS.json\",\"quadratic_2942_moments.npz\",\"quadratic_2942_readout.npz\",\"quadratic_2942_validation.npz\",\"quadratic_2943_STATUS.json\",\"quadratic_2943_moments.npz\",\"quadratic_2943_readout.npz\",\"quadratic_2943_validation.npz\",\"quadratic_2944_STATUS.json\",\"quadratic_2944_moments.npz\",\"quadratic_2944_readout.npz\",\"quadratic_2944_validation.npz\"]")
def private_write(name,data):
 p=root/name
 with p.open("xb") as handle:handle.write(data)
 p.chmod(0o600)
def call(label,args,timeout):
 began=time.monotonic()
 try:
  run=subprocess.run([cli,*args],capture_output=True,timeout=timeout)
  raw,err,code,timed=run.stdout,run.stderr,run.returncode,False
 except subprocess.TimeoutExpired as exc:
  raw,err,code,timed=exc.stdout or b"",exc.stderr or b"",None,True
 private_write(label+".stdout.private.json",raw)
 private_write(label+".stderr.private.txt",err)
 safe=dict(label=label,exit_code=code,control_timeout=timed,wall_seconds=time.monotonic()-began,stdout_sha256=hashlib.sha256(raw).hexdigest(),stderr_sha256=hashlib.sha256(err).hexdigest(),account_values_disclosed=False)
 try:value=json.loads(raw)
 except Exception:value={}
 safe["ok"]=value.get("ok")
 error=value.get("error")
 safe["error_code"]=error.get("code") if isinstance(error,dict) else None
 return value,safe
entries=[]
for name,size,sha in [
 ("original_whitelist.tar.gz",1098016,"50bf6b6b8ef7161bf80dae32786bd80b0b2b6d4fe31f75cca3551f4f43ed8b24"),
 ("quadratic_executor.tar.gz",35463,"0ab552a2c3216c8aef1c2fb9cb81543e6ab71400ee0dd61a4d83a4e80346b534")]:
 path=root/name
 raw=path.read_bytes()
 assert len(raw)==size and hashlib.sha256(raw).hexdigest()==sha and not path.is_symlink() and path.stat().st_nlink==1
 path.chmod(0o600)
 entries.append(dict(name=name,path=str(path),bytes=size,sha256=sha))
source=root/"cloud_entry.py"
assert hashlib.sha256(source.read_bytes()).hexdigest()=="9249d347012d2a13a6cea0a94344ed1ecdc1836331ef8c11da87d27ca63cf88a"
source.chmod(0o600)
manifest=dict(schema="hepta-private-input-manifest-v1",owning_task=request,is_private=True,license_name="LicenseRef-UserAuthorizedPrivateResearch",total_bytes=sum(e["bytes"] for e in entries),files=entries)
manifest_raw=(json.dumps(manifest,indent=2)+"\n").encode()
private_write("private-input-manifest.json",manifest_raw)
value,safe=call("evaluate_cpu600",["evaluate","--provider","colab","--accelerator","cpu","--timeout","600"],120)
candidates=value.get("result",{}).get("candidates",[])
safe["candidates"]=[{k:c.get(k) for k in ("provider","ready","authenticated","profile_binding_ready","active_runtime_count","blockers","allocation_blockers","resource") if k in c} for c in candidates]
ready=[(i,c) for i,c in enumerate(candidates) if c.get("ready") is True and c.get("authenticated") is True and c.get("profile_binding_ready") is True and c.get("active_runtime_count")==0]
safe["ready_count"]=len(ready)
safe["candidate_key_names"]=[sorted(c.keys()) for c in candidates]
private_write("evaluate_cpu600.safe.json",(json.dumps(safe,indent=2)+"\n").encode());print(json.dumps(safe),flush=True)
if not safe["ok"] or not ready: raise SystemExit(2)
index,chosen=ready[0]
account=chosen.get("account")
if not isinstance(account,str) or not account: raise SystemExit("ready candidate account field unavailable")
private_write("selected_account.private.json",(json.dumps(dict(account=account,index=index))+"\n").encode())
args=["plan","--provider","colab","--account",account,"--accelerator","cpu","--timeout","600","--request-id",request,"--source",str(source),"--private-input-manifest",str(root/"private-input-manifest.json"),"--colab-resource-profile","private-ml-cpu600-as16g-art96m-v1","--colab-private-inputs-cpu600-v1"]
for name in artifacts:args.extend(["--artifact",name])
value,safe=call("plan",args,180)
result=value.get("result",{})
job=result.get("job",result)
safe.update(request_id=request,source_sha256=hashlib.sha256(source.read_bytes()).hexdigest(),private_input_manifest_sha256=hashlib.sha256(manifest_raw).hexdigest(),declared_artifact_count=len(artifacts),selected_ready_index=index,state=job.get("state"),provider=job.get("provider"),result_key_names=sorted(result.keys()) if isinstance(result,dict) else [],execution_attempted=False)
private_write("plan.safe.json",(json.dumps(safe,indent=2)+"\n").encode());print(json.dumps(safe),flush=True)
raise SystemExit(0 if safe["ok"] is True and safe["exit_code"]==0 else 2)
