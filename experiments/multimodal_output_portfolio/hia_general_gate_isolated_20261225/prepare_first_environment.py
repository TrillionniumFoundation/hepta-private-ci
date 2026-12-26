"""Candidate byte staging and metadata only: no Hepta, SMT or native execution."""
import argparse,hashlib,json,os,resource,subprocess,sys,traceback
from pathlib import Path
PACKET="31ac2e315faf5cfe6168f2d693457e3d72cb8f1f3a2612a9970bee4c9dab268d"
MANIFEST="616f394b4f432b99a995b1a213ae7208b6cb0d605024279ac2ddcf257ed15e81"
def pin(raw):return {"bytes":len(raw),"sha256":hashlib.sha256(raw).hexdigest()}
def write(path,raw):
    path.parent.mkdir(parents=True,exist_ok=True)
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
def save(path,obj):write(path,(json.dumps(obj,sort_keys=True,indent=2)+"\n").encode())
def main(a):
    for kind,lim in ((resource.RLIMIT_CPU,(35,35)),(resource.RLIMIT_AS,(1<<30,1<<30)),(resource.RLIMIT_FSIZE,(8<<20,8<<20)),(resource.RLIMIT_NOFILE,(128,128)),(resource.RLIMIT_CORE,(0,0))):resource.setrlimit(kind,lim)
    root=Path(a.output);root.mkdir(exist_ok=False)
    state={"metadata_only":True,"hepta_imports":0,"solver_checks":0,"native_calls":0,"automatic_retry":False,"source_commit":a.commit}
    try:
        raw=Path(a.packet).read_bytes()
        if pin(raw)["sha256"]!=PACKET:raise ValueError("packet")
        files=json.loads(raw)["files"]
        if not isinstance(files,dict) or len(files)!=22:raise ValueError("22 sources")
        src=root/"source";src.mkdir()
        for name,content in files.items():
            p=Path(name)
            if p.is_absolute() or ".." in p.parts:raise ValueError("source path")
            write(src/name,content.encode())
        manifest=(src/"SOURCE_MANIFEST.json").read_bytes()
        if pin(manifest)["sha256"]!=MANIFEST:raise ValueError("manifest")
        for name,want in json.loads(manifest)["files"].items():
            if pin((src/name).read_bytes())!=want:raise ValueError("member")
        write(root/"SOURCE_PACKET.original.json",raw)
        command=[sys.executable,"-I","-B",str(src/"capture_environment.py"),"--source-manifest",MANIFEST,"--output",str(root/"environment"),"--git","/usr/bin/git","--linker","/usr/bin/ld"]
        save(root/"INTENT.json",{"argv":command,"timeout_seconds":35,"source_commit":a.commit})
        try:
            r=subprocess.run(command,capture_output=True,timeout=35,check=False)
            write(root/"stdout.bin",r.stdout);write(root/"stderr.bin",r.stderr);state["returncode"]=r.returncode
        except subprocess.TimeoutExpired as e:
            write(root/"stdout.bin",e.stdout or b"");write(root/"stderr.bin",e.stderr or b"");raise
        if r.returncode:raise RuntimeError("metadata capture failed; no dependency installation or lock substitution")
        state["environment_lock"]=pin((root/"environment"/"ENVIRONMENT_LOCK.json").read_bytes());state["passed"]=True
    except BaseException as e:state.update(passed=False,error={"type":type(e).__name__,"message":str(e),"traceback":traceback.format_exc()})
    finally:
        save(root/"RESULT.json",state)
        save(root/"FILE_MANIFEST.json",{"files":{str(p.relative_to(root)):pin(p.read_bytes()) for p in sorted(root.rglob("*")) if p.is_file()}})
        print(json.dumps(state),flush=True)
    return 0 if state.get("passed") else 1
if __name__=="__main__":
    p=argparse.ArgumentParser()
    for key in ("packet","output","commit"):p.add_argument("--"+key,required=True)
    raise SystemExit(main(p.parse_args()))
