"""Official CPU600 bootstrap for one new joint experiment; no cloud API calls."""
import hashlib
import io
import json
import os
from pathlib import Path
import signal
import stat
import sys
# Official entry is not launched with -B; disable caches before project imports.
sys.dont_write_bytecode = True
import time
import zipfile

TASK="ndu-q4-joint-policy-parameter-29c21622-v3"


def need(ok,message):
    if ok is not True:raise ValueError(message)


def pin(raw):return {"bytes":len(raw),"sha256":hashlib.sha256(raw).hexdigest()}


def parse(raw):
    def pairs(items):
        result={}
        for k,v in items:
            need(k not in result,"Duplicate private JSON key");result[k]=v
        return result
    def reject(_):raise ValueError("Noninteger private metadata")
    return json.loads(raw,object_pairs_hook=pairs,parse_float=reject,parse_constant=reject)


def read(path,cap):
    need(path.is_absolute() and path==path.resolve(),"Canonical bootstrap input")
    fd=os.open(path,os.O_RDONLY|os.O_NONBLOCK|os.O_NOFOLLOW)
    try:
        s=os.fstat(fd)
        need(stat.S_ISREG(s.st_mode) and s.st_nlink==1 and s.st_uid==os.geteuid()
             and 0<=s.st_size<=cap,"Bounded private regular original")
        chunks=[];left=cap+1
        while left:
            b=os.read(fd,min(left,65536))
            if not b:break
            chunks.append(b);left-=len(b)
        raw=b"".join(chunks)
        tok=lambda x:(x.st_dev,x.st_ino,x.st_size,x.st_mtime_ns,x.st_ctime_ns,x.st_nlink)
        need(len(raw)==s.st_size and len(raw)<=cap and tok(s)==tok(os.fstat(fd))==tok(path.lstat()),"Whole bootstrap original EOF")
        return raw
    finally:os.close(fd)


def sync(path):
    fd=os.open(path,os.O_RDONLY|os.O_DIRECTORY|os.O_NOFOLLOW)
    try:os.fsync(fd)
    finally:os.close(fd)


def put(path,raw):
    need(len(raw)<=1<<20,"Bootstrap member file cap")
    fd=os.open(path,os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,0o600)
    try:
        view=memoryview(raw)
        while view:
            n=os.write(fd,view);need(n>0,"Full source extraction");view=view[n:]
        os.fsync(fd)
    finally:os.close(fd)
    sync(path.parent);need(read(path,1<<20)==raw,"Full bootstrap source readback")


