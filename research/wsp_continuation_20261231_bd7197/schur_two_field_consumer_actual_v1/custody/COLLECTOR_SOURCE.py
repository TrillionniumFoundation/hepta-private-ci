"""After-terminal byte custody. No task, numerical library or model imports."""
import argparse
import hashlib
import io
import json
import os
from pathlib import Path
import resource
import signal
import stat
import sys
import time
import zipfile

START=time.monotonic()
KEY="wsp-bd719729-schur-two-field-consumer-byte-custody-v1"
CASE=Path("/home/qian-qi/HeptaRuntimeTasks/wsp-schur-two-field-original-consumer-bd719729-v1")
OUT=Path(str(CASE)+".delivery_shards_v1_once")
MIB=1<<20
CREATED=False
def need(ok,message):
    if not ok:raise RuntimeError(message)
def stop(signum,frame):
    os._exit(124 if signum==signal.SIGALRM else 152)
def clock():
    need(time.monotonic()-START<50,"custody work bound")
def digest(raw):return dict(bytes=len(raw),sha256=hashlib.sha256(raw).hexdigest())
def wire(obj):return (json.dumps(obj,sort_keys=True,separators=(",",":"),allow_nan=False)+"\n").encode()
def syncdir(path):
    fd=os.open(path,os.O_RDONLY|os.O_DIRECTORY)
    try:os.fsync(fd)
    finally:os.close(fd)
def read(path,cap=4*MIB):
    clock();p=Path(path)
    need(p.is_absolute() and p.resolve(strict=True)==p,"canonical source")
    fd=os.open(p,os.O_RDONLY|os.O_NOFOLLOW)
    try:
        a=os.fstat(fd)
        need(stat.S_ISREG(a.st_mode) and 0<=a.st_size<=cap,"bounded regular source")
        chunks=[];size=0
        while True:
            b=os.read(fd,min(MIB,cap+1-size))
            if not b:break
            chunks.append(b);size+=len(b);need(size<=cap,"read cap")
        z=os.fstat(fd)
        fields=("st_dev","st_ino","st_size","st_mtime_ns","st_ctime_ns")
        need(tuple(getattr(a,k) for k in fields)==tuple(getattr(z,k) for k in fields)
             and size==a.st_size,"stable source bytes")
        return b"".join(chunks)
    finally:os.close(fd)
def create(path,raw,cap=4*MIB):
    need(type(raw) is bytes and len(raw)<=cap,"output cap")
    fd=os.open(path,os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,0o600)
    try:
        v=memoryview(raw)
        while v:
            n=os.write(fd,v);need(n>0,"full output write");v=v[n:]
        os.fsync(fd)
    finally:os.close(fd)
    syncdir(Path(path).parent)
    need(read(path,cap)==raw,"written byte readback")
def inventory():
    need(CASE.is_dir() and CASE.resolve()==CASE,"existing canonical case")
    paths=[]
    for parent,dirs,files in os.walk(CASE,followlinks=False):
        need(all(not (Path(parent)/d).is_symlink() for d in dirs),"no source symlink directories")
        for name in sorted(files):
            p=Path(parent)/name
            need(not p.is_symlink() and p.is_file(),"regular case leaf")
            paths.append(p);need(len(paths)<=512,"case file count")
    return sorted(paths)
