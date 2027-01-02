"""Create-only source materialization. AST/compile only; no saved data or target calls."""
import os,sys,time,signal,resource
def stop(_signum,_frame): os._exit(124)
signal.signal(signal.SIGALRM,stop);signal.signal(signal.SIGXCPU,stop)
signal.pthread_sigmask(signal.SIG_UNBLOCK,{signal.SIGALRM,signal.SIGXCPU})
signal.setitimer(signal.ITIMER_REAL,8)
resource.setrlimit(resource.RLIMIT_CPU,(5,6))
resource.setrlimit(resource.RLIMIT_AS,(256<<20,256<<20))
resource.setrlimit(resource.RLIMIT_FSIZE,(1<<20,1<<20))
import ast,base64,hashlib,json,stat
from pathlib import Path
START=time.monotonic()
root=Path("/home/qian-qi/HeptaRuntimeTasks/wsp-alter-saved-audit-bd719729-v1")
raw=sys.stdin.buffer.read(262145)
assert len(raw)<=262144 and len(sys.argv)==2 and hashlib.sha256(raw).hexdigest()==sys.argv[1]
payload=json.loads(raw)
assert payload["schema"]=="hepta.alter.saved-audit-stage-payload.v1" and payload["task_root"]==str(root)
assert len(payload["files"])==5
expected={"audit_saved_once.py","PROTOCOL.json","INPUT_BINDINGS.json","basis/COMPLETE_SAVED_INDEX.json","SOURCE_FREEZE.json"}
assert {x["path"] for x in payload["files"]}==expected
files={}
for item in payload["files"]:
 p=Path(item["path"]);assert not p.is_absolute() and ".." not in p.parts
 b=base64.b64decode(item["base64"],validate=True)
 assert len(b)==item["bytes"] and hashlib.sha256(b).hexdigest()==item["sha256"]
 files[item["path"]]=b
assert hashlib.sha256(files["SOURCE_FREEZE.json"]).hexdigest()==payload["source_freeze_sha256"]
freeze=json.loads(files["SOURCE_FREEZE.json"])
assert freeze["bound_file_count"]==len(freeze["files"])==4
assert {x["path"] for x in freeze["files"]}==expected-{"SOURCE_FREEZE.json"}
for item in freeze["files"]:
 b=files[item["path"]]
 assert len(b)==item["bytes"] and hashlib.sha256(b).hexdigest()==item["sha256"]
tree=ast.parse(files["audit_saved_once.py"],filename=str(root/"audit_saved_once.py"))
compile(tree,str(root/"audit_saved_once.py"),"exec")
root.mkdir(mode=0o700,exist_ok=False)
for name,b in files.items():
 p=root/name;p.parent.mkdir(parents=True,exist_ok=True)
 fd=os.open(p,os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,0o600)
 with os.fdopen(fd,"wb") as f:f.write(b);f.flush();os.fsync(f.fileno())
 assert p.read_bytes()==b and stat.S_ISREG(p.lstat().st_mode)
receipt={"schema":"hepta.alter.saved-audit-materialization.v1","payload_sha256":hashlib.sha256(raw).hexdigest(),"source_freeze_sha256":payload["source_freeze_sha256"],"files":[{k:x[k] for k in ("path","bytes","sha256")} for x in payload["files"]],"AST_parse":1,"compile_only":1,"saved_array_decodes":0,"target_imports":0,"target_calls":0,"audit_admission_created":False,"elapsed_before_final_fsync":time.monotonic()-START}
with (root/"MATERIALIZATION_RECEIPT.json").open("xb") as f:f.write((json.dumps(receipt,indent=2,sort_keys=True)+"\n").encode());f.flush();os.fsync(f.fileno())
fd=os.open(root,os.O_RDONLY|os.O_DIRECTORY);os.fsync(fd);os.close(fd)
print(json.dumps({"status":"SOURCE_MATERIALIZED_ONLY","source_freeze_sha256":payload["source_freeze_sha256"],"files":5,"target_calls":0}),flush=True)