def main():
    started=time.monotonic_ns();owner_module=None
    close_deadline=[started+590*10**9]
    close_signals={signal.SIGALRM,signal.SIGXCPU,signal.SIGXFSZ,signal.SIGTERM}
    def hard(_s,_f):
        try:
            if owner_module is not None:owner_module.kill_owned()
        finally:os._exit(124)
    def begin_close():
        old=signal.pthread_sigmask(signal.SIG_BLOCK,close_signals)
        try:
            now=time.monotonic_ns();remaining=signal.getitimer(signal.ITIMER_REAL)[0]
            # Preserve an earlier owner deadline; do not refresh a consumed close.
            timer_end=now+int(remaining*10**9) if remaining>0 else now
            close_deadline[0]=min(close_deadline[0],started+590*10**9,now+20*10**9,timer_end)
            for sig in close_signals:signal.signal(sig,hard)
            left=close_deadline[0]-time.monotonic_ns()
            if left<=0:hard(None,None)
            signal.setitimer(signal.ITIMER_REAL,left/10**9)
        finally:signal.pthread_sigmask(signal.SIG_SETMASK,old)
    for sig in close_signals:signal.signal(sig,hard)
    signal.setitimer(signal.ITIMER_REAL,590)
    work=Path.cwd();passed=False;result=None
    try:
        need(work.is_absolute() and work==work.resolve() and str(work).startswith("/content/"),"Official work root")
        private=Path(os.environ["HEPTA_PRIVATE_INPUT_ROOT"])
        need(private.is_absolute() and private==private.resolve() and private.parent==work.parent
             and {p.name for p in private.iterdir()}=={"CARRIER_SOURCE.zip","ROOT_PLAN.json"},"Exactly two private inputs")
        archive=read(private/"CARRIER_SOURCE.zip",3<<20)
        review=read(private/"ROOT_PLAN.json",65536);plan=parse(review)
        own=read(Path(__file__).absolute(),256<<10)
        need(plan["task"]==TASK and plan["runtime_kind"]=="colab_private_cpu600" and plan["approved"] is True
             and plan["provider"]=="colab" and plan["account"] == "qiqian"
             and plan["resource_profile"]=="private-ml-cpu600-as16g-art96m-v1"
             and plan["carrier_source_archive"]==pin(archive) and plan["entry"]==pin(own),"Preapproved new source and official account")
        with zipfile.ZipFile(io.BytesIO(archive)) as z:
            infos=z.infolist();need(0<len(infos)<=64 and len(set(z.namelist()))==len(infos)
                 and sum(x.file_size for x in infos)<=2<<20 and not z.comment,"Whole finite source ZIP")
            source={}
            for item in infos:
                n=item.filename
                need(not n.startswith("/") and "\\" not in n and len(n.encode())<=256 and len(n.split("/"))<=2
                     and all(x not in ("",".","..") for x in n.split("/")) and not item.is_dir()
                     and stat.S_ISREG(item.external_attr>>16) and item.compress_type==zipfile.ZIP_STORED
                     and not item.flag_bits&1 and not item.extra and item.file_size<=1<<20,"Ordinary complete source member")
                source[n]=z.read(item);need(len(source[n])==item.file_size,"Member EOF/CRC")
        mf=source["SOURCE_MANIFEST.json"]
        need(pin(mf)["sha256"]==plan["carrier_manifest_sha256"] and source["COLAB_ENTRY.py"]==own,"Actual entry and manifest")
        manifest=parse(mf)
        need(set(source)==set(manifest["files"])|{"SOURCE_MANIFEST.json"},"Full bootstrap source namespace")
        for n,p in manifest["files"].items():need(pin(source[n])==p,"Full frozen payload pin")
        root=work/"bootstrap_source";need(not root.exists(),"Create-only bootstrap source")
        root.mkdir(mode=0o700);sync(work)
        for n,body in sorted(source.items()):
            target=root/n
            if not target.parent.exists():target.parent.mkdir(mode=0o700);sync(root)
            put(target,body)
        os.environ["NDU_JOINT_VERIFIED_ENTRY"]=str(Path(__file__).absolute())
        sys.path.insert(0,str(root))
        import RUN_OWNER
        owner_module=RUN_OWNER
        owner=RUN_OWNER.main({"started_ns":started,"work":str(work),"source_sha":plan["carrier_manifest_sha256"],
              "source_zip":str(private/"CARRIER_SOURCE.zip"),"review":str(private/"ROOT_PLAN.json"),"review_sha":pin(review)["sha256"]})
        import jp_export
        result=jp_export.export(work,owner["out"],owner["passed"],owner["errors"],plan["carrier_manifest_sha256"])
        passed=result["passed"] is True and owner["exit_code"]==0
    except BaseException as error:
        begin_close()
        if owner_module is not None:owner_module.kill_owned()
        # A pre-admission failure never dispatches mathematics. Preserve only
        # truthful metadata/empty or already written archive-prefix artifacts.
        failure={"schema":"ndu.q4.joint-cloud-state.v1","task":TASK,"passed":False,
                 "error_type":type(error).__name__,"message":str(error),"root_actual_admission":None}
        for i in range(24):
            path=work/("JOINT.part%02d"%i)
            if not path.exists():put(path,b"")
        for n,value in (("JOINT.manifest.json",{"complete":False,"bootstrap_failure":failure}),
                        ("JOINT.STATE.json",failure)):
            path=work/n
            if not path.exists():put(path,(json.dumps(value,sort_keys=True,separators=(",",":"))+"\n").encode())
        print(type(error).__name__+": "+str(error),file=sys.stderr,flush=True)
    print(json.dumps({"schema":"ndu.q4.joint-cloud-exit.v1","task":TASK,"passed":passed,
                      "root_actual_admission":None},sort_keys=True),flush=True)
    return 0 if passed else 1


if __name__=="__main__":raise SystemExit(main())
