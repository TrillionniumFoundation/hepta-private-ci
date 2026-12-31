import hashlib,io,json,os,resource,signal,stat,sys,time,traceback,urllib.request,zipfile
from pathlib import Path
C=json.loads("{\"root\":\"/home/qian-qi/ndu-r380-colab-crypto-repair-282018-v1\",\"target\":\"/home/qian-qi/.hepta-colab-releases/sdk-20261107-d2d977949417/venv/lib/python3.14/site-packages/cryptography/hazmat/bindings/_rust.abi3.so\",\"member\":\"cryptography/hazmat/bindings/_rust.abi3.so\",\"metadata\":{\"/home/qian-qi/.hepta-colab-releases/sdk-20261107-d2d977949417/venv/lib/python3.14/site-packages/cryptography-50.0.2.dist-info/METADATA\":{\"bytes\":4394,\"sha256\":\"047cfc71226409de4318b360aef15c63a2adf609731e3dcf7fe932f14ea042ee\"},\"/home/qian-qi/.hepta-colab-releases/sdk-20261107-d2d977949417/venv/lib/python3.14/site-packages/cryptography-50.0.2.dist-info/RECORD\":{\"bytes\":17871,\"sha256\":\"796f70f81e3a7f0cd00ca999858c82b942a7ef28f6c68764a0d97cbd94d03368\"},\"/home/qian-qi/.hepta-colab-releases/sdk-20261107-d2d977949417/venv/lib/python3.14/site-packages/cryptography-50.0.2.dist-info/WHEEL\":{\"bytes\":109,\"sha256\":\"39b425ce6c898e83f8b8cdeeb65dae690d3ab9f2382ca9c3860e77bf6d34077a\"}},\"wheel\":{\"filename\":\"cryptography-50.0.2-cp311-abi3-manylinux_2_34_x86_64.whl\",\"url\":\"https://files.pythonhosted.org/packages/d3/69/2c833a049475e0a3444e94c7d0aca0aa51d166374a449b09e92ac98138de/cryptography-50.0.2-cp311-abi3-manylinux_2_34_x86_64.whl\",\"bytes\":4752576,\"sha256\":\"9dab55f57c74c3cad24c323bacbbd04be4705ba6eb0d92e920b1fc4837ed5079\"},\"native\":{\"bytes\":14434376,\"sha256\":\"1e5d23fa66915204b9b67202a46993844d81cda56f6ad52cead2def37617ee29\"}}")
R=Path(C["root"]);T=Path(C["target"]);start=time.monotonic()
result={"schema":"hepta.r380.restore-original-sdk-native.v1","passed":False,"published":False,"owned_root":False,"first_error":None,"config":C,"model_calls":0,"provider_calls":0}
def pin(b):return {"bytes":len(b),"sha256":hashlib.sha256(b).hexdigest()}
def read(p,n):
 fd=os.open(p,os.O_RDONLY|os.O_NOFOLLOW)
 try:
  s=os.fstat(fd)
  if not stat.S_ISREG(s.st_mode) or s.st_size>n:raise ValueError("bounded regular input")
  with os.fdopen(os.dup(fd),"rb") as f:b=f.read(n+1)
  a=os.fstat(fd)
  if len(b)>n or any(getattr(s,k)!=getattr(a,k) for k in ("st_dev","st_ino","st_size","st_mtime_ns","st_ctime_ns")):raise ValueError("input changed")
  return b
 finally:os.close(fd)
def put(p,b):
 with p.open("xb") as f:
  f.write(b);f.flush();os.fsync(f.fileno())
 if read(p,len(b))!=b:raise ValueError("write readback")
try:
 os.umask(0o077)
 for k,v in [(resource.RLIMIT_CPU,(30,35)),(resource.RLIMIT_AS,(536870912,536870912)),(resource.RLIMIT_FSIZE,(33554432,33554432)),(resource.RLIMIT_CORE,(0,0))]:resource.setrlimit(k,v)
 signal.alarm(120)
 if len(sys.argv)!=2 or pin(read(__file__,16384))["sha256"]!=sys.argv[1]:raise ValueError("reviewed repair source pin")
 result["source_sha256"]=sys.argv[1]
 R.mkdir(mode=0o700,exist_ok=False);result["owned_root"]=True
 for p,v in C["metadata"].items():
  if pin(read(p,65536))!=v:raise ValueError("original metadata changed")
 if T.exists() or T.is_symlink():raise FileExistsError("target is no longer absent")
 free=os.statvfs(R).f_bavail*os.statvfs(R).f_frsize
 if free<67108864:raise ValueError("64MiB free-space floor")
 result["free_bytes_before"]=free
 with urllib.request.urlopen(C["wheel"]["url"],timeout=30) as response:
  if not response.geturl().startswith("https://files.pythonhosted.org/"):raise ValueError("download origin")
  wheel=response.read(C["wheel"]["bytes"]+1)
 if pin(wheel)!={k:C["wheel"][k] for k in ("bytes","sha256")}:raise ValueError("wheel pin")
 put(R/C["wheel"]["filename"],wheel)
 with zipfile.ZipFile(io.BytesIO(wheel)) as z:
  selected=[x for x in z.infolist() if x.filename==C["member"]]
  if len(selected)!=1 or selected[0].file_size!=C["native"]["bytes"]:raise ValueError("unique original native member")
  mode=(selected[0].external_attr>>16)&0o777
  if mode not in (0o644,0o755):raise ValueError("ordinary native mode")
  with z.open(selected[0]) as f:native=f.read(C["native"]["bytes"]+1)
 if pin(native)!=C["native"]:raise ValueError("installed RECORD native pin")
 temp=R/"native-original.part";put(temp,native);os.chmod(temp,mode)
 if temp.stat().st_dev!=T.parent.stat().st_dev:raise ValueError("same-device publication")
 os.link(temp,T,follow_symlinks=False);result["published"]=True;temp.unlink()
 fd=os.open(T.parent,os.O_RDONLY|os.O_DIRECTORY)
 try:os.fsync(fd)
 finally:os.close(fd)
 if T.stat().st_nlink!=1 or pin(read(T,C["native"]["bytes"]))!=C["native"]:raise ValueError("published native identity")
 for p,v in C["metadata"].items():
  if pin(read(p,65536))!=v:raise ValueError("metadata changed after repair")
 result.update(passed=True,mode=mode,original_metadata_before_after_unchanged=True,published_native=C["native"])
except BaseException as e:result["first_error"]={"type":type(e).__name__,"message":str(e),"traceback":traceback.format_exc()}
finally:
 signal.alarm(0);result["elapsed_seconds"]=time.monotonic()-start;result_pin=None
 if result["owned_root"]:
  try:
   raw=(json.dumps(result,sort_keys=True,separators=(",",":"))+"\n").encode();put(R/"RESULT.json",raw);result_pin=pin(raw)
  except BaseException as e:result.update(passed=False,result_write_error={"type":type(e).__name__,"message":str(e)})
 print(json.dumps({"result":result,"result_path":str(R/"RESULT.json"),"result_pin":result_pin},sort_keys=True),flush=True)
sys.exit(0 if result["passed"] and result_pin is not None else 1)
