from pathlib import Path
import hashlib,json,os,sys,zipfile
p=json.load(sys.stdin)
def pin(b):return {"bytes":len(b),"sha256":hashlib.sha256(b).hexdigest()}
def unwrap(x):
 if x.get("structuredContent")is not None:return x["structuredContent"]
 return json.loads(next(c["text"] for c in x["content"] if c["type"]=="text"))
raw={}
for row in p["copies"]:
 f=Path(row["path"]);st=f.lstat()
 assert f.is_file() and not f.is_symlink() and st.st_nlink==1 and 0<st.st_size<4<<20
 b=f.read_bytes();assert pin(b)=={k:row[k] for k in ("bytes","sha256")}
 raw[row["name"]]=b
for n,t in p["new_files"].items():
 assert n not in raw and "/"not in n
 raw[n]=t.encode()
for prefix,result_name,expected_job in (("NUMERIC","RESULT.json","1a2b91fe801-49c7-fcb"),("MENU","MENU_EXPLANATION.json","1a2b9234b4e-49c7-1016")):
 request=json.loads(raw[prefix+"_REQUEST.json"])
 start,status,logs=(unwrap(json.loads(raw[prefix+"_"+k+".json"])) for k in ("START","STATUS","LOGS"))
 assert start["job"]["id"]==status["job_id"]==logs["job_id"]==expected_job
 assert status["state"]=="succeeded" and status["exit_code"]==0 and status["output_complete"] and status["output_durable"]
 for k in ("args","cwd","executable","host","idempotency_key"):assert start["job"][k]==request[k]
 for name in ("stdout","stderr"):
  s=logs[name];b=bytes.fromhex(s["bytes_hex"])
  assert s["offset"]==0 and s["eof"] and s["next_offset"]==s["size"]==len(b)
  assert s["text"].encode()==b and status["log_bytes"][name]=={"seen":len(b),"stored":len(b)}
  assert status["log_synced"][name] and not status["log_truncated"][name] and status["log_errors"][name]is None
 assert logs["stderr"]["size"]==0
 printed=json.loads(logs["stdout"]["text"]);assert {k:printed["result"][k] for k in ("bytes","sha256")}==pin(raw[result_name])
 assert json.loads(raw[result_name])["passed"]is True
manifest={"schema":"ndu.new7.numeric-readback.public-package.v1","files":{n:pin(b) for n,b in sorted(raw.items())},"new_science_calls":0,"numeric_readback_job":"1a2b91fe801-49c7-fcb","post_target_menu_diagnostic_job":"1a2b9234b4e-49c7-1016"}
raw["PUBLIC_MANIFEST.json"]=(json.dumps(manifest,sort_keys=True,indent=2)+"\n").encode()
root=Path(p["directory"]);os.umask(0o077);root.mkdir(exist_ok=False)
for n,b in raw.items():
 with (root/n).open("xb")as f:f.write(b);f.flush();os.fsync(f.fileno())
 assert(root/n).read_bytes()==b
archive=root/"public_package.zip"
with zipfile.ZipFile(archive,"x",compression=zipfile.ZIP_DEFLATED,compresslevel=9)as z:
 for n,b in sorted(raw.items()):
  info=zipfile.ZipInfo(n,date_time=(1980,1,1,0,0,0));info.compress_type=zipfile.ZIP_DEFLATED;info.external_attr=0o600<<16;z.writestr(info,b)
with zipfile.ZipFile(archive)as z:
 assert sorted(z.namelist())==sorted(raw)
 for n,b in raw.items():assert z.read(n)==b
out={"passed":True,"directory":str(root),"files":len(raw),"archive":{"path":str(archive),**pin(archive.read_bytes())},"manifest":{"path":str(root/"PUBLIC_MANIFEST.json"),**pin(raw["PUBLIC_MANIFEST.json"])},"new_science_calls":0}
b=(json.dumps(out,sort_keys=True,indent=2)+"\n").encode()
with(root/"PACKAGE_RESULT.json").open("xb")as f:f.write(b);f.flush();os.fsync(f.fileno())
print(json.dumps(out,sort_keys=True))
