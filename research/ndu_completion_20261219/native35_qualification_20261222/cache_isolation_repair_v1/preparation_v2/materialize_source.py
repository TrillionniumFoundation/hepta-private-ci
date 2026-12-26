import base64, hashlib, json, os, stat, sys, time
BASE = "/home/qian-qi/.cache/ndu-native35-qualification-282018167c22-v1"
NAME = "cache_isolation_repair_v1"
PINS = {"source_v1/isolate_cache.py":{"bytes":41727,"sha256":"4069b65a160b0f1dcdacf3af9304208aac503b18e956e545ad1efb8509ababf0"},"source_v1/PLAN.json":{"bytes":9681,"sha256":"048cd46c59e66f11178a559b7bbff6ee4d39bd3ea30ecfc18ed59ec67e57df91"},"source_v1/REPAIR_SCOPE.json":{"bytes":5118,"sha256":"d4de0574c74c1f72ca5d6b7d9ba8a9720242e800da1b805542289c9c81986ac5"},"source_v1/ROOT_REVIEW.json":{"bytes":1698,"sha256":"e1f12052954db36bd8d7f3549d32625cb34d3d042484309df7a16ce773e8da1f"},"source_v1/SOURCE_FREEZE.json":{"bytes":633,"sha256":"dcf11d123bea9d02a8f72069c6f47cf920821db09c2ed586bf823e694f1a6fe9"},"AUTH.json":{"bytes":2065,"sha256":"5e0f117676643cfea57ec9db912d0348d1e22ef90f3ed6bca6b9561ae152f76c"}}
START = time.monotonic()
FDS = set()
RECORD = dict(schema="hepta.root.cache-repair-source-materialization.v1",
    passed=False, files={}, created=[], first_error=None, cleanup_errors=[],
    file_write_calls=0, file_write_bytes=0, file_read_calls=0, file_read_bytes=0,
    source_execution=0, cache_mutations=0, model_calls=0)
def need(ok, why):
    if not ok:
        raise ValueError(why)
def tick():
    need(time.monotonic()-START < 40, "materialization_deadline")
def close(fd):
    FDS.remove(fd)
    os.close(fd)
def opendir(name, parent=None):
    tick()
    fd=os.open(name, os.O_RDONLY|os.O_DIRECTORY|os.O_NOFOLLOW|os.O_CLOEXEC,
               dir_fd=parent)
    FDS.add(fd)
    return fd
def stamp(st):
    return dict(device=st.st_dev,inode=st.st_ino,mode=st.st_mode,
        uid=st.st_uid,gid=st.st_gid,nlink=st.st_nlink,bytes=st.st_size,
        mtime_ns=st.st_mtime_ns,ctime_ns=st.st_ctime_ns)
def private_dir(fd):
    q=os.fstat(fd)
    need(stat.S_ISDIR(q.st_mode) and q.st_uid==q.st_gid==1000
         and stat.S_IMODE(q.st_mode)==0o700, "private_owned_directory")
def absent(parent, name):
    try:
        os.stat(name,dir_fd=parent,follow_symlinks=False)
    except FileNotFoundError:
        return
    raise ValueError("create_only:"+name)
