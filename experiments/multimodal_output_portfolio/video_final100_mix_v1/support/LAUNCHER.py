"""One fresh fixed diagnostic child; no warmup or retry."""
import hashlib
import json
import os
from pathlib import Path
import platform
import resource
import signal
import stat
import sys
import time
import traceback
START=time.monotonic()
SPEC=None
RECORD={"schema":"ndu.video-final100-mixture.launcher.v1","complete":False,
 "first_error":None,"cleanup_errors":[],"scientific_entries":0,"candidate_module_imports":0,
 "runtime_before":{},"runtime_after":{}}
status=1

def error(exc,where,cleanup=False):
    row={"where":where,"type":type(exc).__name__,"message":None,"traceback":None}
    if cleanup or RECORD["first_error"] is not None:RECORD["cleanup_errors"].append(row)
    else:RECORD["first_error"]=row
    try:row.update(message=str(exc),traceback=traceback.format_exception(type(exc),exc,exc.__traceback__))
    except BaseException as secondary:
        RECORD["cleanup_errors"].append({"where":where+":format","type":type(secondary).__name__})

def whole(path,cap,expected=None):
    fd=None;primary=None
    try:
        fd=os.open(path,os.O_RDONLY|os.O_NOFOLLOW);before=os.fstat(fd)
        if not stat.S_ISREG(before.st_mode) or before.st_size>cap:
            raise ValueError("launcher bounded regular input")
        parts=[];left=before.st_size
        while left:
            part=os.read(fd,min(65536,left))
            if not part:raise EOFError("launcher short read")
            parts.append(part);left-=len(part)
        after=os.fstat(fd);raw=b"".join(parts)
        fields=("st_dev","st_ino","st_mode","st_size","st_mtime_ns","st_ctime_ns")
        if any(getattr(before,k)!=getattr(after,k) for k in fields):
            raise ValueError("launcher file changed")
        row={"path":str(path),"bytes":len(raw),"sha256":hashlib.sha256(raw).hexdigest(),
             "metadata":[str(getattr(after,k)) for k in fields]}
        if expected is not None and any(row[k]!=v for k,v in expected.items()):
            raise ValueError("launcher pin mismatch")
        return raw,row
    except BaseException as exc:primary=exc;raise
    finally:
        if fd is not None:
            try:os.close(fd)
            except BaseException as exc:
                error(exc,"launcher-input-close",primary is not None)
                if primary is None:raise

def alarm(*unused):
    raise TimeoutError("fixed single diagnostic 90-second deadline")

def save():
    raw=(json.dumps(RECORD,sort_keys=True,indent=2,allow_nan=False)+"\n").encode()
    if len(raw)>1048576:raise ValueError("launcher receipt cap")
    fd=None;primary=None
    try:
        fd=os.open(SPEC["profile_file"],os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,0o600)
        at=0
        while at<len(raw):
            n=os.write(fd,raw[at:])
            if n<=0:raise OSError("launcher short write")
            at+=n
        os.fsync(fd)
    except BaseException as exc:primary=exc;raise
    finally:
        if fd is not None:
            try:os.close(fd)
            except BaseException as exc:
                error(exc,"launcher-receipt-close",primary is not None)
                if primary is None:raise

try:
    raw,pin=whole(Path(sys.argv[1]),65536,{"sha256":sys.argv[2]});SPEC=json.loads(raw)
    RECORD.update(spec=pin,executable=sys.executable,python=sys.version,
                  isolated=sys.flags.isolated,dont_write_bytecode=sys.dont_write_bytecode)
    if (platform.python_version()!="3.12.3" or not sys.flags.isolated or not sys.dont_write_bytecode
        or sys.executable!=SPEC["python"] or SPEC["schema"]!="ndu.video-final100-mixture.stage-spec.v1"):
        raise ValueError("fixed child interpreter and spec")
    resource.setrlimit(resource.RLIMIT_AS,(2147483648,2147483648))
    resource.setrlimit(resource.RLIMIT_FSIZE,(4194304,4194304))
    offered=sorted(os.sched_getaffinity(0))
    if len(offered)<2:raise ValueError("two offered CPUs required")
    os.sched_setaffinity(0,set(offered[:2]));RECORD["affinity"]=sorted(os.sched_getaffinity(0))
    remain=SPEC["science_deadline_monotonic"]-time.monotonic()
    if not 0<remain<=90:raise TimeoutError("expired or unbounded scientific entry")
    signal.signal(signal.SIGALRM,alarm);signal.setitimer(signal.ITIMER_REAL,remain)
    root=Path(SPEC["root"])
    raw,freeze_pin=whole(root/"SOURCE_FREEZE.json",65536,SPEC["source_freeze_pin"])
    freeze=json.loads(raw)
    for row in freeze["files"]:
        whole(root/row["path"],1048576,{k:row[k] for k in ("bytes","sha256")})
    import torch
    import numpy
    if torch.__version__!="2.9.1+cpu" or numpy.__version__!="2.3.5":
        raise ValueError("fixed original numeric library versions")
    for name,path in (("torch",torch.__file__),("numpy",numpy.__file__)):
        unused,row=whole(Path(path),1048576);RECORD["runtime_before"][name]=row
    sys.path.insert(0,str(root/"source"));RECORD["candidate_module_imports"]=1
    from video_mix.run import run
    RECORD["scientific_entries"]=1;status=run(root,SPEC["science_deadline_monotonic"])
    if time.monotonic()>=SPEC["science_deadline_monotonic"]:
        raise TimeoutError("diagnostic exceeded science deadline")
    RECORD["complete"]=status==0
except BaseException as exc:error(exc,"launcher");status=1
finally:
    try:signal.setitimer(signal.ITIMER_REAL,0)
    except BaseException as exc:error(exc,"clear-alarm",True);status=1
    for name,before in RECORD["runtime_before"].items():
        try:
            unused,after=whole(Path(before["path"]),1048576);RECORD["runtime_after"][name]=after
            if before!=after:raise ValueError("runtime critical package changed")
        except BaseException as exc:error(exc,"runtime-after:"+name,True);status=1
    if RECORD["cleanup_errors"]:status=1
    RECORD["complete"]=RECORD["complete"] and status==0
    RECORD.update(returncode=status,wall_seconds=time.monotonic()-START)
    if SPEC is not None:
        try:save()
        except BaseException as exc:error(exc,"launcher-final-save",True);status=1
    if status:
        print(json.dumps({"launcher_complete":False,"first_error":RECORD["first_error"],
            "cleanup_errors":RECORD["cleanup_errors"],"scientific_entries":RECORD["scientific_entries"]},
            sort_keys=True,allow_nan=False),file=sys.stderr,flush=True)
raise SystemExit(status)
