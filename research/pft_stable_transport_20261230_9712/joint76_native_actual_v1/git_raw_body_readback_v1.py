import hashlib,json,resource,signal,sys,time,urllib.request
resource.setrlimit(resource.RLIMIT_CPU,(25,30))
resource.setrlimit(resource.RLIMIT_AS,(268435456,268435456))
resource.setrlimit(resource.RLIMIT_FSIZE,(1048576,1048576))
resource.setrlimit(resource.RLIMIT_NOFILE,(64,64))
resource.setrlimit(resource.RLIMIT_CORE,(0,0))
signal.alarm(100)
items=json.loads("[{\"path\":\"research/pft_stable_transport_20261230_9712/joint76_native_actual_v1/archive/native/science/KL_FREE.npz\",\"bytes\":2421386,\"sha256\":\"20343babc42eab1bc04a0509cf0e0b86f0df234fea11f3410267441a90695fe7\"},{\"path\":\"research/pft_stable_transport_20261230_9712/joint76_native_actual_v1/archive/native/science/KL_NEW32.npz\",\"bytes\":6456106,\"sha256\":\"821f85c7f095df11d91721050d1c685621de636ebe09d3012bf3a9f8b2b14e0f\"},{\"path\":\"research/pft_stable_transport_20261230_9712/joint76_native_actual_v1/archive/native/science/KL_PROTECT.npz\",\"bytes\":6456106,\"sha256\":\"a4b5172e9e196e1d476d241c82233d5ac6846587c564b59d1af195414b85c4a1\"},{\"path\":\"research/pft_stable_transport_20261230_9712/joint76_native_actual_v1/archive/native/science/KL_TEACHER.npz\",\"bytes\":2421386,\"sha256\":\"0be528f1711ed181b666602b31adef0a026df6e69adac1f16e39d9f038fe9224\"}]")
root="https://raw.githubusercontent.com/TrillionniumFoundation/hepta-private-ci/49b780afed8afd4edc2e88f14f03412cb0bde6e0/"
started=time.monotonic(); rows=[]; ok=True
for item in items:
 t=time.monotonic(); h=hashlib.sha256(); n=0
 try:
  req=urllib.request.Request(root+item["path"],headers={"User-Agent":"pft-raw-artifact-integrity/1"})
  with urllib.request.urlopen(req,timeout=20) as response:
   if response.status!=200: raise RuntimeError("HTTP status")
   while True:
    block=response.read(65536)
    if not block: break
    n+=len(block)
    if n>item["bytes"]: raise RuntimeError("excess body")
    h.update(block)
  good=n==item["bytes"] and h.hexdigest()==item["sha256"]
  row={"path":item["path"],"bytes":n,"sha256":h.hexdigest(),"matches":good,"wall_seconds":time.monotonic()-t}
 except Exception as e:
  good=False;row={"path":item["path"],"bytes_observed":n,"error":type(e).__name__+":"+str(e),"matches":False,"wall_seconds":time.monotonic()-t}
 rows.append(row);ok=ok and good
u=resource.getrusage(resource.RUSAGE_SELF)
print(json.dumps({"schema":"pft.native88.git-raw-binary-readback.v1","commit":"49b780afed8afd4edc2e88f14f03412cb0bde6e0","files":rows,"passed":ok,"wall_seconds":time.monotonic()-started,"self_user_seconds":u.ru_utime,"self_system_seconds":u.ru_stime,"self_maxrss_KiB":u.ru_maxrss,"npz_decodes":0,"model_forwards":0,"scope":"Public HTTP body streamed in 65536-byte chunks; no files opened as arrays, no scientific recomputation."},sort_keys=True),flush=True)
sys.exit(0 if ok else 1)
