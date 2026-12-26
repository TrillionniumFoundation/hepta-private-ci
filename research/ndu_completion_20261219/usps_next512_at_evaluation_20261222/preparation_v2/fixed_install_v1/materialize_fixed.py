import base64, hashlib, json, os, stat, sys, time
BASE = "/home/qian-qi/.cache/ndu-usps-next512-at-evaluation-282018167c22-v1"
SOURCE = BASE + "/preparation_source_v2"
SPEC = json.loads("[{\"name\":\"bootstrap.py\",\"root\":\"source\",\"bytes\":3560,\"sha256\":\"246062992d310f8c30d344909de99c9d6244bca85f5e94c034d84d3f6e16227b\",\"read_only\":true},{\"name\":\"CURRENT_PROFILE_1.json\",\"root\":\"source\",\"bytes\":64682,\"sha256\":\"76838ac4a887583ed26d785d22e16ccd753a23a59ba40fd8c6b860de63116ee4\",\"read_only\":true},{\"name\":\"CURRENT_RUNTIME_ROOT_REVIEW.json\",\"root\":\"source\",\"bytes\":2670,\"sha256\":\"715fa746bef60930a323a44138293576b7f2dfbf27ec9b7f270750e11465a849\",\"read_only\":true},{\"name\":\"EPOCH_BINDINGS.json\",\"root\":\"source\",\"bytes\":1323,\"sha256\":\"6b9e6b432fe619e3af95884ee3887cc2335d6f2838b5608693d595c407044f89\",\"read_only\":true},{\"name\":\"EVALUATION_INPUTS.actual.json\",\"root\":\"source\",\"bytes\":2670,\"sha256\":\"91f31a2923062c2c1fb836d1dccea2cc18adc8fff5daf888b670f504135d4ca4\",\"read_only\":true},{\"name\":\"EXECUTION_PLAN.json\",\"root\":\"source\",\"bytes\":8771,\"sha256\":\"b7c078a9e2f33adf5c8e84a6dbc538b97fb0ef12d030742ce70562314c0795fc\",\"read_only\":false},{\"name\":\"next512_data.py\",\"root\":\"source\",\"bytes\":6109,\"sha256\":\"c6ba7b55021229691636e1af0ba5c26acd5d0866b82c23e03d90ddb44e4336fe\",\"read_only\":false},{\"name\":\"recovered_runtime.py\",\"root\":\"source\",\"bytes\":11678,\"sha256\":\"93abf140d802ba69e19d37690175f7b171811b0acb3b37582ec8f97004bf4ef6\",\"read_only\":false},{\"name\":\"rescore_arrays.py\",\"root\":\"source\",\"bytes\":7697,\"sha256\":\"571eaa2fb0031dbb345e66c9d36ef90c558278e0c4b6a5d2849bdd002108b16c\",\"read_only\":false},{\"name\":\"rescore_runtime.py\",\"root\":\"source\",\"bytes\":17066,\"sha256\":\"e93767e2bc6fcb14c643d76698f83561efe7fcdf04efae497fd61b1919e7baab\",\"read_only\":false},{\"name\":\"run_prepare_next512.py\",\"root\":\"source\",\"bytes\":19849,\"sha256\":\"66825059c9707bee66cd400114f2fb276f2bff32f0d9392901297bb28082d1a1\",\"read_only\":false},{\"name\":\"RUNTIME.json\",\"root\":\"source\",\"bytes\":9668,\"sha256\":\"dde3f6042758d77479a2da875f3380564de967b1cac6ee95e2e69c4d204c4dec\",\"read_only\":false},{\"name\":\"usps_next512_cases.py\",\"root\":\"source\",\"bytes\":5286,\"sha256\":\"1b908622395ade4ffe2518d162fde911af408b7f11956fa68a624be001a4aee0\",\"read_only\":false},{\"name\":\"usps_next512.py\",\"root\":\"source\",\"bytes\":8006,\"sha256\":\"aed93289c32687ad21c41ebe581a1713fe7f8eb7ba824262fc34386a822a6ad0\",\"read_only\":false},{\"name\":\"usps_train_inputs.py\",\"root\":\"source\",\"bytes\":6989,\"sha256\":\"ea9f01256a4055c3500fef579d04ce83fdcdcf64ffba929551b920aeae0eab67\",\"read_only\":false},{\"name\":\"SOURCE_FREEZE.json\",\"root\":\"source\",\"bytes\":2510,\"sha256\":\"0193622e42e50c09075a0db55b7a0036d45c1ceadf71f024fedeabed7a66a9a1\",\"read_only\":false},{\"name\":\"SOURCE_MANIFEST.json\",\"root\":\"source\",\"bytes\":3116,\"sha256\":\"7ebf122f10d64ec711a69458bf25b416cae5574e1aa34359f3efbd5e51291318\",\"read_only\":false},{\"name\":\"AUTH_prepare_next512_v2.json\",\"root\":\"base\",\"bytes\":2305,\"sha256\":\"4a13e1f32f891e7bfb28c0557efe77d2fd5a3749d7762b6ff41a8da739ec36be\",\"read_only\":false}]")
STDIN_CAP = 196608
READ_CAP = 1048576
WRITE_CAP = 262144
START = time.monotonic()
R = dict(schema="hepta.usps-next512.fixed-install.result.v1", passed=False,
    first_error=None, cleanup_errors=[], preflight=[], created=[], after=[],
    pending=None, model_calls=0, payload_execution=False,
    counters=dict(opens=0, stat_calls=0, read_calls=0, requested=0, returned=0,
        write_attempts=0, write_calls=0, written=0, file_fsync=0, directory_fsync=0))
