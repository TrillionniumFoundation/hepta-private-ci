import hashlib,json,os,resource,signal,stat,time
from pathlib import Path
ROOT=Path("/home/qq/.local/share/hepta-research/released-reader-opus-mem-assoc2-cd3d-20261129-v1")
KNOWN=json.loads("[{\"name\":\"pandas\",\"version\":\"2.3.3\",\"filename\":\"pandas-2.3.3-cp314-cp314-manylinux_2_24_x86_64.manylinux_2_28_x86_64.whl\",\"bytes\":12332638,\"sha256\":\"ee67acbbf05014ea6c763beb097e03cd629961c8a632075eeb34247120abcb4b\",\"url\":\"https://files.pythonhosted.org/packages/15/b2/0e62f78c0c5ba7e3d2c5945a82456f4fac76c480940f805e0b97fcbc2f65/pandas-2.3.3-cp314-cp314-manylinux_2_24_x86_64.manylinux_2_28_x86_64.whl\"},{\"name\":\"pyarrow\",\"version\":\"22.0.0\",\"filename\":\"pyarrow-22.0.0-cp314-cp314-manylinux_2_28_x86_64.whl\",\"bytes\":47737765,\"sha256\":\"6dda1ddac033d27421c20d7a7943eec60be44e0db4e079f33cc5af3b8280ccde\",\"url\":\"https://files.pythonhosted.org/packages/55/fc/4945896cc8638536ee787a3bd6ce7cec8ec9acf452d78ec39ab328efa0a1/pyarrow-22.0.0-cp314-cp314-manylinux_2_28_x86_64.whl\"},{\"name\":\"huggingface-hub\",\"version\":\"1.4.1\",\"filename\":\"huggingface_hub-1.4.1-py3-none-any.whl\",\"bytes\":553326,\"sha256\":\"9931d075fb7a79af5abc487106414ec5fba2c0ae86104c0c62fd6cae38873d18\",\"url\":\"https://files.pythonhosted.org/packages/d5/ae/2f6d96b4e6c5478d87d606a1934b5d436c4a2bce6bb7c6fdece891c128e3/huggingface_hub-1.4.1-py3-none-any.whl\"},{\"name\":\"transformers\",\"version\":\"5.1.0\",\"filename\":\"transformers-5.1.0-py3-none-any.whl\",\"bytes\":10276537,\"sha256\":\"de534b50c9b2ce6217fc56421075a1734241fb40704fdc90f50f6a08fc533d59\",\"url\":\"https://files.pythonhosted.org/packages/b7/66/57042d4b0f1ede8046d7ae6409bf3640df996e9cbc3fe20467aa29badc54/transformers-5.1.0-py3-none-any.whl\"},{\"name\":\"peft\",\"version\":\"0.18.0\",\"filename\":\"peft-0.18.0-py3-none-any.whl\",\"bytes\":556427,\"sha256\":\"624f69ca6393b765ccc6734adda7ca57d80b238f0900a42c357d8b67a03d62ff\",\"url\":\"https://files.pythonhosted.org/packages/0f/55/481bf25613d40ef53534f664deba7b138fe566356b6ca10304e2b3b2529c/peft-0.18.0-py3-none-any.whl\"},{\"name\":\"safetensors\",\"version\":\"0.7.0\",\"filename\":\"safetensors-0.7.0-cp38-abi3-manylinux_2_17_x86_64.manylinux2014_x86_64.whl\",\"bytes\":507152,\"sha256\":\"dac7252938f0696ddea46f5e855dd3138444e82236e3be475f54929f0c510d48\",\"url\":\"https://files.pythonhosted.org/packages/a0/60/429e9b1cb3fc651937727befe258ea24122d9663e4d5709a48c9cbfceecb/safetensors-0.7.0-cp38-abi3-manylinux_2_17_x86_64.manylinux2014_x86_64.whl\"}]")
OUT=ROOT/"dependency_failures_custody_v1"
KEY="reader-dependency-two-failures-byte-census-v1-20261129-cd3d"
def require(v,m):
 if not v: raise RuntimeError(m)
