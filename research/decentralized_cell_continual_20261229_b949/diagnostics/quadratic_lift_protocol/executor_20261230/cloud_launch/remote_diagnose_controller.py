import hashlib,json,pathlib,re,subprocess,time
root=pathlib.Path("/home/qian-qi/hepta-decentralized-b949-20261229/quadratic-frozen-cloud-20261230-v1")
request="b949-quadratic-frozen-four-seed-20261230-v1"
start=time.monotonic()
try:
 run=subprocess.run(["/home/qian-qi/.local/bin/hepta-compute","diagnose-inputs","--request-id",request],capture_output=True,timeout=180)
 raw,err,code,timed=run.stdout,run.stderr,run.returncode,False
except subprocess.TimeoutExpired as exc:
 raw,err,code,timed=exc.stdout or b"",exc.stderr or b"",None,True
for suffix,data in (("stdout.private.json",raw),("stderr.private.txt",err)):
 p=root/("diagnose_inputs."+suffix)
 with p.open("xb") as handle:handle.write(data)
 p.chmod(0o600)
safe=dict(operation="diagnose-inputs",request_id=request,exit_code=code,control_timeout=timed,wall_seconds=time.monotonic()-start,stdout_sha256=hashlib.sha256(raw).hexdigest(),stderr_sha256=hashlib.sha256(err).hexdigest(),account_values_disclosed=False,observations=[],structure={})
allowed={"state","code","error_code","error_type","event","reason","remote_state","submission_state","profile","resource_profile","process_resource_profile","operation","effect","status","stage","phase","schema","classification","conclusion","diagnosis"}
def walk(obj,path):
 if isinstance(obj,dict):
  safe["structure"][path]=sorted(obj.keys())
  for key,v in obj.items():
   if isinstance(v,(bool,int,float)) or v is None or (key in allowed and isinstance(v,str) and re.fullmatch(r"[A-Za-z0-9_.:/ -]{1,180}",v)):
    safe["observations"].append(dict(path=path+"."+key,value=v))
   if isinstance(v,(dict,list)):walk(v,path+"."+key)
 elif isinstance(obj,list):
  for i,v in enumerate(obj):walk(v,path+"."+str(i))
try:walk(json.loads(raw),"result")
except (ValueError,TypeError):safe["parse_failed"]=True
p=root/"diagnose_inputs.safe.json"
with p.open("x") as handle:handle.write(json.dumps(safe,indent=2)+"\n")
p.chmod(0o600)
print(json.dumps(safe),flush=True)
