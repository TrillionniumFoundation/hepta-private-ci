"""One bounded normal-host range continuation after the observed terminal timeout."""
import argparse,hashlib,json,os,re,shutil,signal,time,traceback,urllib.request
from pathlib import Path
from quality_contract import CLIP_SHA,CLIP_URL,checked,descriptor,read_json,save
from acquire_assets import deadline
PREFIX_BYTES=212860928
PREFIX_SHA="a676cf1dcae52bcdc7c3de92110b1503aac7d643ab0fbe7fa531016a23d7c4bd"
TOTAL_BYTES=932768134
ETAG="0x8D9E066B4FC06FA"
INSPECTION_SHA="619bf15e9ad38071de4351a29454ee4305b40d29f37e3eab52d386f431779053"
FAILURE_SHA="1c9d69d20b3a267e401fed80ee0565a564ee2293a942c6f58e6b06ce15d1db67"
def atomic_save(p,v):
 q=p.with_suffix(p.suffix+".tmp");save(q,v);q.replace(p)
def main(a):
 start=time.perf_counter();root=Path(a.assets_root);out=Path(a.output)
 inspected=read_json(checked(root/"clip_prefix_inspection.json",INSPECTION_SHA))
 failed=read_json(checked(root/"clip/acquisition.json",FAILURE_SHA))
 if failed["complete"] or inspected["bytes"]!=PREFIX_BYTES or inspected["sha256"]!=PREFIX_SHA:
  raise AssertionError("Exact terminal prefix/failure")
 out.mkdir(parents=True,exist_ok=True)
 with (out/"operation_claim.json").open("x") as f:
  json.dump({"operation_id":a.operation_id,"source":descriptor(__file__),"previous_failure_sha256":FAILURE_SHA},f);f.write("\n")
 report=dict(schema="natural-clip-bounded-range-continuation-v1",operation_id=a.operation_id,
  complete=False,source=descriptor(__file__),prefix_bytes=PREFIX_BYTES,prefix_sha256=PREFIX_SHA,
  total_expected_bytes=TOTAL_BYTES,full_expected_sha256=CLIP_SHA,previous_failure_sha256=FAILURE_SHA,
  network_seconds_cap=2400,outer_seconds_cap=2460,new_download_bytes=0,
  quality_output_observed=False,automatic_retries=0,cloud_input_split=False,errors=[])
 signal.signal(signal.SIGALRM,deadline);signal.alarm(2400)
 try:
  original=checked(root/"clip/ViT-L-14.pt.partial",PREFIX_SHA,PREFIX_BYTES)
  if shutil.disk_usage(out).free<2*1024**3:raise RuntimeError("Require 2 GiB free disk")
  partial=out/"ViT-L-14.pt.partial";h=hashlib.sha256();copied=0
  with original.open("rb") as old,partial.open("xb") as target:
   while block:=old.read(1048576):target.write(block);h.update(block);copied+=len(block)
   target.flush();os.fsync(target.fileno())
  if copied!=PREFIX_BYTES or h.hexdigest()!=PREFIX_SHA:raise AssertionError("Prefix copy identity")
  req=urllib.request.Request(CLIP_URL,headers={"User-Agent":"hepta-research-pinned-assets/1.0",
       "Range":"bytes="+str(PREFIX_BYTES)+"-","If-Range":'"'+ETAG+'"'})
  with urllib.request.urlopen(req,timeout=30) as response:
   report["http_status"]=response.status
   report["response_headers"]={k:response.headers.get(k) for k in ("Content-Length","Content-Range","ETag","Last-Modified")}
   if response.status!=206 or not response.geturl().startswith("https://"):
    raise AssertionError("Require HTTPS206; never accept second full body")
   parsed=re.fullmatch(r"bytes (\d+)-(\d+)/(\d+)",response.headers.get("Content-Range",""))
   if parsed is None or tuple(map(int,parsed.groups()))!=(PREFIX_BYTES,TOTAL_BYTES-1,TOTAL_BYTES):
    raise AssertionError("Exact remaining Content-Range")
   etag=response.headers.get("ETag")
   if etag is None or etag.strip('"')!=ETAG:raise AssertionError("Entity identity changed")
   declared=response.headers.get("Content-Length")
   if declared is not None and int(declared)!=TOTAL_BYTES-PREFIX_BYTES:raise AssertionError("Remaining byte length")
   atomic_save(out/"continuation.partial.json",report)
   with partial.open("ab") as target:
    while True:
     if time.perf_counter()-start>2400:raise TimeoutError("2400-second source cap")
     block=response.read(1048576)
     if not block:break
     report["new_download_bytes"]+=len(block)
     if PREFIX_BYTES+report["new_download_bytes"]>TOTAL_BYTES:raise AssertionError("Byte cap")
     target.write(block);h.update(block)
     if report["new_download_bytes"]%(16*1048576)==0:
      report["elapsed_seconds"]=time.perf_counter()-start;atomic_save(out/"continuation.partial.json",report)
    target.flush();os.fsync(target.fileno())
  if PREFIX_BYTES+report["new_download_bytes"]!=TOTAL_BYTES or h.hexdigest()!=CLIP_SHA:
   raise AssertionError("Full official byte identity")
  final=out/"ViT-L-14.pt";partial.rename(final);report["asset"]=descriptor(final);report["complete"]=True
 except Exception:report["errors"].append(traceback.format_exc())
 finally:
  signal.alarm(0);report["elapsed_seconds"]=time.perf_counter()-start;atomic_save(out/"continuation.json",report)
 print(json.dumps({"complete":report["complete"],"receipt":descriptor(out/"continuation.json"),
                   "asset":report.get("asset"),"errors":report["errors"]}),flush=True)
 return 0 if report["complete"] else 4
if __name__=="__main__":
 p=argparse.ArgumentParser()
 for n in ("assets-root","output","operation-id"):p.add_argument("--"+n,required=True)
 raise SystemExit(main(p.parse_args()))