try:
    need(os.geteuid()==os.getegid()==1000, "fixed_account")
    raw=sys.stdin.buffer.read(262145)
    need(len(raw)<=262144 and hashlib.sha256(raw).hexdigest()==sys.argv[1],
         "exact_bounded_input_bundle")
    bundle=json.loads(raw)
    need(set(bundle)=={"schema","files"} and
         bundle["schema"]=="hepta.root.cache-repair-source-bundle.v1" and
         set(bundle["files"])==set(PINS), "exact_six_source_inputs")
    payload={}
    for relative,expected in PINS.items():
        body=base64.b64decode(bundle["files"][relative],validate=True)
        need(dict(bytes=len(body),sha256=hashlib.sha256(body).hexdigest())==expected,
             "whole_input_pin:"+relative)
        payload[relative]=body
    need(sum(map(len,payload.values()))<131072, "bounded_source_bytes")
    os.umask(0o077)
    base=opendir("/")
    for part in BASE.split("/")[1:]:
        nxt=opendir(part,base)
        close(base)
        base=nxt
    q=os.fstat(base)
    RECORD["existing_base"]=stamp(q)
    need(stat.S_ISDIR(q.st_mode) and q.st_uid==q.st_gid==1000
         and stat.S_IMODE(q.st_mode)==0o770, "observed_existing_parent_mode")
    absent(base,NAME)
    os.mkdir(NAME,0o700,dir_fd=base)
    RECORD["created"].append(NAME)
    os.fsync(base)
    root=opendir(NAME,base)
    private_dir(root)
    os.mkdir("source_v1",0o700,dir_fd=root)
    RECORD["created"].append(NAME+"/source_v1")
    os.fsync(root)
    source=opendir("source_v1",root)
    private_dir(source)
    for relative,body in payload.items():
        tick()
        parent,name=(root,relative) if relative=="AUTH.json" else (source,relative.split("/")[1])
        fd=os.open(name,os.O_RDWR|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW|os.O_CLOEXEC,
                   0o600,dir_fd=parent)
        FDS.add(fd)
        RECORD["created"].append(NAME+"/"+relative)
        pos=0
        while pos<len(body):
            tick()
            need(RECORD["file_write_calls"]<64, "bounded_source_writes")
            RECORD["file_write_calls"]+=1
            n=os.write(fd,body[pos:pos+65536])
            need(n>0, "source_write_progress")
            pos+=n
            RECORD["file_write_bytes"]+=n
        os.fsync(fd)
        before=stamp(os.fstat(fd))
        need(stat.S_ISREG(before["mode"]) and stat.S_IMODE(before["mode"])==0o600
             and before["uid"]==before["gid"]==1000 and before["nlink"]==1,
             "new_private_regular_source")
        got=bytearray()
        while len(got)<=len(body):
            tick()
            need(RECORD["file_read_calls"]<64, "bounded_source_reads")
            RECORD["file_read_calls"]+=1
            block=os.pread(fd,min(65536,len(body)+1-len(got)),len(got))
            RECORD["file_read_bytes"]+=len(block)
            if not block:
                break
            got.extend(block)
        after=stamp(os.fstat(fd))
        need(bytes(got)==body and after==before and
             stamp(os.stat(name,dir_fd=parent,follow_symlinks=False))==after,
             "complete_source_readback_and_named_identity")
        RECORD["files"][relative]=dict(pin=PINS[relative],before=before,after=after)
        close(fd)
        os.fsync(parent)
    need(set(os.listdir(source))=={x.split("/")[1] for x in PINS if x!="AUTH.json"}
         and set(os.listdir(root))=={"source_v1","AUTH.json"},
         "exact_new_directory_inventories")
    absent(root,"run_v1")
    absent(root,"temp_v1")
    for relative,row in RECORD["files"].items():
        parent,name=(root,relative) if relative=="AUTH.json" else (source,relative.split("/")[1])
        need(stamp(os.stat(name,dir_fd=parent,follow_symlinks=False))==row["after"],
             "final_named_source_identity")
    need(stamp(os.stat("source_v1",dir_fd=root,follow_symlinks=False))==stamp(os.fstat(source))
         and stamp(os.stat(NAME,dir_fd=base,follow_symlinks=False))==stamp(os.fstat(root)),
         "final_named_private_directories")
    close(source)
    close(root)
    close(base)
    RECORD["passed"]=True
except BaseException as error:
    RECORD["first_error"]=dict(type=type(error).__name__,message=str(error)[:1200])
finally:
    for fd in list(FDS):
        try:
            close(fd)
        except BaseException as error:
            RECORD["cleanup_errors"].append(dict(type=type(error).__name__,message=str(error)[:1200]))
    if RECORD["cleanup_errors"]:
        RECORD["passed"]=False
RECORD["elapsed_seconds"]=time.monotonic()-START
print(json.dumps(RECORD,sort_keys=True,separators=(",",":"),allow_nan=False),flush=True)
raise SystemExit(0 if RECORD["passed"] else 1)
