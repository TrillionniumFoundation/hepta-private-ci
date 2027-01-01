#!/usr/bin/env python3
"""Create-only source materialization and hash metadata. No data/module execution."""
import time
START=time.monotonic()
import ast, hashlib, json, os, resource, signal, sys
from pathlib import Path
ROOT=Path("/home/qian-qi/HeptaRuntimeTasks/wsp-weightcode-scan-gold-audit-bd719729-v2")
def need(v,msg):
    if not v: raise RuntimeError(msg)
def due(): need(time.monotonic()-START<20,"20-second metadata deadline")
def alarm(sig,frame): raise TimeoutError("metadata deadline")
def sha(b): return hashlib.sha256(b).hexdigest()
def desc(p):
    b=p.read_bytes(); return {"path":str(p),"bytes":len(b),"sha256":sha(b)}
def check(d):
    x=desc(Path(d["path"]))
    need(x["bytes"]==d["bytes"] and x["sha256"]==d["sha256"],"identity: "+d["path"])
    return x
def create(p,b):
    fd=os.open(p,os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,0o600)
    try:
        with os.fdopen(fd,"wb",closefd=False) as f: f.write(b); f.flush(); os.fsync(fd)
    finally: os.close(fd)
    return desc(p)
signal.signal(signal.SIGALRM,alarm)
signal.setitimer(signal.ITIMER_REAL,max(.001,20-(time.monotonic()-START)))
resource.setrlimit(resource.RLIMIT_CPU,(15,16))
resource.setrlimit(resource.RLIMIT_AS,(256*1024*1024,256*1024*1024))
resource.setrlimit(resource.RLIMIT_CORE,(0,0))
raw=sys.stdin.buffer.read(1048577)
need(len(raw)<=1048576,"stdin at most1MiB")
payload=json.loads(raw)
need(payload["schema"]=="hepta.scan-gold-audit.materialization-payload.v1","payload schema")
files=payload["files"]
need("SOURCE_FREEZE.json" in files and "INPUT_BINDINGS.json" in files,"fixed files")
freeze_raw=files["SOURCE_FREEZE.json"].encode()
need(sha(freeze_raw)==payload["source_freeze_sha256"],"freeze hash")
freeze=json.loads(freeze_raw); binding=json.loads(files["INPUT_BINDINGS.json"])
need(freeze["schema"]=="hepta.scan-gold-audit.source-freeze.v1","freeze schema")
need(set(files)=={d["path"] for d in freeze["files"]}|{"SOURCE_FREEZE.json"},"exact source closure")
need(sys.version==binding["runtime"]["python_version"],"fixed Python full version")
need(str(Path(sys.executable))==binding["runtime"]["python_executable"],"fixed Python executable")
ast_files=[]
for d in freeze["files"]:
    rel=Path(d["path"])
    need(not rel.is_absolute() and ".." not in rel.parts and str(rel)==d["path"],"safe relative path")
    b=files[d["path"]].encode()
    need(len(b)==d["bytes"] and sha(b)==d["sha256"],"source payload identity")
    if d["path"].endswith(".py"):
        ast.parse(b,filename=d["path"]); ast_files.append(d["path"])
need(len(ast_files)==9,"nine Python AST files, zero exec/import")
due()
before=[check(d) for d in binding["files"]]
need(not ROOT.exists(),"create-only fresh namespace")
ROOT.mkdir(mode=0o700)
written=[]
for rel,text in files.items():
    due(); p=ROOT/rel; p.parent.mkdir(mode=0o700,parents=True,exist_ok=True)
    written.append(create(p,text.encode()))
for directory in sorted({ROOT,*(Path(d["path"]).parent for d in written)},key=str):
    fd=os.open(directory,os.O_RDONLY|os.O_DIRECTORY)
    try: os.fsync(fd)
    finally: os.close(fd)
need([check(d) for d in binding["files"]]==before,"original inputs unchanged")
due()
receipt={"schema":"hepta.scan-gold-audit.materialization.v1","status":"completed_metadata",
    "source_freeze_sha256":sha(freeze_raw),"files":written,"input_identities":before,
    "python":sys.version,"executable":sys.executable,"numpy_imports":0,"ast_files":ast_files,
    "data_reconstruction_calls":0,"prediction_arrays_decoded":0,"model_forward_calls":0,
    "training_steps":0,"RNG_builder_calls":0,"original_input_bytes_preserved":True,
    "elapsed_before_receipt_fsync_s":time.monotonic()-START}
b=(json.dumps(receipt,ensure_ascii=False,sort_keys=True,indent=2)+"\n").encode()
d=create(ROOT/"MATERIALIZATION.json",b)
fd=os.open(ROOT,os.O_RDONLY|os.O_DIRECTORY)
try: os.fsync(fd)
finally: os.close(fd)
due()
print(json.dumps({"receipt":d,"source_freeze_sha256":sha(freeze_raw),"elapsed_including_fsync_s":time.monotonic()-START}))
signal.setitimer(signal.ITIMER_REAL,0)