C = R["counters"]
def need(ok, reason):
    if not ok:
        raise ValueError(reason)
def tick():
    need(time.monotonic()-START <= 100, "work_deadline")
def reserve(key, amount, limit):
    need(C[key]+amount <= limit, "budget:"+key)
    C[key] += amount
def openfd(name, flags, mode=0o600, dir_fd=None):
    tick(); reserve("opens", 1, 64)
    return os.open(name, flags|os.O_CLOEXEC, mode, dir_fd=dir_fd)
def st_fd(fd):
    reserve("stat_calls", 1, 256)
    return os.fstat(fd)
def st_name(fd, name):
    reserve("stat_calls", 1, 256)
    return os.stat(name, dir_fd=fd, follow_symlinks=False)
def stamp(s):
    return [s.st_dev,s.st_ino,s.st_mode,s.st_nlink,s.st_uid,s.st_gid,
        s.st_size,s.st_mtime_ns,s.st_ctime_ns]
def directory(path):
    fd = openfd("/", os.O_RDONLY|os.O_DIRECTORY|os.O_NOFOLLOW)
    try:
        for part in path.split("/")[1:]:
            need(part not in ("", ".", ".."), "fixed_directory_component")
            nxt = openfd(part, os.O_RDONLY|os.O_DIRECTORY|os.O_NOFOLLOW, dir_fd=fd)
            os.close(fd); fd = nxt
        return fd
    except BaseException:
        os.close(fd); raise
def read_fd(fd, parent, spec, expected=None):
    tick(); before=stamp(st_fd(fd))
    need(stat.S_ISREG(before[2]) and before[3]==1 and before[4]==os.getuid(),
        "ordinary_single_owned:"+spec["name"])
    need(before[6]==spec["bytes"], "size:"+spec["name"])
    need(stamp(st_name(parent,spec["name"]))==before, "name_fd_before")
    if expected is not None:
        need(before==expected, "same_epoch_before")
    reserve("read_calls",1,128); reserve("requested",spec["bytes"]+1,READ_CAP)
    raw=os.pread(fd,spec["bytes"]+1,0)
    C["returned"]+=len(raw)
    need(len(raw)==spec["bytes"] and hashlib.sha256(raw).hexdigest()==spec["sha256"],
        "full_pin:"+spec["name"])
    need(stamp(st_fd(fd))==before and stamp(st_name(parent,spec["name"]))==before,
        "stable_read:"+spec["name"])
    return dict(name=spec["name"], bytes=len(raw), sha256=spec["sha256"], stamp=before)
def read_file(parent,spec,expected=None):
    fd=openfd(spec["name"],os.O_RDONLY|os.O_NOFOLLOW,dir_fd=parent)
    try:
        return read_fd(fd,parent,spec,expected)
    finally:
        os.close(fd)
def unique_object(pairs):
    obj={}
    for k,v in pairs:
        need(k not in obj,"duplicate_json_key")
        obj[k]=v
    return obj
