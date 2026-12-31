from pathlib import Path
import hashlib,json,os,resource,subprocess,time
p=Path("/tmp/hcsn_observer_remaining_v1");began=time.monotonic()
os.sched_setaffinity(0,{min(os.sched_getaffinity(0))});resource.setrlimit(resource.RLIMIT_AS,(134217728,134217728))
out=p/"chunk-boundary.apk";r={"schema":"hepta.hcsn.observer.compile-input-local-fetch.v1","source_only":True,"science":0,"compile":0,"tests":0,"expected_bytes":2105543,"expected_git_blob":"05436a39c626b7740bd1d28ebe3ffa60cdfb2c2c","requested_cpu_count":1,"memory_as":134217728}
args=["/usr/bin/curl","--fail","--location","--silent","--show-error","--proto","=https","--connect-timeout","10","--max-time","90","--max-filesize","2105543","--output",str(out),"--write-out","%{http_code} %{size_download}\n","https://raw.githubusercontent.com/TrillionniumFoundation/hepta-runtime/ee6104c5008e589a57405c9857360b9ac10e8391/tests/fixtures/rea_apk_signature/chunk-boundary.apk"]
try:
 result=subprocess.run(args,capture_output=True,text=True,timeout=100);r.update(exit_code=result.returncode,stdout=result.stdout,stderr=result.stderr)
 if out.is_file():
  data=out.read_bytes();r.update(bytes=len(data),sha256=hashlib.sha256(data).hexdigest(),git_blob=hashlib.sha1(b"blob "+str(len(data)).encode()+b"\0"+data).hexdigest())
 r["accepted"]=result.returncode==0 and r.get("bytes")==r["expected_bytes"] and r.get("git_blob")==r["expected_git_blob"]
except BaseException as exc:r.update(accepted=False,error_type=type(exc).__name__,error=str(exc))
r["elapsed_seconds"]=time.monotonic()-began
(p/"DOWNLOAD.json").write_text(json.dumps(r,indent=2)+"\n");print(json.dumps(r))
raise SystemExit(0 if r["accepted"] else 1)
