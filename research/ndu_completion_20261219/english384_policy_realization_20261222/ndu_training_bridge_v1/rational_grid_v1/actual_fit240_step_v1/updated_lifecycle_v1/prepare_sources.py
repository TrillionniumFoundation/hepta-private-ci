import hashlib,json,os,resource,sys
from pathlib import Path
resource.setrlimit(resource.RLIMIT_AS,(268435456,268435456))
resource.setrlimit(resource.RLIMIT_CPU,(10,10))
resource.setrlimit(resource.RLIMIT_FSIZE,(1048576,1048576))
os.umask(0o077)
ROOT=Path("/home/qian-qi/.cache/ndu-updated-actor-lifecycle-fit64-282018-v1")
raw=sys.stdin.buffer.read(262145)
def need(ok,code):
    if not ok: raise ValueError(code)
def pin(body):
    return {"bytes":len(body),"sha256":hashlib.sha256(body).hexdigest()}
need(len(raw)<=262144 and hashlib.sha256(raw).hexdigest()=="7b8c668cfd448a58c6835679e6f2c5190f763963fb49a6d1be4f8cd0593dcab1","fixed source bundle")
bundle=json.loads(raw)
need(bundle["schema"]=="hepta.updated-actor-lifecycle.fit64.sources.v1" and bundle["source_only"] is True,
     "source-only materialization")
files={}
for item in bundle["files"]:
    name=item["name"]
    need(type(name) is str and Path(name).name==name and name not in ("",".","..") and
         name not in files,"unique flat source name")
    body=item["content"].encode("utf-8")
    need(pin(body)=={"bytes":item["bytes"],"sha256":item["sha256"]} and len(body)<=1048576,
         "complete member source pin")
    if name.endswith(".py"): compile(body,str(ROOT/"source_v1"/name),"exec")
    files[name]=body
freeze=json.loads(files["SOURCE_FREEZE.json"])
need(freeze["root"]==str(ROOT) and
     {n:pin(body) for n,body in files.items() if n!="SOURCE_FREEZE.json"}==freeze["files"],
     "complete original freeze inventory")
need(ROOT.parent.resolve(strict=True)==ROOT.parent and not ROOT.exists() and not ROOT.is_symlink(),
     "fresh canonical source root")
ROOT.mkdir(mode=0o700)
source=ROOT/"source_v1";source.mkdir(mode=0o700)
observed={}
for name,body in files.items():
    path=source/name
    fd=os.open(path,os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,0o600)
    try:
        at=0
        while at<len(body):
            count=os.write(fd,body[at:])
            need(count>0,"positive write")
            at+=count
        os.fsync(fd)
    finally: os.close(fd)
    fd=os.open(path,os.O_RDONLY|os.O_NOFOLLOW)
    try:
        reread=b""
        while True:
            part=os.read(fd,65536)
            if not part: break
            reread+=part
            need(len(reread)<=1048576,"readback cap")
        need(reread==body,"full source readback")
        observed[name]=pin(reread)
    finally: os.close(fd)
for directory in (source,ROOT,ROOT.parent):
    fd=os.open(directory,os.O_RDONLY|os.O_DIRECTORY|os.O_NOFOLLOW)
    try: os.fsync(fd)
    finally: os.close(fd)
print(json.dumps({"schema":"hepta.updated-actor-lifecycle.fit64.materialization.v1",
    "complete":True,"root":str(ROOT),"files":observed,"science_executions":0,
    "input_data_reads":0,"provider_calls":0},sort_keys=True,separators=(",",":")),flush=True)
