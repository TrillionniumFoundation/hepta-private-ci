"""Relay already configured operator routes without sharing future labels with the actor."""
from hashlib import sha256
import json
from pathlib import Path
import re
import shlex
import signal
import subprocess
import sys
from time import monotonic_ns as now


def check(v):
    if not v:
        raise ValueError("relay failed")


def wire(v):
    return (json.dumps(v,sort_keys=True,separators=(",",":"),allow_nan=False)+"\n").encode("ascii")


def route(cfg,role):
    alias,folder=cfg["routes"]["AC" if role=="actor" else "B"]
    check(re.fullmatch("[A-Za-z0-9][A-Za-z0-9_-]{0,48}",alias))
    base=Path(folder)
    check(base.is_absolute() and ".." not in base.parts)
    work=base/"cellPlantCross18"/cfg["package"]
    binary=cfg["program"]
    check(cfg["variant"] in (0,1))
    lab=base/("template92Build/signedcheck" if cfg["variant"] else "blank41Check/signedcheck")
    check(cfg["ix"] in range(9))
    check(re.fullmatch("codex_hepta_agentd-[0-9a-f]{16}",binary))
    exe=str(lab/"deps"/binary)
    flags=["systemd-run","--user","--wait","--quiet","--collect","--pipe","--service-type=exec",
           "-p","CPUQuota=25%","-p","CPUQuotaPeriodSec=100ms","-p","MemoryMax=2G",
           "-p","MemorySwapMax=0","-p","TasksMax=256","--working-directory",str(work)]
    if role=="actor":
        flags+=["--setenv=TMPDIR=/dev/shm"]
        if cfg["images"]:
            flags+=["--setenv=HEPTA_PUBLISHED_TEST_BLANKS=1"]
        flags+=["--setenv=HEPTA_PUBLISHED_TEST_TICKS=1","--setenv=HEPTA_PUBLISHED_TEST_PAIR=1","--setenv=HEPTA_COGNITIVE_TEST_CODEX_EXE="+str(lab/"codex")]
    py=base/("scopeEnv19" if role=="actor" else "env")/"bin/python"
    flags+=["/usr/bin/taskset","--cpu-list","1",str(py),"-B","-S","reg72_peer.py",
            role,cfg["label"],str(cfg["ix"]),exe if role=="actor" else "none"]
    return ["/usr/bin/ssh","-T","-x","-a","-o","BatchMode=yes","-o","StrictHostKeyChecking=yes",
            "-o","ClearAllForwardings=yes","-o","ConnectTimeout=12",alias,shlex.join(flags)]


def receive(proc,tag):
    line=proc.stdout.readline(65537)
    check(0<len(line)<65537)
    row=json.loads(line)
    check(row[0]==tag and line==wire(row))
    return row


def send(p,v):
    data=wire(v)
    check(p.stdin.write(data)==len(data))
    p.stdin.flush()


def expire(*_):
    raise TimeoutError()


def run(cfg):
    ix=cfg["ix"]
    check(ix in range(9) and type(cfg["images"]) is bool and set(cfg["routes"])=={"AC","B"})
    check(cfg["routes"]["AC"][0]!=cfg["routes"]["B"][0])
    for k in ("label","package"):
        check(re.fullmatch("[A-Za-z0-9]{3,48}",cfg[k]))
    zero=now()
    rec=dict(variant=cfg["variant"],images=cfg["images"],label=cfg["label"],ix=ix,package=cfg["package"],program=cfg["program"],
             marks=[],status={},complete=False)
    tasks={}
    channel=sha256()
    signal.signal(signal.SIGALRM,expire)
    signal.alarm(225)
    try:
        for name in ("actor","scorer"):
            tasks[name]=subprocess.Popen(route(cfg,name),stdin=subprocess.PIPE,
                stdout=subprocess.PIPE,stderr=subprocess.PIPE)
        a,b=tasks["actor"],tasks["scorer"]
        for name,p in tasks.items():
            row=receive(p,"ready")
            check(row[1:3]==[name,ix])
            rec["status"][name]=dict(before=row[3:])
        start=now()
        rec["startup_ns"]=start-zero
        send(b,["start",ix])
        for src,dest,tag in [(b,a,"batch"),(a,b,"B"),(b,a,"B"),(a,b,"B2"),(b,a,"B2"),(a,b,"C"),(b,a,"C"),(a,b,"done")]:
            frame=receive(src,tag)
            channel.update(wire(frame))
            send(dest,frame)
            rec["marks"].append([tag,len(frame[1]),now()-start])
        for name,p in tasks.items():
            end=receive(p,"end")
            check(end[1:3]==[name,ix])
            rec["status"][name]["after"]=end[3]
        rec["elapsed_ns"]=now()-start
        for proc in tasks.values():
            proc.stdin.close()
            check(proc.wait(timeout=15)==0 and not proc.stdout.read(1))
        rec["complete"]=True
    except (ValueError,TimeoutError,OSError,subprocess.SubprocessError) as exc:
        rec["failure"]=type(exc).__name__
    finally:
        signal.alarm(0)
        rec["channel"]=channel.hexdigest()
        for name,proc in tasks.items():
            if not proc.stdin.closed:
                proc.stdin.close()
            try:
                code=proc.wait(timeout=25)
            except subprocess.TimeoutExpired:
                rec["complete"]=False
                continue
            raw=proc.stderr.read()
            rec.setdefault("streams",{})[name]=[code,len(raw),sha256(raw).hexdigest()]
        rec["total_ns"]=now()-zero
    return rec


if __name__=="__main__":
    value=run(json.load(sys.stdin))
    sys.stdout.buffer.write(wire(value))
    if not value["complete"]:
        raise SystemExit(1)