roots={}; observed={}
try:
    need(len(sys.argv)==2 and len(sys.argv[1])==64, "one_fixed_stdin_sha256")
    reserve("read_calls",1,128); reserve("requested",STDIN_CAP+1,READ_CAP)
    raw=sys.stdin.buffer.read(STDIN_CAP+1); C["returned"]+=len(raw)
    need(len(raw)<=STDIN_CAP and hashlib.sha256(raw).hexdigest()==sys.argv[1],
        "whole_fixed_stdin")
    R["stdin"]={"bytes":len(raw),"sha256":sys.argv[1]}
    bundle=json.loads(raw,object_pairs_hook=unique_object)
    need(type(bundle) is dict and set(bundle)=={"schema","files"} and
        bundle["schema"]=="hepta.usps-next512.fixed-install.stdin.v1",
        "fixed_bundle_schema")
    todo=[s for s in SPEC if not s["read_only"]]
    need(type(bundle["files"]) is list and len(bundle["files"])==len(todo)==13,
        "exact_thirteen_creates")
    data={}
    for spec,item in zip(todo,bundle["files"]):
        need(type(item) is dict and set(item)=={"relative","data_b64"} and
            item["relative"]==spec["name"] and type(item["data_b64"]) is str,
            "exact_order_and_members")
        value=base64.b64decode(item["data_b64"],validate=True)
        need(len(value)==spec["bytes"] and hashlib.sha256(value).hexdigest()==spec["sha256"],
            "payload_pin:"+spec["name"])
        data[spec["name"]]=value
    need(sum(map(len,data.values()))==109050<=WRITE_CAP, "total_fixed_payload")
    roots["base"]=directory(BASE)
    roots["source"]=openfd("preparation_source_v2",
        os.O_RDONLY|os.O_DIRECTORY|os.O_NOFOLLOW,dir_fd=roots["base"])
    root_identity={}
    for k,fd in roots.items():
        s=st_fd(fd); need(s.st_uid==os.getuid(), "owned_root:"+k)
        root_identity[k]=[s.st_dev,s.st_ino]
    # The four known files and the previously timed-out target must all exist
    # and match before the first creation. Absence or mismatch stops this H.
    for spec in SPEC:
        parent=roots[spec["root"]]
        if spec["read_only"]:
            row=read_file(parent,spec); observed[spec["name"]]=row["stamp"]
            R["preflight"].append(row)
        else:
            try:
                st_name(parent,spec["name"])
            except FileNotFoundError:
                pass
            else:
                raise ValueError("create_target_already_exists:"+spec["name"])
    need(len(R["preflight"])==5, "five_preserved_inputs")
    for spec in todo:
        tick(); parent=roots[spec["root"]]; value=data[spec["name"]]
        R["pending"]={"name":spec["name"],"phase":"create"}
        reserve("write_attempts",1,13)
        fd=openfd(spec["name"],os.O_RDWR|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,dir_fd=parent)
        row={"name":spec["name"],"created":True,"returned_bytes":0,"verified":False}
        R["created"].append(row)
        try:
            offset=0
            while offset<len(value):
                tick(); reserve("write_calls",1,64)
                need(C["written"]+len(value)-offset<=WRITE_CAP,"write_bytes")
                R["pending"]["phase"]="write"
                n=os.write(fd,value[offset:]); need(n>0,"nonzero_write")
                offset+=n; C["written"]+=n; row["returned_bytes"]=offset
            R["pending"]["phase"]="file_fsync"
            os.fsync(fd); C["file_fsync"]+=1
            checked=read_fd(fd,parent,spec)
            row.update(checked); row["verified"]=True
            observed[spec["name"]]=checked["stamp"]
            R["pending"]["phase"]="directory_fsync"
            os.fsync(parent); C["directory_fsync"]+=1
        finally:
            os.close(fd)
        R["pending"]=None
    for spec in SPEC:
        R["after"].append(read_file(roots[spec["root"]],spec,observed[spec["name"]]))
    check_base=directory(BASE)
    try:
        check_source=openfd("preparation_source_v2",
            os.O_RDONLY|os.O_DIRECTORY|os.O_NOFOLLOW,dir_fd=check_base)
        try:
            for k,fd in (("base",check_base),("source",check_source)):
                s=st_fd(fd); need([s.st_dev,s.st_ino]==root_identity[k],"root_identity:"+k)
        finally:
            os.close(check_source)
    finally:
        os.close(check_base)
    need(len(R["created"])==13 and len(R["after"])==18, "complete_fixed_install")
    need(C["written"]==109050 and C["file_fsync"]==C["directory_fsync"]==13,
        "complete_write_ledger")
    R["passed"]=True
except BaseException as error:
    R["first_error"]={"type":type(error).__name__,"message":str(error)[:512]}
finally:
    for k,fd in roots.items():
        try:
            os.close(fd)
        except BaseException as error:
            R["cleanup_errors"].append({"root":k,"type":type(error).__name__,
                "message":str(error)[:256]})
    if R["cleanup_errors"]:
        R["passed"]=False
R["wall_before_stdout_seconds"]=time.monotonic()-START
R["no_automatic_retry"]=True
R["no_cleanup_or_rollback"]=True
out=(json.dumps(R,sort_keys=True,separators=(",",":"))+"\n").encode()
need(len(out)<=65536, "bounded_stdout")
sys.stdout.buffer.write(out); sys.stdout.buffer.flush()
raise SystemExit(0 if R["passed"] else 1)