def main():
    global CREATED
    parser=argparse.ArgumentParser()
    parser.add_argument("--external-observation",required=True)
    parser.add_argument("--external-observation-sha256",required=True)
    parser.add_argument("--self-sha256",required=True)
    args=parser.parse_args()
    signal.signal(signal.SIGALRM,stop);signal.signal(signal.SIGXCPU,stop)
    signal.setitimer(signal.ITIMER_REAL,max(.001,START+55-time.monotonic()))
    resource.setrlimit(resource.RLIMIT_CPU,(40,42))
    resource.setrlimit(resource.RLIMIT_AS,(256*MIB,256*MIB))
    resource.setrlimit(resource.RLIMIT_FSIZE,(4*MIB,4*MIB))
    resource.setrlimit(resource.RLIMIT_CORE,(0,0))
    os.sched_setaffinity(0,{min(os.sched_getaffinity(0))})
    if os.getpriority(os.PRIO_PROCESS,0)<15:
        os.nice(15-os.getpriority(os.PRIO_PROCESS,0))
    source=read(Path(__file__).resolve())
    need(digest(source)["sha256"]==args.self_sha256,"exact collector source")
    external=read(Path(args.external_observation),MIB)
    need(digest(external)["sha256"]==args.external_observation_sha256,"bound external observation bytes")
    # No interpretation of provider status or private numerical data here.
    paths=inventory();originals={};payloads={}
    for p in paths:
        raw=read(p);name="task/"+p.relative_to(CASE).as_posix()
        originals[name]=dict(path=str(p),**digest(raw));payloads[name]=raw
        need(sum(d["bytes"] for d in originals.values())<=20*MIB,"complete case bytes")
    payloads["external/ROOT_OBSERVATION.private.json"]=external
    originals["external/ROOT_OBSERVATION.private.json"]=dict(path=str(Path(args.external_observation)),**digest(external))
    need(not OUT.exists() and OUT.parent.resolve()==OUT.parent,"new custody namespace")
    OUT.mkdir(mode=0o700);CREATED=True;syncdir(OUT.parent)
    create(OUT/"COLLECTOR_SOURCE.py",source)
    create(OUT/"INTENT.private.json",wire(dict(schema="hepta.schur-two-field-consumer.byte-intent.v1",
        execution_id=KEY,case=str(CASE),scope="bytes and archive metadata only",
        task_imports=0,array_decodes=0,new_score_calls=0,original_files_never_written=True)))
    pieces=[]
    for original_no,(name,raw) in enumerate(sorted(payloads.items())):
        originals[name]["chunks"]=[]
        offsets=range(0,len(raw),256*1024) if raw else (0,)
        for chunk_no,offset in enumerate(offsets):
            data=raw[offset:offset+256*1024]
            pieces.append((name,offset,"f%04d/c%04d.bin"%(original_no,chunk_no),data))
    groups=[];group=[];group_bytes=0
    for item in pieces:
        if group and group_bytes+len(item[3])>1536*1024:
            groups.append(group);group=[];group_bytes=0
        group.append(item);group_bytes+=len(item[3])
    if group:groups.append(group)
    need(len(groups)<=16,"finite shard count")
    parts=[]
    for no,group in enumerate(groups):
        clock();name="SchurTwoField_PART_%02d.private.zip"%no
        buf=io.BytesIO()
        with zipfile.ZipFile(buf,"w",compression=zipfile.ZIP_DEFLATED,compresslevel=6) as z:
            for logical,offset,member,data in group:
                zi=zipfile.ZipInfo(member,(1980,1,1,0,0,0));zi.create_system=3
                zi.external_attr=(stat.S_IFREG|0o600)<<16;zi.compress_type=zipfile.ZIP_DEFLATED
                z.writestr(zi,data,compresslevel=6)
                originals[logical]["chunks"].append(dict(part=name,member=member,offset=offset,**digest(data)))
        raw=buf.getvalue();need(len(raw)<=2*MIB,"each shard at most2MiB")
        create(OUT/name,raw,2*MIB)
        with zipfile.ZipFile(io.BytesIO(read(OUT/name,2*MIB))) as z:
            need(z.testzip() is None,"shard CRC")
            need(z.namelist()==[x[2] for x in group],"exact fragment inventory")
            for logical,offset,member,data in group:
                need(z.read(member)==data,"fragment full readback")
        parts.append(dict(name=name,fragments=len(group),**digest(raw)))
    need(inventory()==paths,"case membership unchanged")
    for name,d in originals.items():
        need(digest(read(d["path"],MIB if name.startswith("external/") else 4*MIB))
             =={k:d[k] for k in ("bytes","sha256")},"original unchanged after packaging")
    # Independently reassemble from the retained shard bytes, not payloads.
    all_chunks=0
    for name,d in originals.items():
        h=hashlib.sha256();position=0
        for chunk in d["chunks"]:
            need(chunk["offset"]==position,"contiguous logical original")
            with zipfile.ZipFile(OUT/chunk["part"]) as z:data=z.read(chunk["member"])
            need(digest(data)=={k:chunk[k] for k in ("bytes","sha256")},"saved fragment identity")
            h.update(data);position+=len(data);all_chunks+=1
        need(dict(bytes=position,sha256=h.hexdigest())=={k:d[k] for k in ("bytes","sha256")},
             "saved complete original reconstruction")
    summary=dict(schema="hepta.schur-two-field-consumer.byte-custody-summary.v1",execution_id=KEY,
        original_files=len(originals),original_bytes=sum(d["bytes"] for d in originals.values()),
        originals=originals,parts=parts,fragment_count=all_chunks,
        all_original_bytes_packaged=True,all_original_source_files_unchanged_after=True,
        scientific_status_not_changed_by_custody=True,task_imports=0,array_decodes=0,
        new_score_calls=0,no_original_mutation=True)
    create(OUT/"CUSTODY_SUMMARY.private.json",wire(summary))
    result=dict(schema="hepta.schur-two-field-consumer.byte-custody-result.v1",execution_id=KEY,
        status="COMPLETE_BYTE_CUSTODY",original_files=len(originals),parts=parts,
        summary=digest(wire(summary)),new_science_calls=0,elapsed_before_result=time.monotonic()-START)
    create(OUT/"RESULT.private.json",wire(result))
    rows={p.name:digest(read(p)) for p in sorted(OUT.iterdir())}
    create(OUT/"OUTPUT_MANIFEST.private.json",wire(dict(files=rows,self_excluded=True)))
    final=list(OUT.iterdir())
    need(len(final)<=24 and sum(p.stat().st_size for p in final)<=24*MIB,"all final outputs cap")
    clock();syncdir(OUT)
    print(json.dumps(result,sort_keys=True),flush=True)
    return 0
try:
    rc=main()
except BaseException as exc:
    if CREATED:
        try:create(OUT/"FAILURE.private.json",wire(dict(status="FAILED_BYTE_CUSTODY",
            error=repr(exc),original_bytes_not_changed=True,new_science_calls=0)))
        except BaseException:pass
    raise
sys.exit(rc)

