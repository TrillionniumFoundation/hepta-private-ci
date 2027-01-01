"""Copy completed NDU task originals only; no target/SDK/SQL execution."""
import time
START=time.monotonic()
import hashlib,io,json,os,resource,signal,stat,sys,zipfile
from pathlib import Path
BASE=Path("/home/qian-qi/HeptaRuntimeTasks/wsp-ndu-u512-bound-bd719729-v1")
ROOTS={"source":BASE,"actual":Path(str(BASE)+".qualification_once")}
OUT=Path(str(BASE)+".complete_custody_v1_once")
READ_CAP=128<<20
TOTAL_CAP=32<<20
FILE_CAP=8<<20
ZIP_CAP=16<<20
READ_BYTES=0
READ_FILES=0
def need(ok,code):
    if not ok:raise ValueError(code)
def sha(b):return hashlib.sha256(b).hexdigest()
def wire(v):return (json.dumps(v,sort_keys=True,indent=2,allow_nan=False)+"\n").encode()
def due():need(time.monotonic()<START+30,"ORIGINAL_30S_DEADLINE")
def ident(s):return [s.st_dev,s.st_ino,s.st_size,s.st_mtime_ns,s.st_ctime_ns,s.st_mode,s.st_nlink]
def read(p,cap=FILE_CAP,expected=None):
    global READ_BYTES,READ_FILES
    due();p=Path(p);need(p.is_absolute() and p.resolve()==p,"CANONICAL_FILE")
    fd=os.open(p,os.O_RDONLY|os.O_NOFOLLOW)
    try:
        a=os.fstat(fd)
        need(stat.S_ISREG(a.st_mode) and a.st_nlink==1 and 0<=a.st_size<=cap,"REGULAR_BOUNDED_SINGLE_LINK")
        parts=[]
        while True:
            x=os.read(fd,1<<20)
            if not x:break
            READ_BYTES+=len(x);need(READ_BYTES<=READ_CAP,"READ_CAP")
            parts.append(x)
        b=b"".join(parts);z=os.fstat(fd);n=p.stat(follow_symlinks=False)
        need(ident(a)==ident(z)==ident(n) and len(b)==a.st_size,"STABLE_COMPLETE_FILE")
    finally:os.close(fd)
    d={"path":str(p),"bytes":len(b),"sha256":sha(b),"stat_identity":ident(a)}
    if expected is not None:need(d==expected,"EXACT_SECOND_ORIGINAL_READ")
    READ_FILES+=1
    return b,d
def create(p,b):
    due();need(len(b)<=ZIP_CAP and p.resolve()==p,"NEW_OUTPUT_CAP")
    fd=os.open(p,os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,0o600)
    try:
        with os.fdopen(fd,"wb",closefd=False) as f:
            need(f.write(b)==len(b),"FULL_WRITE");f.flush();os.fsync(f.fileno())
    finally:os.close(fd)
    fd=os.open(p.parent,os.O_RDONLY|os.O_DIRECTORY)
    try:os.fsync(fd)
    finally:os.close(fd)
def inventory(root):
    need(root.is_dir() and root.resolve()==root,"FIXED_ROOT")
    found=[]
    for current,dirs,names in os.walk(root,followlinks=False):
        due();dirs.sort()
        for name in dirs:need(not (Path(current)/name).is_symlink(),"NO_DIRECTORY_LINK")
        for name in sorted(names):
            p=Path(current)/name
            need(not p.is_symlink() and p.resolve()==p,"NO_FILE_LINK")
            found.append(p)
            need(len(found)<=2048,"FILE_COUNT_CAP")
    return found
