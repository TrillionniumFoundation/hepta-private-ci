import os,json,hashlib,time,sys
from pathlib import Path
root=Path(__file__).parent
sb=(root/"exact_normalized415.py").read_bytes()
pb=(root/"PROTOCOL.json").read_bytes()
p=json.loads(pb)
assert hashlib.sha256(sb).hexdigest()==p["source_sha256"]
assert hashlib.sha256((root/"source_law_lib.rs").read_bytes()).hexdigest()==p["source_law_sha256"]
intent={"experiment_id":p["experiment_id"],"source_sha256":p["source_sha256"],"protocol_sha256":hashlib.sha256(pb).hexdigest(),"wall_clock_unix":time.time(),"attempt":1,"automatic_rerun":False,"pid":os.getpid()}
with (root/"RUN_INTENT.json").open("x") as f:json.dump(intent,f,sort_keys=True);f.write("\n");f.flush();os.fsync(f.fileno())
fd=os.open(root,os.O_RDONLY);os.fsync(fd);os.close(fd)
g={"__name__":"__main__","__file__":str(root/"exact_normalized415.py"),"_PROTOCOL_CAPTURED":pb}
exec(compile(sb,str(root/"exact_normalized415.py"),"exec"),g)
