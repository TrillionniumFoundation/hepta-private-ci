import subprocess,sys,json,hashlib,re,datetime
from pathlib import Path
home=str(Path.home())
launcher=Path.home()/".local/bin/hepta-compute"
rid="hcsn-colab-gpu-smoke-20261213-v1"
expected={"request_id":rid,"provider":"colab","account":"qiqian","digest":"c65b579917b9ffa3e2d68456497478cae95237dc491dcd7579343d0101f224de","provision_key":"hc-1ec36174d74ec23ff77f9d0494dcc5c3db91bf2b"}
def clean(o):
 if isinstance(o,dict):return {k:("<redacted>" if re.search("token|secret|password|cookie|authorization|email",k,re.I) else clean(v)) for k,v in o.items()}
 if isinstance(o,list):return [clean(v) for v in o]
 if isinstance(o,str):
  return re.sub(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+[.][A-Za-z]{2,}","<email-redacted>",o.replace(home,"<worker-home>"))
 return o
def run(step,args,parse=True):
 p=subprocess.run([str(launcher)]+args,capture_output=True,text=True,timeout=100)
 if parse:
  try:o=json.loads(p.stdout)
  except ValueError:o={"parse_error":True}
 else:o={"help":p.stdout}
 print(json.dumps({"step":step,"observed_at_utc":datetime.datetime.now(datetime.timezone.utc).isoformat(),"argv":["hepta-compute",*args],"exit_code":p.returncode,"stdout_sha256":hashlib.sha256(p.stdout.encode()).hexdigest(),"stderr_sha256":hashlib.sha256(p.stderr.encode()).hexdigest(),"result":clean(o),"stderr":clean(p.stderr)},sort_keys=True),flush=True)
 return p.returncode,o
sha=hashlib.sha256(launcher.read_bytes()).hexdigest()
print(json.dumps({"step":"launcher-identity","sha256":sha,"expected_sha256":"66213676630370f9c65caec2d73aff3bc5083fe8ef6249939a9fea36a30cf4ef"}),flush=True)
if sha!="66213676630370f9c65caec2d73aff3bc5083fe8ef6249939a9fea36a30cf4ef":sys.exit(2)
rc,usage=run("current-collect-help",["collect","--help"],False)
if rc or "--request-id" not in usage.get("help",""):
 print(json.dumps({"step":"boundary","status":"stopped_current_collect_usage_not_confirmed"}),flush=True);sys.exit(2)
rc,before=run("owned-request-inspect-before",["inspect","--request-id",rid])
state=before.get("result",{})
if rc or not before.get("ok") or any(state.get(k)!=v for k,v in expected.items()):
 print(json.dumps({"step":"boundary","status":"stopped_original_identity_or_inspect_not_confirmed"}),flush=True);sys.exit(2)
binding=state.get("receipts",{}).get("bind",{})
if binding.get("profile_hash")!="68a0c1fe02adb4e004b274ba23a9034419ee58e02d701565345247b4abe2e496" or not binding.get("owned_runtime") or not binding.get("owned_kernel"):
 print(json.dumps({"step":"boundary","status":"stopped_original_ownership_not_confirmed"}),flush=True);sys.exit(2)
if state.get("effects",{}).get("release",{}).get("status")=="confirmed":
 print(json.dumps({"step":"owned-request-collect","status":"skipped_already_confirmed"}),flush=True)
else:
 run("owned-request-collect",["collect","--request-id",rid,"--max-bytes","65536"])
run("owned-request-inspect-after",["inspect","--request-id",rid])
