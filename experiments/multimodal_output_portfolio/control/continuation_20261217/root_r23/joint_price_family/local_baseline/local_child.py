"""Local scientific child bootstrap; no cloud identity and no scientific edits."""
import hashlib,json,os,resource,runpy,stat,sys,time
from pathlib import Path
def need(ok,why):
    if not ok:raise ValueError(why)
def sha(raw):return hashlib.sha256(raw).hexdigest()
def stable(st):return(st.st_dev,st.st_ino,st.st_size,st.st_mtime_ns,st.st_ctime_ns,st.st_mode,st.st_uid,st.st_nlink)
def read(path,expected=None,cap=1048576,private=True):
    p=Path(path);need(p.is_absolute() and str(p.resolve(strict=True))==str(p),"canonical path")
    fd=os.open(p,os.O_RDONLY|os.O_NOFOLLOW|os.O_NONBLOCK)
    try:
        before=os.fstat(fd)
        need(stat.S_ISREG(before.st_mode) and before.st_nlink==1 and before.st_size<=cap,"bounded ordinary file")
        if private:need(before.st_uid==os.geteuid() and stat.S_IMODE(before.st_mode)==0o600,"owner0600")
        chunks=[];total=0
        while True:
            block=os.read(fd,min(262144,cap+1-total))
            if not block:break
            total+=len(block);need(total<=cap,"whole byte ceiling");chunks.append(block)
        raw=b"".join(chunks)
        need(total==before.st_size and stable(before)==stable(os.fstat(fd))==stable(p.lstat()),"whole stable read")
        if expected is not None:need(total==expected["bytes"] and sha(raw)==expected["sha256"],"whole expected identity")
        return raw
    finally:os.close(fd)
def unique(rows):
    out={}
    for key,value in rows:
        need(key not in out,"duplicate JSON key");out[key]=value
    return out
def parse(raw):return json.loads(raw,object_pairs_hook=unique,parse_constant=lambda _:(_ for _ in ()).throw(ValueError("nonfinite")))
def write(path,value):
    raw=(json.dumps(value,sort_keys=True,indent=2,allow_nan=False)+"\n").encode()
    need(len(raw)<=65536,"small local resource receipt")
    fd=os.open(path,os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,0o600)
    with os.fdopen(fd,"wb") as f:f.write(raw);f.flush();os.fsync(f.fileno())
    need(read(path,{"bytes":len(raw),"sha256":sha(raw)},65536)==raw,"whole resource readback")

def main():
    need(len(sys.argv)==2,"one internal caller argument")
    launch_path=os.environ["HEPTA_ROG_LAUNCH_CONTRACT"]
    launch_raw=read(launch_path,cap=65536);c=parse(launch_raw)
    need(c["schema"]=="hepta-j1-rog-child-launch-v1","local launch schema")
    work=Path(c["work"]);caller=Path(sys.argv[1])
    need(caller==Path(c["caller"]["path"]) and caller.is_absolute(),"fixed caller path")
    need(os.environ["HEPTA_PRIVATE_INPUT_ROOT"]==c["input_root"] and os.environ["HEPTA_PRIVATE_INPUT_ATTESTATION"]==str(work/"hepta-input-attestation.json"),"fixed reserved paths")
    read(work/"hepta-input-attestation.json",c["attestation"],65536)
    source=read(caller,c["caller"],65536)
    observed={k:list(resource.getrlimit(getattr(resource,"RLIMIT_"+k))) for k in ("CPU","AS","FSIZE","NOFILE","CORE")}
    affinity=sorted(os.sched_getaffinity(0));nice=os.getpriority(os.PRIO_PROCESS,0)
    python_path=str(Path(sys.executable).resolve(strict=True))
    executable=read(python_path,c["interpreter"],64*1024*1024,False)
    environment={k:os.environ.get(k) for k in c["thread_env"]}
    receipt={"schema":"hepta-rog-private-process-resource-v1","identity":c["identity"],
        "launch_contract_sha256":sha(launch_raw),"profile_requested":c["profile"],
        "limits_observed":observed,"affinity_cpus":affinity,"nice":nice,
        "pid":os.getpid(),"ppid":os.getppid(),"pgid":os.getpgid(0),
        "python":sys.version.split()[0],"python_executable_requested":sys.executable,
        "python_executable_resolved":python_path,"python_executable_sha256":sha(executable),
        "thread_environment":environment,"outer_cgroup_additional":c["outer_cgroup"],
        "cgroup_scope":"Inherited stricter H limits; RLIMIT is scientific-child per-process limits.",
        "wall_enforcement_owner":"local outer sole child group60seconds",
        "provider":"local_heptaruntime","host":"rog","cloud_session_claimed":False,
        "before_science_cpu_seconds":time.process_time()}
    write(work/"hepta-process-resources.json",receipt)
    need(observed=={k:c["profile"][k] for k in observed},"exact scientific child limits")
    need(affinity==c["affinity_cpus"] and nice>=15,"one fixed CPU and nice")
    need(all(v=="1" for v in environment.values()),"singlethread environment")
    need(os.getpid()==os.getpgid(0) and os.getppid()==c["outer_pid"],"sole new owned group leader")
    need(sys.version.split()[0]==c["runtime"]["python"] and python_path==c["interpreter"]["resolved"],"actual Python runtime")
    need(c["identity"]["code_sha256"]==sha(source),"unchanged science caller")
    sys.argv=[str(caller)]
    runpy.run_path(str(caller),run_name="__main__")
if __name__=="__main__":main()
