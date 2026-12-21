import os,sys,json,pathlib,hashlib,stat
os.umask(0o077)
raw=sys.stdin.buffer.read(1048577)
assert len(raw)<=1048576
spec=json.loads(raw)
root=pathlib.Path(spec["task_root"])
assert root.is_absolute() and root.parent.resolve()==root.parent and not root.exists()
def read(path,row):
 p=pathlib.Path(path);assert p.is_absolute() and p.resolve()==p
 s=p.lstat();assert stat.S_ISREG(s.st_mode) and s.st_nlink==1 and s.st_size==row["bytes"] and s.st_size<=16777216
 b=p.read_bytes();t=p.lstat()
 assert (t.st_dev,t.st_ino,t.st_size,t.st_mtime_ns,t.st_ctime_ns,t.st_nlink)==(s.st_dev,s.st_ino,s.st_size,s.st_mtime_ns,s.st_ctime_ns,s.st_nlink)
 assert len(b)==row["bytes"] and hashlib.sha256(b).hexdigest()==row["sha256"],str(p)
 return b
ready={}
for row in spec["files"]:
 p=pathlib.Path(row["path"]);assert p.is_relative_to(root) and p.parent in (root,root/"source",root/"inputs") and str(p) not in ready
 b=row["content"].encode("utf-8")
 assert len(b)==row["bytes"] and hashlib.sha256(b).hexdigest()==row["sha256"]
 ready[str(p)]=b
assert len(ready)==3 and len(spec["all_pins"])==145
for row in spec["all_pins"]:read(row["path"],row)
root.mkdir(mode=0o700);(root/"source").mkdir();(root/"inputs").mkdir()
for path,data in ready.items():
 with pathlib.Path(path).open("xb") as f:f.write(data)
for row in spec["files"]:read(row["path"],row)
assert not (root/"actual_one").exists()
print(json.dumps({"schema":"root-joint64-receiver-static-stage-v2","normal":True,"task_root":str(root),"new_files":[{k:v for k,v in row.items() if k!="content"} for row in spec["files"]],"existing_pins":len(spec["all_pins"]),"existing_pinned_bytes":sum(x["bytes"] for x in spec["all_pins"]),"source_imports":0,"model_execution":0,"receiver_execution":0},sort_keys=True))