def main():
    def stop(*_):raise TimeoutError("NDU custody original wall/CPU")
    signal.signal(signal.SIGALRM,stop);signal.signal(signal.SIGXCPU,stop)
    signal.setitimer(signal.ITIMER_REAL,max(.001,START+30-time.monotonic()))
    resource.setrlimit(resource.RLIMIT_CPU,(20,21))
    resource.setrlimit(resource.RLIMIT_AS,(256<<20,256<<20))
    resource.setrlimit(resource.RLIMIT_FSIZE,(ZIP_CAP,ZIP_CAP))
    resource.setrlimit(resource.RLIMIT_CORE,(0,0));os.umask(0o077)
    own=sys.stdin.buffer.read(32769)
    need(len(own)<=32768 and sha(own)==sys.argv[1],"EXACT_EXPORTER_SOURCE")
    need(not OUT.exists() and OUT.parent.resolve()==OUT.parent,"CREATE_ONLY_CUSTODY_NAMESPACE")
    trees={label:inventory(root) for label,root in ROOTS.items()}
    rows=[];bodies={};total=0
    for label,paths in trees.items():
        for p in paths:
            raw,d=read(p);name=label+"/"+p.relative_to(ROOTS[label]).as_posix()
            need(name not in bodies,"UNIQUE_MEMBER")
            total+=len(raw);need(total<=TOTAL_CAP,"ORIGINAL_TOTAL_CAP")
            rows.append({"member":name,**d});bodies[name]=raw
    need(len(rows)<=4096,"ALL_ORIGINAL_COUNT_CAP")
    for name,size,digest in (
        ("source/SOURCE_FREEZE.json",3905,"a12ee3da43320a65dd9ab8c17d24fde82bdb9c99f4c1e6b30472adb5c84cb407"),
        ("source/ROOT_TOOL_OBSERVATIONS.private.json",18428,"35a3ecbe09249337f4b6bceb08c14735b360d3fc53745ae7249cf7d43e9acb54"),
        ("actual/external/EXTERNAL_TERMINAL.private.json",1818,"993c576a4548fcf73092b4f62b4e723825023978ad8a87c79a28074724ae61f5"),
        ("actual/phase/RESULT.private.json",59942,"bb5ec39d586607615cd4b3d352e3cee8ab7a1a6cabb92a8a53c10fb99b1ab70a"),
        ("actual/phase/ndu_conditional_bound.actual.so",50976,"8dbcaa1e7c35c21767407b07b9f0c248ae96c3165acbea49a1149d21d4eaef39")):
        need(name in bodies and len(bodies[name])==size and sha(bodies[name])==digest,"ROOT_OBSERVED_ORIGINAL_IDENTITY")
    terminal=json.loads(bodies["actual/external/EXTERNAL_TERMINAL.private.json"])
    result=json.loads(bodies["actual/phase/RESULT.private.json"])
    need(terminal["status"]=="completed" and terminal["worker_exit_code"]==0 and terminal["deadline_pass"] is True,"COMPLETED_ORIGINAL_OWNER")
    need(result["status"]=="completed_fixed_arithmetic_qualification" and result["source_input_environment_postcheck"] is True and result["service_store_closed"] is True,"COMPLETED_ORIGINAL_SCIENCE")
    for row in rows:need(read(row["path"],expected={k:row[k] for k in ("path","bytes","sha256","stat_identity")})[0]==bodies[row["member"]],"ORIGINAL_BYTES_UNCHANGED")
    OUT.mkdir(mode=0o700)
    index=wire({"schema":"hepta.ndu-u512.completed-originals-index.v1","original_count":len(rows),"original_bytes":total,"files":rows,"external_runtime_key_bytes_not_copied":True,"post_science_root_tool_observations_are_additional_metadata":True})
    contract=wire({"schema":"hepta.ndu-u512.custody-contract.v1","source_roots":{k:str(v) for k,v in ROOTS.items()},"no_live_store_write_or_SQL_open":True,"no_model_or_reference_or_SDK_or_VM_or_native":True,"raw_native_output_buffer_custody_claimed":False,"private_launch_capabilities_present_do_not_publish":True,"success_wall_seconds":30,"CPU_soft_hard_seconds":[20,21],"AS_bytes":256<<20,"original_bytes_cap":TOTAL_CAP,"read_cap":READ_CAP,"archive_cap":ZIP_CAP,"retry":False})
    create(OUT/"CUSTODY_INDEX.private.json",index);create(OUT/"CUSTODY_CONTRACT.json",contract);create(OUT/"EXPORTER_SOURCE.py",own)
    extra={"CUSTODY_INDEX.private.json":index,"CUSTODY_CONTRACT.json":contract,"EXPORTER_SOURCE.py":own}
    allb={**bodies,**extra}
    memory=io.BytesIO()
    with zipfile.ZipFile(memory,"w",compression=zipfile.ZIP_DEFLATED,compresslevel=6,allowZip64=False) as z:
        for name,raw in sorted(allb.items()):
            due();zi=zipfile.ZipInfo(name,(2027,1,1,0,0,0));zi.create_system=3
            zi.external_attr=(stat.S_IFREG|0o600)<<16;zi.compress_type=zipfile.ZIP_DEFLATED
            z.writestr(zi,raw)
    blob=memory.getvalue();need(len(blob)<=ZIP_CAP,"ARCHIVE_CAP")
    archive=OUT/"NDU_U512_Actual_Complete.private.zip";create(archive,blob)
    saved,ad=read(archive,ZIP_CAP);need(saved==blob,"ARCHIVE_RAW_READBACK")
    with zipfile.ZipFile(io.BytesIO(saved)) as z:
        need(set(z.namelist())==set(allb) and len(z.infolist())==len(allb),"EXACT_ZIP_MEMBERS")
        for name,raw in allb.items():
            due();got=z.read(name);need(got==raw and sha(got)==sha(raw),"ALL_CRC_AND_SHA")
    for row in rows:need(ident(Path(row["path"]).stat(follow_symlinks=False))==row["stat_identity"],"FINAL_ORIGINAL_STAT")
    for label,paths in trees.items():need(inventory(ROOTS[label])==paths,"FINAL_TREE_SET")
    answer={"schema":"hepta.ndu-u512.completed-custody-result.v1","status":"completed_private_custody","archive":{k:ad[k] for k in ("path","bytes","sha256")},"original_count":len(rows),"original_bytes":total,"zip_members":len(allb),"all_originals_two_full_reads_equal":True,"all_originals_final_stat_equal":True,"all_ZIP_member_CRC_SHA_equal":True,"external_runtime_image_complete":False,"raw_native_output_buffers_preserved":False,"actual_ELF_preserved":True,"new_reference_SDK_VM_native_model_calls":0,"explicit_read_bytes":READ_BYTES,"explicit_read_files":READ_FILES,"elapsed_before_result_fsync_seconds":time.monotonic()-START,"CPU_prefix_seconds":resource.getrusage(resource.RUSAGE_SELF).ru_utime+resource.getrusage(resource.RUSAGE_SELF).ru_stime,"actual_provider_exit_still_required":True}
    create(OUT/"RESULT.private.json",wire(answer));due()
    print(json.dumps({"status":answer["status"],"archive":answer["archive"],"original_count":len(rows),"zip_members":len(allb)},sort_keys=True),flush=True)
    due();return 0
if __name__=="__main__":raise SystemExit(main())
