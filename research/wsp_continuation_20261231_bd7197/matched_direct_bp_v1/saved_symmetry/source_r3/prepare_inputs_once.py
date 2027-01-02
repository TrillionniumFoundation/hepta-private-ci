"""Create-only private60 source/data staging; byte-only and no task import."""
import os,sys,time,signal,resource
START=time.monotonic()
TASK="wsp-bd719729-fixed-field-saved-symmetry-v1"
OUT="/home/qian-qi/HeptaRuntimeTasks/wsp-fixed-field-saved-symmetry-bd719729-v1"
ORIGINAL="/home/qian-qi/HeptaRuntimeTasks/wsp-primary12-original-stage-a-bd719729-v1.private.zip"
def need(v,c):
    if not v:raise ValueError(c)
def stop(s,f):os._exit(124 if s==signal.SIGALRM else 152)
def main():
    signal.signal(signal.SIGALRM,stop);signal.signal(signal.SIGXCPU,stop)
    signal.setitimer(signal.ITIMER_REAL,15)
    def lower(k,s,h):
        a,b=resource.getrlimit(k);h=h if b==resource.RLIM_INFINITY else min(b,h)
        s=s if a==resource.RLIM_INFINITY else min(a,s);resource.setrlimit(k,(min(s,h),h))
    lower(resource.RLIMIT_CPU,8,9);lower(resource.RLIMIT_AS,256<<20,256<<20)
    lower(resource.RLIMIT_FSIZE,4<<20,4<<20);lower(resource.RLIMIT_NOFILE,64,64)
    lower(resource.RLIMIT_CORE,0,0);os.sched_setaffinity(0,{min(os.sched_getaffinity(0))})
    if os.nice(0)<15:os.nice(15-os.nice(0))
    import ast,base64,hashlib,io,json,pathlib,stat,zipfile
    def digest(b):return {"bytes":len(b),"sha256":hashlib.sha256(b).hexdigest()}
    def wire(v):return (json.dumps(v,sort_keys=True,separators=(",",":"),allow_nan=False)+"\n").encode()
    def load(b):
        def pairs(xs):
            d={}
            for k,v in xs:need(k not in d,"DUPLICATE_KEY");d[k]=v
            return d
        def bad(v):raise ValueError("NONFINITE_JSON")
        return json.loads(b,object_pairs_hook=pairs,parse_constant=bad)
    def read(p,cap=4<<20):
        p=pathlib.Path(p);need(p.is_absolute() and ".." not in p.parts,"ABSOLUTE_INPUT")
        for x in (p,*p.parents):need(not x.is_symlink(),"NO_SYMLINK")
        fd=os.open(p,os.O_RDONLY|os.O_NOFOLLOW|os.O_NONBLOCK)
        try:
            a=os.fstat(fd);need(stat.S_ISREG(a.st_mode) and a.st_nlink==1 and 0<=a.st_size<=cap,"REGULAR_INPUT")
            chunks=[];n=a.st_size
            while n:
                b=os.read(fd,min(n,1<<20));need(bool(b),"COMPLETE_READ");chunks.append(b);n-=len(b)
            need(os.read(fd,1)==b"","NO_GROWTH");b=os.fstat(fd);c=p.lstat()
            keys=("st_dev","st_ino","st_mode","st_nlink","st_size","st_mtime_ns","st_ctime_ns")
            need(all(getattr(a,k)==getattr(b,k)==getattr(c,k) for k in keys),"STABLE_INPUT")
            return b"".join(chunks)
        finally:os.close(fd)
    def sync(p):
        f=os.open(p,os.O_RDONLY|os.O_DIRECTORY)
        try:os.fsync(f)
        finally:os.close(f)
    def create(p,b):
        need(len(b)<=4<<20,"FILE_CAP")
        f=os.open(p,os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,0o600)
        try:
            at=0
            while at<len(b):
                n=os.write(f,b[at:]);need(n>0,"WRITE_PROGRESS");at+=n
            os.fsync(f)
        finally:os.close(f)
        sync(p.parent);need(read(p)==b,"READBACK")
    text=sys.stdin.buffer.read((1<<20)+1);need(len(text)<=1<<20,"STDIN_CAP")
    request=load(text)
    need(request["schema"]=="hepta.fixed-field.saved-symmetry-materialization.v1"
         and request["execution_id"]==TASK,"REQUEST_ID")
    names=("run_once.py","SYMMETRY_MODULES.zip","PROTOCOL.json","SOURCE_FREEZE.json","SOURCE_REVIEW.json","ROOT_ADMISSION.json")
    need(set(request["files"])==set(names),"EXACT_PAYLOAD")
    data={}
    for n,row in request["files"].items():
        need(type(row) is dict and set(row)=={"base64","bytes","sha256"},"PAYLOAD_ROW")
        raw=base64.b64decode(row["base64"],validate=True)
        need(digest(raw)=={k:row[k] for k in ("bytes","sha256")},"PAYLOAD_SHA");data[n]=raw
    freeze=load(data["SOURCE_FREEZE.json"]);fsha=digest(data["SOURCE_FREEZE.json"])["sha256"]
    need(freeze["execution_id"]==TASK and freeze["schema"]=="hepta.fixed-field.saved-symmetry-source-freeze.v1","SOURCE_FREEZE")
    need(digest(read(pathlib.Path(__file__).resolve()))==freeze["prepare_source"],"MATERIALIZER_BYTES")
    need(digest(data["run_once.py"])==freeze["entry"] and len(data["run_once.py"])<=262144
         and digest(data["PROTOCOL.json"])==freeze["protocol"]
         and digest(data["SYMMETRY_MODULES.zip"])==freeze["module_archive"],"SOURCE_BINDINGS")
    review=load(data["SOURCE_REVIEW.json"]);admission=load(data["ROOT_ADMISSION.json"])
    need(review["schema"]=="hepta.fixed-field.saved-symmetry-source-review.v1"
         and review["review_pass"] is True and review["source_freeze_sha256"]==fsha
         and review["entry_source_sha256"]==freeze["entry"]["sha256"],"SOURCE_REVIEW")
    need(admission["schema"]=="hepta.fixed-field.saved-symmetry-admission.v1"
         and admission["execution_id"]==TASK and admission["scientific_execution_admitted"] is True
         and admission["source_freeze_sha256"]==fsha
         and admission["source_review_sha256"]==digest(data["SOURCE_REVIEW.json"])["sha256"]
         and admission["entry_source_sha256"]==freeze["entry"]["sha256"]
         and admission["normal_private60_hard_owner_bound"] is True,"ROOT_ADMISSION")
    compiled=0
    ast.parse(data["run_once.py"]);compile(data["run_once.py"],"run_once.py","exec");compiled+=1
    with zipfile.ZipFile(io.BytesIO(data["SYMMETRY_MODULES.zip"])) as z:
        need(not z.comment and len(z.infolist())==4,"FOUR_SOURCES");seen=set()
        for i in z.infolist():
            need(i.filename in freeze["modules"] and i.filename not in seen
                 and not i.is_dir() and not i.flag_bits&1
                 and stat.S_ISREG(i.external_attr>>16) and i.file_size<=64<<10,"SOURCE_MEMBER")
            raw=z.read(i);need(digest(raw)==freeze["modules"][i.filename],"SOURCE_MEMBER_SHA")
            ast.parse(raw);compile(raw,i.filename,"exec");compiled+=1;seen.add(i.filename)
    original=read(ORIGINAL)
    need(digest(original)==freeze["original_archive"]
         =={"bytes":748086,"sha256":"6c747e1ead028d99149c8f07c973f98a334c51864f9c63efcbbf62f9bc74935e"},"ORIGINAL_ARCHIVE")
    need(time.monotonic()-START<12,"METADATA_WORK_WINDOW")
    out=pathlib.Path(OUT)
    for p in (out,*out.parents):need(not p.is_symlink(),"OUTPUT_PARENT_NO_SYMLINK")
    need(out.parent.is_dir(),"EXISTING_TASK_PARENT")
    out.mkdir(mode=0o700,exist_ok=False);sync(out.parent)
    inputs=out/"private_inputs";inputs.mkdir(mode=0o700);sync(out)
    private={"TRAINING_STAGE_A.private.zip":original,**{n:data[n] for n in names if n!="run_once.py"}}
    for n,b in private.items():create(inputs/n,b)
    create(out/"run_once.py",data["run_once.py"])
    manifest={"schema":"hepta-private-input-manifest-v1","owning_task":TASK,
       "is_private":True,"license_name":"UserAuthorizedPrivateResearch",
       "total_bytes":sum(len(b) for b in private.values()),
       "files":[{"name":n,"path":str(inputs/n),**digest(b)} for n,b in private.items()]}
    need(len(private)==6 and manifest["total_bytes"]<=8<<20,"NORMAL_PRIVATE_LIMITS")
    create(out/"PRIVATE_INPUT_MANIFEST.json",wire(manifest))
    need(read(ORIGINAL)==original and all(read(inputs/n)==b for n,b in private.items()),"INPUTS_AFTER")
    result={"schema":"hepta.fixed-field.saved-symmetry-materialization-result.v1",
        "execution_id":TASK,"status":"SOURCE_AND_INPUT_BYTES_STAGED",
        "source_freeze_sha256":fsha,"normal_private_manifest":digest(wire(manifest)),
        "private_files":manifest["files"],"entry":freeze["entry"],"prepare_source":freeze["prepare_source"],
        "compile_only_calls":compiled,"task_imports":0,"target_calls":0,
        "private_original_ZIP_semantics_decoded":False,"normal_plan_execute_calls":0,
        "elapsed_before_result_write":time.monotonic()-START}
    create(out/"METADATA_RESULT.json",wire(result))
    need(time.monotonic()-START<14,"FINAL_METADATA_WINDOW")
    print(wire(result).decode(),end="",flush=True)
if __name__=="__main__":main()
