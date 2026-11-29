import hashlib,json,os,resource,stat,time,urllib.request
from pathlib import Path
ROOT=Path("/home/qq/.local/share/hepta-research/laya-fixed-base-byte-recovery-cd3d-20261129-v1")
URL="https://huggingface.co/convaiinnovations/laya-multilingual/resolve/e4e9ddf21a7b1903b7acffd8814ad4307bf63a67/model.safetensors"
EXPECTED_SIZE=643835514
EXPECTED_SHA="9d628fd971b700382ac6f65920a86f149777b2e748e0c955fb3b19695aa8f204"
os.umask(0o077)
resource.setrlimit(resource.RLIMIT_CPU,(90,90));resource.setrlimit(resource.RLIMIT_AS,(256*1024**2,256*1024**2));resource.setrlimit(resource.RLIMIT_FSIZE,(650*1024**2,650*1024**2));resource.setrlimit(resource.RLIMIT_NOFILE,(128,128))
partial=ROOT/"model.safetensors.partial";dest=ROOT/"model.safetensors"
assert not partial.exists() and not dest.exists()
started=time.monotonic();count=0;h=hashlib.sha256();next_report=64*1024**2
req=urllib.request.Request(URL,headers={"User-Agent":"Hepta-WSP-Fixed-Byte-Recovery/1"})
with urllib.request.urlopen(req,timeout=45) as response,partial.open("xb") as out:
 assert response.status==200
 while True:
  block=response.read(1024**2)
  if not block:break
  count+=len(block);assert count<=EXPECTED_SIZE
  h.update(block);out.write(block)
  if count>=next_report:
   print(json.dumps({"bytes_received":count,"expected_bytes":EXPECTED_SIZE,"seconds":time.monotonic()-started,"numeric_decode":0}),flush=True)
   next_report+=64*1024**2
 out.flush();os.fsync(out.fileno())
assert count==EXPECTED_SIZE and h.hexdigest()==EXPECTED_SHA,"public fixed-byte identity mismatch"
os.link(partial,dest,follow_symlinks=False);partial.unlink()
s=os.lstat(dest);assert stat.S_ISREG(s.st_mode) and s.st_nlink==1 and s.st_size==EXPECTED_SIZE
fd=os.open(ROOT,os.O_RDONLY|os.O_DIRECTORY);os.fsync(fd);os.close(fd)
receipt={"schema":"hepta.laya.fixed-public-base-byte-recovery.v1","status":"PASS_WHOLE_PUBLIC_BASE_SHA","url":URL,"revision":"e4e9ddf21a7b1903b7acffd8814ad4307bf63a67","bytes":count,"sha256":h.hexdigest(),"path":str(dest),"seconds":time.monotonic()-started,"numeric_tensor_decodes":0,"encoder_or_nn_forwards":0,"training":0,"range_requests":0,"prior_local_cleanup_preserved":True}
body=(json.dumps(receipt,indent=2,sort_keys=True)+"\n").encode()
with (ROOT/"RECOVERY_RESULT_V1.json").open("xb") as f:f.write(body);f.flush();os.fsync(f.fileno())
print(json.dumps(receipt,sort_keys=True),flush=True)
