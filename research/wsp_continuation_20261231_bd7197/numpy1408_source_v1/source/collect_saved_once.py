"""Root-only byte custody after the unique job. Never imports task/numerical modules."""
import time
START=time.monotonic()
import argparse,hashlib,json,os,resource,signal,stat,sys,zipfile
from pathlib import Path
MIB=1<<20
KEY="wsp-bd719729-hcsn-kkt-fixed-consumer-once-v1"
CASE=Path("/home/qian-qi/HeptaRuntimeTasks/wsp-hcsn-kkt-fixed-consumer-bd719729-v1")
def need(x,m):
    if not x:raise RuntimeError(m)
def wire(v):return (json.dumps(v,sort_keys=True,separators=(",",":"),allow_nan=False)+"\n").encode()
def desc(p,cap):
    fd=os.open(p,os.O_RDONLY|os.O_NOFOLLOW)
    try:
        st=os.fstat(fd);need(stat.S_ISREG(st.st_mode) and 0<=st.st_size<=cap,"regular file bound")
        blocks=[];n=0;h=hashlib.sha256()
        while True:
            b=os.read(fd,min(MIB,cap+1-n))
            if not b:break
            n+=len(b);need(n<=cap,"read cap");blocks.append(b);h.update(b)
        after=os.fstat(fd)
        need((st.st_dev,st.st_ino,st.st_size,st.st_mtime_ns,st.st_ctime_ns)==
             (after.st_dev,after.st_ino,after.st_size,after.st_mtime_ns,after.st_ctime_ns) and n==st.st_size,"stable bytes")
        return b"".join(blocks),dict(bytes=n,sha256=h.hexdigest())
    finally:os.close(fd)
def fsdir(p):
    fd=os.open(p,os.O_RDONLY|os.O_DIRECTORY)
    try:os.fsync(fd)
    finally:os.close(fd)
def create(p,b):
    need(len(b)<=4*MIB,"file cap")
    fd=os.open(p,os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,0o600)
    try:
        view=memoryview(b)
        while view:
            n=os.write(fd,view);need(n>0,"write progress");view=view[n:]
        os.fsync(fd)
    finally:os.close(fd)
    fsdir(p.parent)
def main():
    ap=argparse.ArgumentParser();ap.add_argument("--external-observation",required=True)
    ap.add_argument("--external-sha256",required=True);ap.add_argument("--external-exit-code",type=int,required=True)
    a=ap.parse_args()
    def stop(*unused):raise TimeoutError("custody alarm or CPU trigger")
    signal.signal(signal.SIGALRM,stop);signal.signal(signal.SIGXCPU,stop)
    signal.setitimer(signal.ITIMER_REAL,max(.001,START+30-time.monotonic()))
    resource.setrlimit(resource.RLIMIT_CPU,(15,17));resource.setrlimit(resource.RLIMIT_AS,(256*MIB,256*MIB))
    resource.setrlimit(resource.RLIMIT_FSIZE,(4*MIB,4*MIB));resource.setrlimit(resource.RLIMIT_CORE,(0,0))
    os.sched_setaffinity(0,{min(os.sched_getaffinity(0))})
    out=CASE.with_name(CASE.name+".delivery_once")
    need(CASE.resolve(strict=True)==CASE and not out.exists(),"one new delivery namespace")
    raw,ed=desc(Path(a.external_observation),MIB)
    need(ed["sha256"]==a.external_sha256,"Root bound external original/projection identity")
    # Do not infer external success from internal intended_exit, or from a missing field.
    out.mkdir(mode=0o700);fsdir(out.parent)
    members={};count=total=0
    try:
        for p in sorted(CASE.rglob("*")):
            need(not p.is_symlink(),"no symlink")
            if p.is_dir():continue
            need(p.is_file(),"regular member")
            rel=p.relative_to(CASE).as_posix()
            b,d=desc(p,4*MIB);count+=1;total+=len(b)
            need(count<=512 and total<=20*MIB,"complete namespace bounds")
            members["task/"+rel]=(b,d)
        need("task/package/actual_once" not in members and any(n.startswith("task/package/actual_once/") for n in members),"actual prefix exists")
        members["external/ROOT_EXTERNAL_OBSERVATION.json"]=(raw,ed)
        manifest=dict(schema="hepta.hcsn-kkt-consumer.complete-custody.v1",execution_id=KEY,
            task_files=count,task_bytes=total,external_exit_code_supplied_by_root=a.external_exit_code,
            external_observation=ed,files=[dict(path=n,**d) for n,(b,d) in sorted(members.items())],
            scientific_calls=0,task_module_imports=0,JSON_record_semantics_decoded=False,
            raw_partial_prefix_preserved_on_failure=True,does_not_upgrade_failed_science=True)
        mb=wire(manifest);create(out/"CUSTODY_MANIFEST.json",mb)
        zp=out/"HCSN_KKT_FIXED_CONSUMER_COMPLETE.private.zip"
        with zipfile.ZipFile(zp,"x",zipfile.ZIP_DEFLATED,compresslevel=6) as z:
            for n,(b,d) in sorted(members.items()):
                i=zipfile.ZipInfo(n,(1980,1,1,0,0,0));i.create_system=3
                i.external_attr=(stat.S_IFREG|0o600)<<16;i.compress_type=zipfile.ZIP_DEFLATED;z.writestr(i,b)
            i=zipfile.ZipInfo("CUSTODY_MANIFEST.json",(1980,1,1,0,0,0));i.create_system=3
            i.external_attr=(stat.S_IFREG|0o600)<<16;i.compress_type=zipfile.ZIP_DEFLATED;z.writestr(i,mb)
        with zp.open("rb") as f:os.fsync(f.fileno())
        zb,zd=desc(zp,4*MIB)
        with zipfile.ZipFile(zp) as z:
            need(len(z.infolist())==len(members)+1 and z.testzip() is None,"full zip CRC")
            for n,(b,d) in members.items():need(z.read(n)==b,"full member byte readback")
        for n,(b,d) in members.items():
            if n.startswith("task/"):need(desc(CASE/n[5:],4*MIB)[1]==d,"task bytes unchanged through collection")
        receipt=dict(schema="hepta.hcsn-kkt-consumer.custody-receipt.v1",archive=zd,
            archive_members=len(members)+1,actual_external_exit_code=a.external_exit_code,
            scientific_calls=0,elapsed_before_receipt=time.monotonic()-START)
        create(out/"DELIVERY_RESULT.json",wire(receipt));fsdir(out)
        need(time.monotonic()<START+30,"custody final time")
        print(wire(receipt).decode(),flush=True);return 0
    except BaseException as e:
        try:create(out/"DELIVERY_FAILURE.json",wire(dict(error=repr(e),scientific_calls=0,
            partial_or_missing_zip_is_not_complete=True,original_task_directory_untouched=True)))
        except BaseException:pass
        raise
if __name__=="__main__":raise SystemExit(main())
