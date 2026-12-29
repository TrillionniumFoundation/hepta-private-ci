"""First frozen Recorder I/O qualification; original failures are retained."""
import argparse,hashlib,json,os,resource,subprocess,sys,time,traceback,zipfile
from pathlib import Path
PACKET="8c384169a623763f6cbcf45781039dc7184c7467890451cafe679ea3cd116fca"
MANIFEST="2e76b975e299a1c029f133e813a428561b388ae466798b6066b7be348c5f2c52"
PREFIX="experiments/multimodal_output_portfolio/robust_joint_law_margin_20261225/recorder_immutable_snapshot_v1/"
PYTHON="52e0a13e60a981d8c4b6478be2ba5176f69da07948a056bf49cf6f077e30cb41"
def pin(raw):return {"bytes":len(raw),"sha256":hashlib.sha256(raw).hexdigest()}
def write(path,raw):
    path=Path(path);path.parent.mkdir(parents=True,exist_ok=True)
    fd=os.open(path,os.O_WRONLY|os.O_CREAT|os.O_EXCL,0o600)
    try:
        pos=0
        while pos<len(raw):
            n=os.write(fd,memoryview(raw)[pos:])
            if not 0<n<=len(raw)-pos:raise OSError("write progress")
            pos+=n
        os.fsync(fd)
    finally:os.close(fd)
    if path.read_bytes()!=raw:raise OSError("readback")
def save(path,obj):write(path,(json.dumps(obj,sort_keys=True,indent=2,allow_nan=False)+"\n").encode())
def main(a):
    started=time.monotonic()
    for kind,limit in ((resource.RLIMIT_CPU,(25,25)),(resource.RLIMIT_AS,(512<<20,512<<20)),(resource.RLIMIT_FSIZE,(32<<20,32<<20)),(resource.RLIMIT_NOFILE,(64,64)),(resource.RLIMIT_CORE,(0,0))):resource.setrlimit(kind,limit)
    root=Path(a.output);root.mkdir(exist_ok=False)
    state={"status":"not_started","child_returncode":None,"automatic_retry":False,"new_model_calls":0,"diagnostic_calls":0,"published_commit":a.commit}
    errors=[];archive=None
    try:
        if len(a.commit)!=40 or any(c not in "0123456789abcdef" for c in a.commit):raise ValueError("commit")
        raw=Path(a.packet).read_bytes()
        if pin(raw)["sha256"]!=PACKET:raise ValueError("packet")
        if pin(Path(sys.executable).resolve().read_bytes())["sha256"]!=PYTHON:raise ValueError("Python identity")
        rows=json.loads(raw)["files"]
        if not isinstance(rows,list) or len(rows)!=8:raise ValueError("eight sources")
        src=root/"source";src.mkdir();seen=set()
        for row in rows:
            name=row["path"].removeprefix(PREFIX)
            if not row["path"].startswith(PREFIX) or not name or Path(name).name!=name or name in seen:raise ValueError("source path")
            seen.add(name);write(src/name,row["content"].encode())
        manifest=(src/"SOURCE_MANIFEST.json").read_bytes()
        if pin(manifest)["sha256"]!=MANIFEST:raise ValueError("manifest")
        for name,want in json.loads(manifest)["files"].items():
            if pin((src/name).read_bytes())!=want:raise ValueError("member")
        write(root/"SOURCE_PACKET.original.json",raw)
        command=[sys.executable,"-I","-S","-B",str(src/"qualify_recorder.py"),"--source-manifest",MANIFEST,"--published-commit",a.commit,"--output",str(root/"science")]
        save(root/"INTENT.json",{"argv":command,"timeout_seconds":20,"fixed_cases":10})
        try:
            r=subprocess.run(command,cwd=src,capture_output=True,timeout=20,check=False)
            write(root/"stdout.bin",r.stdout);write(root/"stderr.bin",r.stderr)
            state.update(status="exited",child_returncode=r.returncode)
        except subprocess.TimeoutExpired as e:
            write(root/"stdout.bin",e.stdout or b"");write(root/"stderr.bin",e.stderr or b"")
            state["status"]="timeout";raise
        if r.returncode:raise RuntimeError("first child failed")
        result=json.loads((root/"science"/"RESULT.json").read_bytes())
        if result.get("passed") is not True or result.get("fixed_cases")!=10 or result.get("diagnostic_calls")!=0:raise ValueError("result scope")
        state["qualified"]=True
    except BaseException as e:state["error"]={"type":type(e).__name__,"message":str(e),"traceback":traceback.format_exc()}
    finally:
        state["wall_seconds_before_packaging"]=time.monotonic()-started
        for phase,action in (("execution",lambda:save(root/"EXECUTION.json",state)),("manifest",lambda:save(root/"FILE_MANIFEST.json",{"files":{str(p.relative_to(root)):pin(p.read_bytes()) for p in sorted(root.rglob("*")) if p.is_file() and p!=root/"FILE_MANIFEST.json"}}))):
            try:action()
            except BaseException as e:errors.append({"phase":phase,"type":type(e).__name__,"message":str(e)})
        try:
            path=root.with_name(root.name+".original.zip");paths=[p for p in sorted(root.rglob("*")) if p.is_file()]
            if any(p.is_symlink() for p in paths):raise ValueError("symlink")
            with zipfile.ZipFile(path,"x",zipfile.ZIP_DEFLATED,compresslevel=6) as z:
                for p in paths:z.write(p,str(p.relative_to(root)))
            with zipfile.ZipFile(path) as z:
                if z.testzip() is not None or len(z.infolist())!=len(paths):raise ValueError("archive inventory")
                for p in paths:
                    if z.read(str(p.relative_to(root)))!=p.read_bytes():raise ValueError("archive member")
            archive={**pin(path.read_bytes()),"path":str(path),"members":len(paths)}
        except BaseException as e:errors.append({"phase":"archive","type":type(e).__name__,"message":str(e)})
        passed=state.get("qualified") is True and "error" not in state and not errors
        try:save(root.with_name(root.name+".receipt.json"),{"passed":passed,"state":state,"archive":archive,"errors":errors,"retry_count":0})
        except BaseException as e:
            errors.append({"phase":"receipt","type":type(e).__name__,"message":str(e)});passed=False
        print(json.dumps({"passed":passed,"archive":archive,"errors":errors}),flush=True)
    return 0 if passed else 1
if __name__=="__main__":
    p=argparse.ArgumentParser()
    for key in ("packet","output","commit"):p.add_argument("--"+key,required=True)
    raise SystemExit(main(p.parse_args()))
