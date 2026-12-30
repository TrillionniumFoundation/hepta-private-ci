import hashlib,json,os,pathlib,resource,shutil,sys,time,urllib.request
ROOT=pathlib.Path("/home/qq/c072-wsp-laya-cpu-20261229-v1")
def sha(raw):return hashlib.sha256(raw).hexdigest()
def memory():
 for line in pathlib.Path("/proc/self/cgroup").read_text().splitlines():
  if line.startswith("0::"):
   p=pathlib.Path("/sys/fs/cgroup")/line[3:].lstrip("/")
   return {k:(p/k).read_text().strip() for k in ("memory.max","memory.peak","memory.events","cpu.max")}
 raise RuntimeError("MISSING_SELF_CGROUP")
os.umask(0o077)
assert (ROOT/"TASK_OWNER.json").is_file()
probe=(ROOT/"dependency_import_probe_v2/RESULT.json").read_bytes()
assert sha(probe)=="44e3468f9a4dbfb269d3f6dac72d9c27cb8a228ffc8cfffe703072cca3bf471f"
assert json.loads(probe)["status"]=="PASS_CPU_DEPENDENCY_IMPORT_ONLY"
raw=(ROOT/"public-base-manifest.json").read_bytes()
assert sha(raw)=="3e5ec6c86be1cfa0bad3835467a7dd4b06f59f76dc956e920a3fcd2de6428701"
manifest=json.loads(raw)
assert manifest["repository"]=="convaiinnovations/laya-multilingual" and manifest["revision"]=="e4e9ddf21a7b1903b7acffd8814ad4307bf63a67"
assert shutil.disk_usage(ROOT).free>4*2**30
dst=ROOT/"public_base";dst.mkdir(mode=0o700,exist_ok=False)
record=ROOT/"public_base_download_v1";record.mkdir(mode=0o700,exist_ok=False)
start=time.monotonic();files=[];status="PASS_EXACT_PUBLIC_BASE_DOWNLOAD";error=None
try:
 for name,item in manifest["files"].items():
  assert name in {"encoder/config.json","model.safetensors","rl_agent_config.json","tokenizer/tokenizer.json","tokenizer/tokenizer_config.json"}
  target=dst/name;target.parent.mkdir(mode=0o700,parents=True,exist_ok=True)
  partial=target.with_name(target.name+".partial")
  url="https://huggingface.co/"+manifest["repository"]+"/resolve/"+manifest["revision"]+"/"+name
  h=hashlib.sha256();count=0;t=time.monotonic()
  try:
   with urllib.request.urlopen(url,timeout=60) as response,partial.open("xb") as output:
    assert response.status==200
    while True:
     chunk=response.read(1024**2)
     if not chunk:break
     count+=len(chunk);assert count<=item["size"]
     h.update(chunk);output.write(chunk)
    output.flush();os.fsync(output.fileno())
   assert count==item["size"] and h.hexdigest()==item["sha256"]
   partial.rename(target);target.chmod(0o400)
   files.append({"file":name,"url":url,"bytes":count,"sha256":h.hexdigest(),"status":"PASS","wall_seconds":time.monotonic()-t})
  except Exception:
   files.append({"file":name,"url":url,"bytes":count,"partial_sha256":h.hexdigest(),"status":"FAIL_RETAINED","wall_seconds":time.monotonic()-t})
   raise
 with (dst/"base-manifest.json").open("xb") as output:output.write(raw)
 (dst/"base-manifest.json").chmod(0o400)
except Exception as exc:
 status="DOWNLOAD_FAILED_RETAINED_NO_RETRY";error={"type":type(exc).__name__,"message":str(exc)}
result={"schema":"hepta.wsp.public-laya-base-download.v1","status":status,"error":error,"base_manifest_sha256":sha(raw),"dependency_probe_sha256":sha(probe),"files":files,"total_bytes_received":sum(x["bytes"] for x in files),"wall_seconds":time.monotonic()-start,"cgroup":memory(),"model_forwards":0,"private_sample_uploads":0,"original_pocket4_files_changed":False,"new_task_cache_cleanup_required":True}
result_raw=(json.dumps(result,sort_keys=True)+"\n").encode()
(record/"RESULT.json").write_bytes(result_raw);sys.stdout.buffer.write(result_raw)
raise SystemExit(0 if status=="PASS_EXACT_PUBLIC_BASE_DOWNLOAD" else 1)
