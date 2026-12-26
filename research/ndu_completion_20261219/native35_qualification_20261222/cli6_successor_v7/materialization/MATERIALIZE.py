import base64, hashlib, json, os, stat, sys, time
CFG = json.loads("{\"schema\":\"hepta.cli6-v7.materialization-config.v1\",\"base\":\"/home/qian-qi/.cache/ndu-native35-qualification-282018167c22-v1\",\"cache\":\"/home/qian-qi/.cache\",\"old_dir\":\"source_cli6_v6\",\"new_dirs\":{\"source\":\"source_cli6_v7\",\"authority\":\"transport_cli6_v7\"},\"absent_base\":\"cli6_v7\",\"absent_cache\":\"n35c6-282018167c22-v2\",\"read_only\":[{\"name\":\"native35_install.py\",\"bytes\":7647,\"sha256\":\"913870ea7c8fcd473e17f13c82e92554f676499d0a48e1d1e864c1777eb13b1e\"},{\"name\":\"native35_tests.py\",\"bytes\":20637,\"sha256\":\"ff6be5bb1d304f81621c6165d8c5bbc180f66722252964c81eb137a321d22803\"},{\"name\":\"native35_proc.py\",\"bytes\":10139,\"sha256\":\"8dae83824fa108e7151044d662dfba22ca81a49446760d08f40fcc69c6636f89\"},{\"name\":\"SOURCE_TARGET_MAP.json\",\"bytes\":1447,\"sha256\":\"ff0e764d1a356e7f45a7407bdf88d7cbe78250174c93528cee83ecd750ea5dcd\"},{\"name\":\"SOURCE_CANDIDATES.json\",\"bytes\":14180,\"sha256\":\"d372620a410f6c795a48e0046e796b4ad050b3aa34898a9eb8a589c5d06ebb2a\"},{\"name\":\"owned_command.py\",\"bytes\":11465,\"sha256\":\"ff34751cdaea344b186b7df44b94710aa2dbce6ac16ee36c59aa3b46b28cfb0d\"},{\"name\":\"SOURCE_FREEZE.json\",\"bytes\":7100,\"sha256\":\"41c01dcf0b3c0923f900070d3476a4a8e0af9766036adfd9a2919f005f2dd0bf\"}],\"create\":[{\"name\":\"run_native35.py\",\"root\":\"source\",\"bytes\":56324,\"sha256\":\"521d3904cad97895ff6a9616631835c4da28ca5daaad82eb9131ce8d8fc61cf2\"},{\"name\":\"native35_install.py\",\"root\":\"source\",\"bytes\":7647,\"sha256\":\"913870ea7c8fcd473e17f13c82e92554f676499d0a48e1d1e864c1777eb13b1e\"},{\"name\":\"native35_tests.py\",\"root\":\"source\",\"bytes\":20637,\"sha256\":\"ff6be5bb1d304f81621c6165d8c5bbc180f66722252964c81eb137a321d22803\"},{\"name\":\"native35_disk.py\",\"root\":\"source\",\"bytes\":22888,\"sha256\":\"30d5e754b7df68ed3f7e8e1adf640246ab41f9725327e50981824ad8c7c0b486\"},{\"name\":\"native35_proc.py\",\"root\":\"source\",\"bytes\":10139,\"sha256\":\"8dae83824fa108e7151044d662dfba22ca81a49446760d08f40fcc69c6636f89\"},{\"name\":\"SOURCE_TARGET_MAP.json\",\"root\":\"source\",\"bytes\":1447,\"sha256\":\"ff0e764d1a356e7f45a7407bdf88d7cbe78250174c93528cee83ecd750ea5dcd\"},{\"name\":\"SOURCE_CANDIDATES.json\",\"root\":\"source\",\"bytes\":14180,\"sha256\":\"d372620a410f6c795a48e0046e796b4ad050b3aa34898a9eb8a589c5d06ebb2a\"},{\"name\":\"TEST_PLAN.json\",\"root\":\"source\",\"bytes\":28565,\"sha256\":\"d0fc218e2079300200d21121052532f828b6816b757871a148fa8400cd5b3862\"},{\"name\":\"owned_command.py\",\"root\":\"source\",\"bytes\":11465,\"sha256\":\"ff34751cdaea344b186b7df44b94710aa2dbce6ac16ee36c59aa3b46b28cfb0d\"},{\"name\":\"native_cli6.py\",\"root\":\"source\",\"bytes\":13541,\"sha256\":\"85a66fa133ed28adc1276af25f0590ab98388996013ad40454988e1528391b2b\"},{\"name\":\"SOURCE_FREEZE.json\",\"root\":\"source\",\"bytes\":8016,\"sha256\":\"b08b1c7ac4cf07bf6e2f13aaec4d2e180f95736c2c4897fd731bade01af86972\"},{\"name\":\"AUTH.cli6.json\",\"root\":\"authority\",\"bytes\":4454,\"sha256\":\"6f03530d595b0705f9fe335517e7c672907449b81ed126c1d70c2070ff6b0633\"}]}")
START = time.monotonic()
R = dict(schema="hepta.cli6-v7.materialization-result.v1", passed=False,
    first_error=None, cleanup_errors=[], preserved_before=[], directories_created=[],
    created=[], created_after=[], preserved_after=[], pending=None, payload_execution=False,
    counters=dict(opens=0, stats=0, reads=0, requested=0, returned=0, mkdir_attempts=0,
        write_attempts=0, write_calls=0, written=0, file_fsync=0, directory_fsync=0))
