#!/usr/bin/env python3
"""One explicit HTTP Range continuation; preserves the original partial."""
import argparse,datetime,hashlib,json,os,resource,time,traceback,urllib.request
from pathlib import Path
SIZE=1315848919
SHA="067063aa20bfd2c78f00557e21458228aa7e6db5c1542661b9fd3d13912ad523"
PREFIX_SIZE=1009778688
PREFIX_SHA="54cfa92a4480a5d5fa7e28c4049b06e193a4c21c015c064493a62e0c07b08f26"
URL="https://huggingface.co/32V/MUNI/resolve/052aabbb6f07673a671edae187280a4196fb5917/muni_poe.pth"
def digest(p):
 h=hashlib.sha256()
 with p.open("rb") as f:
  while b:=f.read(1048576): h.update(b)
 return h.hexdigest()
def main(a):
 start=time.perf_counter(); out=Path(a.output); cache=Path(a.cache)
 if out.exists(): raise ValueError("Output already exists")
 out.mkdir(parents=True)
 r=dict(schema="muni-explicit-range-continuation-v1",complete=False,
  utc_start=datetime.datetime.now(datetime.timezone.utc).isoformat(),
  source_sha256=digest(Path(__file__)),protocol_sha256=digest(Path(a.protocol)),
  url=URL,original_job="1a2759d3d82-10ced-1a5f4",original_partial_preserved=True,
  expected_bytes=SIZE,expected_sha256=SHA,network_attempts=0,failures=[],
  neural_forward_calls=0,resource_limits_modified=False,
  file_size_limit=list(resource.getrlimit(resource.RLIMIT_FSIZE)))
 try:
  part=cache/"muni_poe.pth.part"; work=cache/"muni_poe.resume.part"; final=cache/"muni_poe.pth"
  if final.exists() or work.exists(): raise ValueError("Existing result requires reconciliation")
  if part.stat().st_size!=PREFIX_SIZE: raise AssertionError("Original prefix size")
  h=hashlib.sha256(); count=0
  with part.open("rb") as src,work.open("xb") as dst:
   while b:=src.read(1048576):
    dst.write(b); h.update(b); count+=len(b)
   if h.hexdigest()!=PREFIX_SHA: raise AssertionError("Original prefix hash")
   r.update(prefix_bytes=count,prefix_sha256=h.hexdigest())
   req=urllib.request.Request(URL,headers={"Range":f"bytes={count}-","Accept-Encoding":"identity"})
   r["network_attempts"]=1
   with urllib.request.urlopen(req,timeout=60) as response:
    r.update(http_status=response.status,content_range=response.headers.get("Content-Range"),
             content_length=response.headers.get("Content-Length"))
    expected=f"bytes {count}-{SIZE-1}/{SIZE}"
    if response.status!=206 or response.headers.get("Content-Range")!=expected:
     raise AssertionError("Server must honor the exact remaining byte range")
    if response.headers.get("Content-Length") not in (None,str(SIZE-count)):
     raise AssertionError("Unexpected suffix length")
    while b:=response.read(1048576):
     count+=len(b)
     if count>SIZE: raise AssertionError("Oversize response")
     dst.write(b); h.update(b)
     r.update(combined_bytes=count,combined_prefix_sha256=h.hexdigest())
     if time.perf_counter()-start>600: raise TimeoutError("600-second continuation bound")
   dst.flush(); os.fsync(dst.fileno())
  if count!=SIZE or h.hexdigest()!=SHA: raise AssertionError("Full checkpoint identity")
  if digest(work)!=SHA: raise AssertionError("Independent persisted-file hash")
  work.replace(final)
  r.update(complete=True,final_bytes=final.stat().st_size,final_sha256=SHA,cache_filename=final.name)
 except Exception:
  r["failures"].append(traceback.format_exc())
 r.update(seconds=time.perf_counter()-start,peak_rss_bytes=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss*1024)
 (out/"summary.json").write_text(json.dumps(r,indent=2)+"\n")
 print(json.dumps(r),flush=True)
 return 0 if r["complete"] else 4
if __name__=="__main__":
 p=argparse.ArgumentParser(); p.add_argument("--cache",required=True);p.add_argument("--output",required=True);p.add_argument("--protocol",required=True)
 raise SystemExit(main(p.parse_args()))
