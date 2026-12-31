"""Fixed compile/native/reader stages with original logs and resource limits."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import resource
import signal
import stat
import subprocess
import sys
import time

def need(ok,msg):
    if ok is not True: raise ValueError(msg)

def pin(raw):
    return {"bytes":len(raw),"sha256":hashlib.sha256(raw).hexdigest()}

def token(s):
    return [s.st_dev,s.st_ino,s.st_size,s.st_mtime_ns,s.st_ctime_ns,
            s.st_mode,s.st_uid,s.st_gid,s.st_nlink]

def read(path,cap=16<<20):
    need(path.is_absolute() and path==path.resolve(),"canonical file")
    fd=os.open(path,os.O_RDONLY|os.O_NOFOLLOW|os.O_NONBLOCK)
    try:
        before=os.fstat(fd)
        need(stat.S_ISREG(before.st_mode) and before.st_nlink==1 and before.st_size<=cap,"bounded file")
        chunks=[];remaining=cap+1
        while remaining:
            block=os.read(fd,min(65536,remaining))
            if not block:break
            chunks.append(block);remaining-=len(block)
        raw=b"".join(chunks)
        need(len(raw)==before.st_size and token(before)==token(os.fstat(fd))==token(path.lstat()),
             "stable complete read")
        return raw,token(before)
    finally:os.close(fd)

def write(path,raw):
    with path.open("xb") as f:f.write(raw);f.flush();os.fsync(f.fileno())
    need(read(path)[0]==raw,"whole output readback")

def sources(source):
    raw,mt=read(source/"SOURCE_MANIFEST.json")
    m=json.loads(raw);result={}
    need(m["schema"]=="hepta-native-cash-gplus-source-v1","source schema")
    actual={p.relative_to(source).as_posix() for p in source.rglob("*") if p.is_file()}
    need(actual==set(m["files"])|{"SOURCE_MANIFEST.json"},"exact source namespace")
    for name,identity in m["files"].items():
        data,t=read(source/name)
        need(pin(data)==identity,"source pin "+name)
        result[name]={"pin":identity,"token":t}
    return {"manifest":pin(raw),"manifest_token":mt,"files":result}

def main():
    p=argparse.ArgumentParser()
    p.add_argument("--stage",choices=["compile","native","reader"],required=True)
    p.add_argument("--source",required=True);p.add_argument("--out",required=True)
    p.add_argument("--parent")
    a=p.parse_args();source=Path(a.source);out=Path(a.out)
    need(source.is_absolute() and source==source.resolve() and out.is_absolute()
         and out==out.resolve() and not out.exists() and source not in out.parents,
         "new isolated output")
    before=sources(source)
    parent=None;parent_observed={}
    if a.stage!="compile":
        need(a.parent is not None,"parent required")
        parent=Path(a.parent)
        raw,t=read(parent/"PROCESS.json")
        pr=json.loads(raw)
        need(pr["returncode"]==0 and pr["timed_out"] is False and pr["source"]==before,
             "complete same-source parent")
        parent_observed["PROCESS.json"]={"pin":pin(raw),"token":t}
    if a.stage=="compile":
        cmd=["/usr/bin/gcc","-std=c11","-D_POSIX_C_SOURCE=200809L","-O2",
             "-fno-fast-math","-ffp-contract=off","-frounding-math","-Wall","-Wextra",
             "-Werror",str(source/"cash_gplus_native.c"),"-lm","-o",str(out/"cash_gplus_native")]
        wall,cpu,memory=60,45,768<<20
    elif a.stage=="native":
        need(pr["stage"]=="compile","compile parent")
        binary=parent/"cash_gplus_native";raw,t=read(binary)
        need(pin(raw)==pr["binary"],"compiled executable identity")
        parent_observed["cash_gplus_native"]={"pin":pin(raw),"token":t}
        cmd=[str(binary),str(source/"INPUT.txt")]
        wall,cpu,memory=60,45,256<<20
    else:
        need(pr["stage"]=="native","native parent")
        raw,t=read(parent/"STDOUT.original")
        need(pin(raw)==pr["stdout"],"whole native original")
        parent_observed["STDOUT.original"]={"pin":pin(raw),"token":t}
        cmd=[sys.executable,"-E","-s","-S","-B",str(source/"read_native_saved.py"),
             "--input",str(source/"INPUT.txt"),"--cases",str(source/"CASES.json"),
             "--trace",str(parent/"STDOUT.original"),"--out",str(out/"saved_reader")]
        wall,cpu,memory=135,120,768<<20
    out.mkdir(mode=0o700,parents=True)
    def limits():
        resource.setrlimit(resource.RLIMIT_CPU,(cpu,cpu+5))
        resource.setrlimit(resource.RLIMIT_AS,(memory,memory))
        resource.setrlimit(resource.RLIMIT_FSIZE,(16<<20,16<<20))
        resource.setrlimit(resource.RLIMIT_NOFILE,(64,64))
        os.nice(15)
        if hasattr(os,"sched_getaffinity"):
            os.sched_setaffinity(0,{min(os.sched_getaffinity(0))})
    start=time.monotonic_ns();timed_out=False;signals=[]
    with (out/"STDOUT.original").open("xb") as so,(out/"STDERR.original").open("xb") as se:
        child=subprocess.Popen(cmd,stdin=subprocess.DEVNULL,stdout=so,stderr=se,cwd=str(source),
                               start_new_session=True,preexec_fn=limits)
        try:rc=child.wait(timeout=wall)
        except subprocess.TimeoutExpired:
            timed_out=True
            for sig,grace in ((signal.SIGTERM,5),(signal.SIGKILL,5)):
                try:os.killpg(child.pid,sig);signals.append(int(sig))
                except ProcessLookupError:pass
                try:rc=child.wait(timeout=grace);break
                except subprocess.TimeoutExpired:continue
            else:raise RuntimeError("unobserved child termination")
        so.flush();se.flush();os.fsync(so.fileno());os.fsync(se.fileno())
    elapsed=time.monotonic_ns()-start
    stdout=read(out/"STDOUT.original")[0];stderr=read(out/"STDERR.original")[0]
    after=sources(source);need(after==before,"unchanged full source")
    for name,identity in parent_observed.items():
        data,t=read(parent/name)
        need({"pin":pin(data),"token":t}==identity,"unchanged complete parent")
    record={"schema":"hepta-native-cash-fixed-stage-process-v1","stage":a.stage,
            "argv":cmd,"pid":child.pid,"returncode":rc,"timed_out":timed_out,
            "elapsed_ns":elapsed,"signals":signals,"source":before,"parent":parent_observed,
            "limits":{"wall_seconds":wall,"cpu_soft_seconds":cpu,"cpu_hard_seconds":cpu+5,
                      "address_bytes":memory,"file_bytes":16<<20,"nofile":64,"one_cpu":True},
            "stdout":pin(stdout),"stderr":pin(stderr)}
    if a.stage=="compile" and rc==0:record["binary"]=pin(read(out/"cash_gplus_native")[0])
    if a.stage=="reader" and rc==0:
        record["reader_result"]=pin(read(out/"saved_reader"/"RESULT.json")[0])
        record["reader_mutations"]=pin(read(out/"saved_reader"/"MUTATIONS.json")[0])
    write(out/"PROCESS.json",(json.dumps(record,sort_keys=True,indent=2)+"\n").encode())
    print(json.dumps({"stage":a.stage,"returncode":rc,"timed_out":timed_out,
                      "elapsed_ns":elapsed,"stdout":record["stdout"],"stderr":record["stderr"],
                      "process":pin(read(out/"PROCESS.json")[0])},sort_keys=True))
    sys.exit(0 if rc==0 and not timed_out else 1)
if __name__=="__main__":main()