def fail(_s,_f): raise TimeoutError("10s metadata census wall")
began=time.monotonic()
resource.setrlimit(resource.RLIMIT_AS,(134217728,134217728))
resource.setrlimit(resource.RLIMIT_CPU,(5,5))
signal.signal(signal.SIGALRM,fail);signal.alarm(10)
OUT.mkdir(mode=0o700)
rows=[];nodes=0;total=0
for base in (ROOT/"dependency_resolution_v1",ROOT/"dependency_resolution_v2"):
 pending=[(base,0)]
 while pending:
  directory,depth=pending.pop()
  require(depth<=12,"directory depth")
  for path in sorted(directory.iterdir()):
   nodes+=1;require(nodes<=2048,"entry count")
   si=path.lstat()
   if stat.S_ISDIR(si.st_mode):pending.append((path,depth+1));continue
   require(stat.S_ISREG(si.st_mode) and si.st_nlink==1,"regular single-link only")
   total+=si.st_size;require(total<=134217728,"total byte bound")
   fd=os.open(path,os.O_RDONLY|os.O_NOFOLLOW)
   try:
    before=os.fstat(fd);h=hashlib.sha256();n=0;prefix=b""
    while block:=os.read(fd,262144):
     if not prefix:prefix=block[:8]
     h.update(block);n+=len(block)
    after=os.fstat(fd)
    require((before.st_dev,before.st_ino,before.st_size,before.st_mtime_ns,before.st_ctime_ns)==(after.st_dev,after.st_ino,after.st_size,after.st_mtime_ns,after.st_ctime_ns) and n==before.st_size,"file changed")
   finally:os.close(fd)
   digest=h.hexdigest()
   matches=[x for x in KNOWN if x["bytes"]==n and x["sha256"]==digest]
   name_matches=[x for x in KNOWN if x["filename"]==path.name]
   rows.append({"path":str(path),"bytes":n,"sha256":digest,"first8_hex":prefix.hex(),"metadata_stat":[si.st_dev,si.st_ino,si.st_mtime_ns,si.st_ctime_ns],"complete_official_wheel_matches":matches,"same_filename_expected_wheels":name_matches})
usage=resource.getrusage(resource.RUSAGE_SELF)
result={"schema":"released-reader.failed-resolution-byte-custody.v1","status":"PASS_READ_ONLY_BOUNDED_CENSUS","key":KEY,"source_roots":[str(ROOT/"dependency_resolution_v1"),str(ROOT/"dependency_resolution_v2")],"files":rows,"file_count":len(rows),"entry_count":nodes,"bytes_read":total,"wall_seconds":time.monotonic()-began,"cpu_seconds":usage.ru_utime+usage.ru_stime,"peak_rss_kib":usage.ru_maxrss,"pip_processes":0,"wheel_installs":0,"model_forwards":0,"parquet_decodes":0,"candidate_metadata_parses":0,"old_failure_status_changed":False,"wheel_matching_scope":"Only original six top-version official metadata pins are matched here; unmatched temporary files remain raw bytes, not a dependency lock."}
raw=(json.dumps(result,indent=2,sort_keys=True)+"\n").encode()
fd=os.open(OUT/"RESULT.json",os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,0o600)
try:
 view=memoryview(raw)
 while view:
  n=os.write(fd,view);require(n>0,"short write");view=view[n:]
 os.fsync(fd)
finally:os.close(fd)
dfd=os.open(OUT,os.O_RDONLY|os.O_DIRECTORY)
try:os.fsync(dfd)
finally:os.close(dfd)
signal.alarm(0)
print(json.dumps({"status":result["status"],"result_path":str(OUT/"RESULT.json"),"bytes":len(raw),"sha256":hashlib.sha256(raw).hexdigest(),"files":len(rows),"bytes_read":total,"complete_matches":[{"path":x["path"],"name":x["complete_official_wheel_matches"][0]["name"]} for x in rows if x["complete_official_wheel_matches"]]}),flush=True)
