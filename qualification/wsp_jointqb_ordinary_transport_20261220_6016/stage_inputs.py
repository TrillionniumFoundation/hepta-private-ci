from pathlib import Path
import hashlib,json,os,sys,zipfile
def need(x,m):
 if not x: raise ValueError(m)
def sha(b):return hashlib.sha256(b).hexdigest()
os.umask(0o077)
need(len(sys.argv)==3,"protocol and hash only")
raw=Path(sys.argv[1]).read_bytes();need(sha(raw)==sys.argv[2],"protocol pin");p=json.loads(raw)
archive=Path(p["archive"]["path"]);b=archive.read_bytes()
need(len(b)==p["archive"]["bytes"] and sha(b)==p["archive"]["sha256"],"transport zip pin")
specs=p["files"];need(len(specs)==15 and sum(x["bytes"] for x in specs)==1301399,"complete15")
out=Path(p["output_root"]);need(out.is_absolute() and out.parent.resolve()==out.parent,"canonical parent")
entry=Path(p["entry"]["path"]).read_bytes();need(len(entry)==p["entry"]["bytes"] and sha(entry)==p["entry"]["sha256"],"entry pin")
contents=[]
with zipfile.ZipFile(archive) as z:
 need(len(z.infolist())==15 and set(z.namelist())=={s["name"] for s in specs},"exact archive members")
 for s in specs:
  need(Path(s["name"]).name==s["name"] and s["name"] not in (".",".."),"flat name")
  i=z.getinfo(s["name"]);need(i.file_size==s["bytes"]<=4194304 and not i.flag_bits&1,"entry extent")
  b=z.read(s["name"]);need(len(b)==s["bytes"] and sha(b)==s["sha256"],"source pin");contents.append((s,b))
out.mkdir(mode=0o700,exist_ok=False)
files=[]
for s,b in contents:
 f=out/s["name"]
 with f.open("xb") as w:w.write(b);w.flush();os.fsync(w.fileno())
 need(f.stat().st_nlink==1 and sha(f.read_bytes())==s["sha256"],"full input readback")
 files.append({"name":s["name"],"path":str(f),"bytes":len(b),"sha256":s["sha256"]})
manifest={"schema":"hepta-private-input-manifest-v1","owning_task":p["request_id"],"is_private":True,"license_name":"private-user-research","total_bytes":1301399,"files":files}
m=Path(p["manifest_path"])
with m.open("x") as f:json.dump(manifest,f,sort_keys=True,indent=2);f.write("\n");f.flush();os.fsync(f.fileno())
answer={"status":"ALL15_REMOTE_PRIVATE_INPUTS_VERIFIED","files":files,"manifest_path":str(m),"manifest_sha256":sha(m.read_bytes()),"entry_sha256":p["entry"]["sha256"],"new_scientific_calls":0}
with Path(p["receipt_path"]).open("x") as f:json.dump(answer,f,sort_keys=True,indent=2);f.write("\n")
print(json.dumps(answer,sort_keys=True))
