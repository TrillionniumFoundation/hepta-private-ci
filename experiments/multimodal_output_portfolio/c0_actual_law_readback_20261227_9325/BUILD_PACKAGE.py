import hashlib,json,os,sys,zipfile
from pathlib import Path
p=json.load(sys.stdin)
def pin(b):return {"bytes":len(b),"sha256":hashlib.sha256(b).hexdigest()}
def unwrap(x):
 if x.get("structuredContent") is not None:return x["structuredContent"]
 return json.loads(next(c["text"] for c in x["content"] if c["type"]=="text"))
raw={}
for row in p["copies"]:
 path=Path(row["path"]);st=path.lstat()
 if not path.is_file() or path.is_symlink() or st.st_nlink!=1:raise ValueError("Regular single-link source")
 b=path.read_bytes()
 if pin(b)!={k:row[k] for k in ("bytes","sha256")}:raise ValueError("Frozen original changed")
 raw[row["name"]]=b
for name,text in p["new_files"].items():
 if name in raw or "/" in name:raise ValueError("Unique flat public member")
 raw[name]=text.encode()
start,status,logs=(unwrap(json.loads(raw[n])) for n in ("NORMAL_START.json","NORMAL_STATUS.json","NORMAL_LOGS.json"))
job="1a2b8f15a3d-49c7-c39"
assert start["job"]["id"]==status["job_id"]==logs["job_id"]==job
assert status["state"]=="succeeded" and status["exit_code"]==0
assert status["output_complete"] and status["output_durable"]
for name in ("stdout","stderr"):
 s=logs[name];b=bytes.fromhex(s["bytes_hex"])
 assert s["offset"]==0 and s["eof"] and s["next_offset"]==s["size"]==len(b)
 assert s["text"].encode()==b and status["log_bytes"][name]=={"seen":len(b),"stored":len(b)}
 assert status["log_synced"][name] and not status["log_truncated"][name] and status["log_errors"][name] is None
assert logs["stderr"]["size"]==0
printed=json.loads(logs["stdout"]["text"])
assert printed["result"]==json.loads(raw["RESULT.json"])
assert printed["result_pin"]==pin(raw["RESULT.json"])
r=printed["result"];assert r["passed"] and r["actual_scalar_records"]==32 and r["paired_scalar_entries"]==64
assert r["all_actual_laws"]["sha256"]==pin(raw["ALL_ACTUAL_LAWS.json"])["sha256"]
manifest={"schema":"ndu.c0.actual-law.public-package.v1","files":{n:pin(b) for n,b in sorted(raw.items())},"existing_readback_job_id":job,"new_science_calls":0,"new_target_reads":0}
raw["PUBLIC_MANIFEST.json"]=(json.dumps(manifest,sort_keys=True,indent=2)+"\n").encode()
root=Path(p["directory"]);root.mkdir(exist_ok=False)
for n,b in raw.items():
 with (root/n).open("xb") as f:f.write(b);f.flush();os.fsync(f.fileno())
 assert (root/n).read_bytes()==b
archive=root/"public_package.zip"
with zipfile.ZipFile(archive,"x",compression=zipfile.ZIP_DEFLATED,compresslevel=9) as z:
 for n,b in sorted(raw.items()):
  info=zipfile.ZipInfo(n,date_time=(1980,1,1,0,0,0));info.compress_type=zipfile.ZIP_DEFLATED;info.external_attr=0o600<<16
  z.writestr(info,b)
with zipfile.ZipFile(archive) as z:
 assert sorted(z.namelist())==sorted(raw)
 for n,b in raw.items():assert z.read(n)==b
out={"passed":True,"directory":str(root),"archive":{"path":str(archive),**pin(archive.read_bytes())},"manifest":{"path":str(root/"PUBLIC_MANIFEST.json"),**pin(raw["PUBLIC_MANIFEST.json"])},"files":len(raw),"original_scientific_execution_repeated":False,"new_private_target_reads":0}
b=(json.dumps(out,sort_keys=True,indent=2)+"\n").encode()
with (root/"PACKAGE_RESULT.json").open("xb") as f:f.write(b);f.flush();os.fsync(f.fileno())
print(json.dumps(out,sort_keys=True))
