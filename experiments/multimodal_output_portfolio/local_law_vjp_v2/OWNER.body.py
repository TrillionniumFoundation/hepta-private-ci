import hashlib,json,os,runpy,stat,sys,time,traceback
from pathlib import Path
ROOT=Path("/home/qian-qi/ndu-local-law-vjp-282018-v2")
LIMIT=262144
raw=sys.stdin.buffer.read(LIMIT+1)
if len(raw)>LIMIT: raise ValueError("payload byte cap")
payload=json.loads(raw)
if payload["root"]!=str(ROOT): raise ValueError("fixed owner root")
members=payload["members"]
if not 1<=len(members)<=20: raise ValueError("deployment member count")
if len({r["path"] for r in members})!=len(members): raise ValueError("duplicate path")
before=[];after=[];artifacts=[];primary=None;cleanup=[];code=1;attempts=0;owned=False
began=time.monotonic()
def identity(path):
    a=path.lstat()
    if not stat.S_ISREG(a.st_mode) or path.is_symlink(): raise ValueError("regular file required")
    if a.st_size>16777216: raise ValueError("file byte cap")
    data=path.read_bytes();b=path.lstat()
    keys=("st_dev","st_ino","st_mode","st_size","st_mtime_ns","st_ctime_ns")
    aa={k:getattr(a,k) for k in keys};bb={k:getattr(b,k) for k in keys}
    if aa!=bb: raise ValueError("file changed during identity read")
    return {"path":str(path.relative_to(ROOT)),"bytes":len(data),
            "sha256":hashlib.sha256(data).hexdigest(),"metadata":aa}
try:
    ROOT.mkdir(mode=0o700,parents=False,exist_ok=False)
    owned=True
    for member in members:
        relative=Path(member["path"])
        if relative.is_absolute() or ".." in relative.parts: raise ValueError("nonlocal deployment path")
        data=member["text"].encode("utf-8")
        if len(data)!=member["bytes"] or hashlib.sha256(data).hexdigest()!=member["sha256"]:
            raise ValueError("payload member identity")
        path=ROOT/relative;path.parent.mkdir(parents=True,exist_ok=True)
        with path.open("xb") as handle:
            handle.write(data);handle.flush();os.fsync(handle.fileno())
        path.chmod(0o444)
    for directory in sorted((ROOT/"source").rglob("*"),reverse=True):
        if directory.is_dir(): directory.chmod(0o555)
    (ROOT/"source").chmod(0o555)
    before=[identity(ROOT/r["path"]) for r in members]
    print(json.dumps({"phase":"deployment_complete","payload_sha256":hashlib.sha256(raw).hexdigest(),
                      "deployed":before,"launcher_attempts":0},sort_keys=True),flush=True)
    launch=ROOT/"source"/"launch.py"
    sys.argv=[str(launch),"--source-freeze",str(ROOT/"SOURCE_FREEZE.json"),
              "--source-freeze-sha256",payload["source_freeze_sha256"],
              "--output",str(ROOT/"output")]
    attempts=1
    runpy.run_path(str(launch),run_name="__main__")
    code=0
except SystemExit as error:
    code=error.code if type(error.code) is int else 1
except BaseException as error:
    primary={"type":type(error).__name__,"message":str(error),
             "traceback":traceback.format_exception(type(error),error,error.__traceback__)}
    code=1
finally:
    if owned:
        try:
            after=[identity(ROOT/r["path"]) for r in members if (ROOT/r["path"]).exists()]
            if before and after!=before: raise ValueError("deployed source changed")
            total=0
            for path in sorted(ROOT.rglob("*")):
                if path.is_file():
                    row=identity(path);total+=row["bytes"];artifacts.append(row)
                    if total>16777216 or len(artifacts)>32: raise ValueError("artifact aggregate cap")
        except BaseException as error:
            item={"type":type(error).__name__,"message":str(error),"where":"owner_after"}
            if primary is None and code==0: primary=item
            else: cleanup.append(item)
            code=1
    print(json.dumps({"phase":"owner_complete","exit_code":code,"launcher_attempts":attempts,
                      "first_error":primary,"cleanup_errors":cleanup,
                      "deployed_before":before,"deployed_after":after,"artifacts":artifacts,
                      "elapsed_seconds":time.monotonic()-began},sort_keys=True),flush=True)
raise SystemExit(code)
