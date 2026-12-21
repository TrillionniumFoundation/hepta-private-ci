import os,sys,json,hashlib,pathlib,stat,resource,signal,zipfile,time
os.umask(0o077)
resource.setrlimit(resource.RLIMIT_CPU,(15,16))
resource.setrlimit(resource.RLIMIT_FSIZE,(16777216,16777216))
signal.alarm(40)
raw=sys.stdin.buffer.read(65537);assert len(raw)<=65536 and hashlib.sha256(raw).hexdigest()==sys.argv[1]
cfg=json.loads(raw);root=pathlib.Path(cfg["task_root"]);src=pathlib.Path(cfg["source_root"])
assert str(root)=="/home/qian-qi/HeptaRuntimeTasks/ndu-r3-checkpoint-reception-v1" and not root.exists() and root.parent.resolve()==root.parent
assert str(src)=="/home/qian-qi/HeptaRuntimeTasks/ndu-full-theta-phase1-cell-reserve-v1/actual_one" and len(cfg["files"])==6
assert {p["name"] for p in cfg["files"]}=={"checkpoints/"+l+s for l in ("lambda_1","lambda_1_2","lambda_1_4") for s in (".f32le",".layout.json")}
started=time.monotonic();reads=0
def original(pin):
 global reads
 p=src/pin["name"];a=p.lstat()
 assert p.resolve()==p and stat.S_ISREG(a.st_mode) and a.st_nlink==1 and a.st_size==pin["bytes"]<=4194304
 b=p.read_bytes();c=p.lstat();assert (a.st_dev,a.st_ino,a.st_size,a.st_mtime_ns,a.st_ctime_ns)==(c.st_dev,c.st_ino,c.st_size,c.st_mtime_ns,c.st_ctime_ns)
 assert len(b)==pin["bytes"] and hashlib.sha256(b).hexdigest()==pin["sha256"]
 reads+=len(b);assert reads<=33554432
 return b
root.mkdir(mode=0o700)
with (root/"INPUT.json").open("xb") as f:f.write(raw)
archive=root/"CHECKPOINTS.zip"
with zipfile.ZipFile(archive,"x",compression=zipfile.ZIP_DEFLATED,compresslevel=6) as z:
 for pin in cfg["files"]:
  info=zipfile.ZipInfo(pin["name"],date_time=(1980,1,1,0,0,0));info.compress_type=zipfile.ZIP_DEFLATED;info.create_system=3;info.external_attr=0o600<<16
  z.writestr(info,original(pin),compress_type=zipfile.ZIP_DEFLATED,compresslevel=6)
with zipfile.ZipFile(archive,"r") as z:
 assert z.namelist()==[p["name"] for p in cfg["files"]]
 for pin in cfg["files"]:assert z.read(pin["name"])==original(pin)
payload=archive.read_bytes();assert len(payload)<=16777216
result={"schema":"root-r3-three-checkpoint-lossless-package-result-v1","status":"PASS","input_sha256":sys.argv[1],"files":cfg["files"],"archive":{"name":"CHECKPOINTS.zip","bytes":len(payload),"sha256":hashlib.sha256(payload).hexdigest()},"all_six_complete_originals_equal_before_and_after":True,"all_six_archive_payloads_compared_byte_for_byte":True,"original_read_bytes":reads,"scientific_execution":False,"model_or_norm_or_gradient_calls":0,"wall_seconds":time.monotonic()-started}
with (root/"RESULT.json").open("x") as f:json.dump(result,f,sort_keys=True,separators=(",",":"));f.write("\n")
print(json.dumps(result,sort_keys=True,separators=(",",":")),flush=True)
