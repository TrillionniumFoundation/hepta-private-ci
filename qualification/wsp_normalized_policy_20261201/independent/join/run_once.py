import os,json,hashlib,time
from pathlib import Path
r=Path(__file__).parent;s=(r/"join_exact_rust.py").read_bytes();pb=(r/"PROTOCOL.json").read_bytes();p=json.loads(pb)
assert hashlib.sha256(s).hexdigest()==p["source_sha256"]
with (r/"RUN_INTENT.json").open("x") as f:json.dump({"protocol_sha256":hashlib.sha256(pb).hexdigest(),"source_sha256":p["source_sha256"],"created_unix":time.time(),"operation":"existing-result exact enclosure join","attempt":1,"automatic_rerun":False},f,sort_keys=True);f.write("\n");f.flush();os.fsync(f.fileno())
exec(compile(s,str(r/"join_exact_rust.py"),"exec"),{"__name__":"__main__","__file__":str(r/"join_exact_rust.py"),"_PROTOCOL_CAPTURED":pb})