C = R["counters"]
def need(ok, reason):
    if not ok:
        raise ValueError(reason)
def tick():
    need(time.monotonic()-START <= 100, "work_deadline")
def reserve(key, n, cap):
    need(C[key]+n <= cap, "budget:"+key)
    C[key] += n
def opened(name, flags, mode=0o600, parent=None):
    tick(); reserve("opens",1,96)
    return os.open(name,flags|os.O_CLOEXEC,mode,dir_fd=parent)
def fst(fd):
    reserve("stats",1,384)
    return os.fstat(fd)
def nst(parent,name):
    reserve("stats",1,384)
    return os.stat(name,dir_fd=parent,follow_symlinks=False)
def stamp(s):
    return [s.st_dev,s.st_ino,s.st_mode,s.st_nlink,s.st_uid,s.st_gid,
        s.st_size,s.st_mtime_ns,s.st_ctime_ns]
def directory(path):
    need(path.startswith("/") and not path.endswith("/"),"absolute_directory")
    fd=opened("/",os.O_RDONLY|os.O_DIRECTORY|os.O_NOFOLLOW)
    try:
        for part in path.split("/")[1:]:
            need(part not in ("",".",".."),"fixed_component")
            nxt=opened(part,os.O_RDONLY|os.O_DIRECTORY|os.O_NOFOLLOW,parent=fd)
            os.close(fd); fd=nxt
        return fd
    except BaseException:
        os.close(fd); raise
def absent(parent,name):
    try:
        nst(parent,name)
    except FileNotFoundError:
        return
    raise ValueError("must_be_absent:"+name)
def identity(fd):
    s=fst(fd)
    need(stat.S_ISDIR(s.st_mode) and s.st_uid==os.getuid()==1000,"owned_directory")
    return [s.st_dev,s.st_ino,s.st_mode,s.st_uid,s.st_gid]
def readfd(fd,parent,spec,previous=None):
    tick(); before=stamp(fst(fd))
    need(stat.S_ISREG(before[2]) and before[3]==1 and before[4]==os.getuid()==1000,
        "single_owned_regular:"+spec["name"])
    need(before[6]==spec["bytes"] and stamp(nst(parent,spec["name"]))==before,"name_fd_size")
    if previous is not None:
        need(before==previous,"same_file_epoch")
    reserve("reads",1,128); reserve("requested",spec["bytes"]+1,2*1024**2)
    raw=os.pread(fd,spec["bytes"]+1,0); C["returned"]+=len(raw)
    need(len(raw)==spec["bytes"] and hashlib.sha256(raw).hexdigest()==spec["sha256"],
        "full_pin:"+spec["name"])
    need(stamp(fst(fd))==before and stamp(nst(parent,spec["name"]))==before,"stable_full_read")
    return dict(name=spec["name"],bytes=len(raw),sha256=spec["sha256"],stamp=before)
def readfile(parent,spec,previous=None):
    fd=opened(spec["name"],os.O_RDONLY|os.O_NOFOLLOW,parent=parent)
    try:
        return readfd(fd,parent,spec,previous)
    finally:
        os.close(fd)
def syncdir(fd):
    os.fsync(fd); C["directory_fsync"]+=1
def unique(pairs):
    out={}
    for k,v in pairs:
        need(k not in out,"duplicate_json_key"); out[k]=v
    return out
