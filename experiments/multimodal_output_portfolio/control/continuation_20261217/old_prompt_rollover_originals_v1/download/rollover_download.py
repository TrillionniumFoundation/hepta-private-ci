import sys,json,hashlib,urllib.request,urllib.parse,tempfile,os,time
from pathlib import Path
p=json.loads(sys.stdin.buffer.read(32769))
if set(p)!={"schema","url","bytes","sha256"} or p["schema"]!="hepta.root.artifact-download.v1": raise ValueError("input")
if p["bytes"]!=1886627 or p["sha256"]!="914988d53c39cd90603d61bd69c7f9660f1a92b31771ebc5cd52e9044efe7fab": raise ValueError("fixed archive")
u=urllib.parse.urlsplit(p["url"])
if u.scheme!="https" or u.hostname!="sdmntpreastus3.oaiusercontent.com" or u.username or u.password or u.fragment: raise ValueError("normal file origin")
class NoRedirect(urllib.request.HTTPRedirectHandler):
 def redirect_request(self,*args,**kwargs): return None
out=Path(tempfile.mkdtemp(prefix="hepta-ndu-rollover-reception-",dir="/tmp"))
start=time.monotonic(); n=0; sha=hashlib.sha256(); git=hashlib.sha1(b"blob "+str(p["bytes"]).encode()+b"\0")
report={"schema":"hepta.root.artifact-download.result.v1","artifact_id":17282666363,"expected_bytes":p["bytes"],"expected_sha256":p["sha256"],"candidate_execution":False,"candidate_AST":False,"http_requests":0,"output_directory":str(out),"complete":False}
try:
 report["http_requests"]=1
 with urllib.request.build_opener(NoRedirect()).open(urllib.request.Request(p["url"],headers={"User-Agent":"HeptaRootEvidenceReader/1"}),timeout=20) as response:
  if response.status!=200: raise ValueError("HTTP status")
  report["http_status"]=response.status
  with os.fdopen(os.open(out/"artifact.zip.part",os.O_WRONLY|os.O_CREAT|os.O_EXCL,0o600),"wb") as f:
   while True:
    if time.monotonic()-start>45: raise TimeoutError("data deadline")
    b=response.read(min(65536,p["bytes"]+1-n))
    if not b: break
    n+=len(b)
    if n>p["bytes"]: raise ValueError("body exceeds fixed size")
    sha.update(b);git.update(b);f.write(b)
   f.flush();os.fsync(f.fileno())
 if n!=p["bytes"] or sha.hexdigest()!=p["sha256"]: raise ValueError("archive identity")
 os.rename(out/"artifact.zip.part",out/"artifact.zip")
 report.update(complete=True,artifact_path=str(out/"artifact.zip"),git_blob=git.hexdigest())
except BaseException as error:
 report["error_type"]=type(error).__name__
report.update(observed_body_bytes=n,sha256=sha.hexdigest(),elapsed_seconds=time.monotonic()-start)
raw=json.dumps(report,sort_keys=True,ensure_ascii=True,allow_nan=False)+"\n"
with (out/"receipt.json").open("x") as f: f.write(raw);f.flush();os.fsync(f.fileno())
print(raw,end="",flush=True)
raise SystemExit(0 if report["complete"] else 2)