roots={}; oldstamps={}; newstamps={}
try:
    need(len(sys.argv)==2 and len(sys.argv[1])==64,"one_stdin_sha256")
    reserve("reads",1,128); reserve("requested",524289,2*1024**2)
    raw=sys.stdin.buffer.read(524289); C["returned"]+=len(raw)
    need(len(raw)<=524288 and hashlib.sha256(raw).hexdigest()==sys.argv[1],"whole_stdin")
    R["stdin"]={"bytes":len(raw),"sha256":sys.argv[1]}
    bundle=json.loads(raw,object_pairs_hook=unique)
    need(type(bundle) is dict and set(bundle)=={"schema","files"} and
        bundle["schema"]=="hepta.cli6-v7.materialization-stdin.v1","bundle_schema")
    need(type(bundle["files"]) is list and len(bundle["files"])==len(CFG["create"])==12,
        "exact_twelve_payloads")
    data={}
    for spec,item in zip(CFG["create"],bundle["files"]):
        need(set(item)=={"name","root","base64"} and item["name"]==spec["name"] and
            item["root"]==spec["root"] and type(item["base64"]) is str,"fixed_order")
        value=base64.b64decode(item["base64"],validate=True)
        need(len(value)==spec["bytes"] and hashlib.sha256(value).hexdigest()==spec["sha256"],
            "payload_pin")
        data[(spec["root"],spec["name"])]=value
    need(sum(map(len,data.values()))==199303,"fixed_write_size")
    roots["base"]=directory(CFG["base"]); roots["cache"]=directory(CFG["cache"])
    roots["old"]=opened(CFG["old_dir"],os.O_RDONLY|os.O_DIRECTORY|os.O_NOFOLLOW,parent=roots["base"])
    root_ids={k:identity(fd) for k,fd in roots.items()}
    need(root_ids["base"][0]==root_ids["cache"][0]==root_ids["old"][0],"same_filesystem")
    for spec in CFG["read_only"]:
        row=readfile(roots["old"],spec); R["preserved_before"].append(row)
        oldstamps[spec["name"]]=row["stamp"]
    absent(roots["base"],CFG["absent_base"]); absent(roots["cache"],CFG["absent_cache"])
    for name in CFG["new_dirs"].values():
        absent(roots["base"],name)
    for label,name in CFG["new_dirs"].items():
        tick(); reserve("mkdir_attempts",1,2); R["pending"]={"phase":"mkdir","name":name}
        os.mkdir(name,0o700,dir_fd=roots["base"]); R["directories_created"].append(name)
        roots[label]=opened(name,os.O_RDONLY|os.O_DIRECTORY|os.O_NOFOLLOW,parent=roots["base"])
        root_ids[label]=identity(roots[label])
        need(stat.S_IMODE(root_ids[label][2])==0o700,"new_directory_0700")
        syncdir(roots["base"])
    for spec in CFG["create"]:
        tick(); parent=roots[spec["root"]]; value=data[(spec["root"],spec["name"])]
        R["pending"]={"phase":"create","name":spec["name"],"root":spec["root"]}
        reserve("write_attempts",1,12)
        fd=opened(spec["name"],os.O_RDWR|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,parent=parent)
        row={"name":spec["name"],"root":spec["root"],"created":True,"returned_bytes":0,"verified":False}
        R["created"].append(row)
        try:
            offset=0
            while offset<len(value):
                tick(); reserve("write_calls",1,64)
                need(C["written"]+len(value)-offset<=262144,"write_cap")
                R["pending"]["phase"]="write"
                n=os.write(fd,value[offset:]); need(n>0,"nonzero_write")
                offset+=n; C["written"]+=n; row["returned_bytes"]=offset
            R["pending"]["phase"]="fsync"
            os.fsync(fd); C["file_fsync"]+=1
            checked=readfd(fd,parent,spec); row.update(checked); row["verified"]=True
            newstamps[(spec["root"],spec["name"])]=checked["stamp"]; syncdir(parent)
        finally:
            os.close(fd)
        R["pending"]=None
    for spec in CFG["create"]:
        row=readfile(roots[spec["root"]],spec,newstamps[(spec["root"],spec["name"])])
        row["root"]=spec["root"]; R["created_after"].append(row)
    for spec in CFG["read_only"]:
        R["preserved_after"].append(readfile(roots["old"],spec,oldstamps[spec["name"]]))
    for label in CFG["new_dirs"]:
        names=os.listdir(roots[label])
        need(sorted(names)==sorted(s["name"] for s in CFG["create"] if s["root"]==label),
            "closed_new_directory_inventory")
    absent(roots["base"],CFG["absent_base"]); absent(roots["cache"],CFG["absent_cache"])
    for label,fd in roots.items():
        need(identity(fd)==root_ids[label],"held_root_identity")
    for label,path in (("base",CFG["base"]),("cache",CFG["cache"]),
                       ("old",CFG["base"]+"/"+CFG["old_dir"]),
                       *((label,CFG["base"]+"/"+name) for label,name in CFG["new_dirs"].items())):
        fd=directory(path)
        try:
            need(identity(fd)==root_ids[label],"same_path_root")
        finally:
            os.close(fd)
    need(len(R["created"])==len(R["created_after"])==12 and
        len(R["preserved_before"])==len(R["preserved_after"])==7 and
        C["written"]==199303 and C["file_fsync"]==12 and C["directory_fsync"]==14,
        "complete_fixed_materialization")
    R["passed"]=True
except BaseException as error:
    R["first_error"]={"type":type(error).__name__,"message":str(error)[:512]}
finally:
    for label,fd in roots.items():
        try:
            os.close(fd)
        except BaseException as error:
            R["cleanup_errors"].append({"root":label,"type":type(error).__name__,
                "message":str(error)[:256]})
    if R["cleanup_errors"]:
        R["passed"]=False
R["observed_wall_seconds"]=time.monotonic()-START
R["no_automatic_retry"]=True; R["no_rollback_or_cleanup"]=True
out=(json.dumps(R,sort_keys=True,separators=(",",":"))+"\n").encode()
need(len(out)<=65536,"stdout_cap")
sys.stdout.buffer.write(out); sys.stdout.buffer.flush()
raise SystemExit(0 if R["passed"] else 1)
