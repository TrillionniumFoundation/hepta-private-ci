import sys, os, stat, time, json, hashlib
raw_cfg=sys.stdin.buffer.read(151230)
if len(raw_cfg)!=151229 or hashlib.sha256(raw_cfg).hexdigest()!="57020d25405c834d0d59e08f0b0e888702f7ef48d3a4ba36552a97efc881537b":
    raise RuntimeError("full_materializer_configuration_identity")
CFG=json.loads(raw_cfg)
START = time.monotonic()
FD, CLEANUP, BEFORE, AFTER, WRITES, FINAL = {}, [], {}, {}, {}, {}
IO = {"read_bytes":0,"read_calls":0,"write_bytes":0,"write_calls":0}
FIRST = None
def need(ok, message):
    if not ok:
        raise RuntimeError(message)
def tick():
    need(time.monotonic()-START <= CFG["work_seconds"], "materialization_deadline")
def stamp(s):
    return [str(v) for v in (s.st_dev,s.st_ino,s.st_mode,s.st_uid,s.st_gid,
                            s.st_nlink,s.st_size,s.st_mtime_ns,s.st_ctime_ns)]
def pin(raw):
    return {"bytes":len(raw),"sha256":hashlib.sha256(raw).hexdigest()}
def own(key, fd):
    need(key not in FD,"duplicate_descriptor")
    FD[key]=fd
    return fd
def close(key):
    fd=FD.pop(key,None)
    if fd is not None:
        try:
            os.close(fd)
        except BaseException as e:
            CLEANUP.append({"key":key,"type":type(e).__name__,"message":str(e)})
def read_file(directory,name,wanted,expected_meta=None):
    tick()
    fd=own("member",os.open(name,os.O_RDONLY|os.O_NOFOLLOW,dir_fd=directory))
    try:
        s=os.fstat(fd);meta=stamp(s)
        need(stat.S_ISREG(s.st_mode) and s.st_nlink==1 and
             stat.S_IMODE(s.st_mode)==0o600 and s.st_size==wanted["bytes"],
             "regular_single_0600_member:"+name)
        need(expected_meta is None or meta==expected_meta,"previous_metadata:"+name)
        need(stamp(os.stat(name,dir_fd=directory,follow_symlinks=False))==meta,
             "initial_path_identity:"+name)
        chunks=[];count=0
        while count<wanted["bytes"]:
            tick();n=min(65536,wanted["bytes"]-count)
            need(IO["read_bytes"]+n<=CFG["read_cap"] and IO["read_calls"]<4096,
                 "materializer_read_budget")
            raw=os.read(fd,n)
            IO["read_calls"]+=1;IO["read_bytes"]+=len(raw)
            need(bool(raw),"short_member:"+name)
            chunks.append(raw);count+=len(raw)
        need(IO["read_bytes"]+1<=CFG["read_cap"] and IO["read_calls"]<4096,
             "materializer_eof_budget")
        extra=os.read(fd,1)
        IO["read_calls"]+=1;IO["read_bytes"]+=len(extra)
        need(not extra,"extra_member:"+name)
        raw=b"".join(chunks)
        need(pin(raw)==wanted,"full_member_pin:"+name)
        need(stamp(os.fstat(fd))==meta==
             stamp(os.stat(name,dir_fd=directory,follow_symlinks=False)),
             "stable_member:"+name)
        return raw,meta
    finally:
        close("member")
def write_new(directory,name,raw):
    tick()
    need(IO["write_bytes"]+len(raw)<=CFG["write_cap"],"write_budget")
    fd=own("new_member",os.open(name,os.O_WRONLY|os.O_CREAT|os.O_EXCL|
                               os.O_NOFOLLOW,0o600,dir_fd=directory))
    try:
        at=0;view=memoryview(raw)
        while at<len(view):
            tick();n=os.write(fd,view[at:])
            IO["write_calls"]+=1
            need(n>0 and IO["write_calls"]<=4096,"write_call_budget")
            IO["write_bytes"]+=n;at+=n
        os.fsync(fd)
    finally:
        close("new_member")
def main():
    need(__debug__ and sys.flags.isolated==sys.flags.no_site==
         sys.flags.dont_write_bytecode==1,"isolated_materializer")
    need(CFG["root"]=="/home/qian-qi/.cache/ndu-pen-anchor48-qualification-282018167c22-v1",
         "fixed_new_root")
    need(len(CFG["rows"])==13 and len({(r["directory"],r["name"]) for r in CFG["rows"]})==13,
         "exact13files")
    need(all(r["kind"]=="embedded" for r in CFG["rows"]),"thirteen_embedded_files_only")
    need(all(type(CFG[k]) is str and len(CFG[k])==40 and
             set(CFG[k])<=set("0123456789abcdef")
             for k in ("source_publication","approval_publication")),"normal_publication_ids")
    parent=os.path.dirname(CFG["root"]);leaf=os.path.basename(CFG["root"])
    need(os.path.realpath(parent)==parent,"canonical_parent")
    own("parent",os.open(parent,os.O_RDONLY|os.O_DIRECTORY|os.O_NOFOLLOW))
    need(os.path.realpath(CFG["root"])==CFG["root"],"canonical_existing_root")
    own("root",os.open(leaf,os.O_RDONLY|os.O_DIRECTORY|os.O_NOFOLLOW,dir_fd=FD["parent"]))
    initial_inventory=set(os.listdir(FD["root"]))
    need(not initial_inventory & {"parity_source_v2","parity_run_v2","AUTH_parity_v2.json",
                                   "MATERIALIZATION_PARITY_v2.json"},"create_only_parity_additions")
    expected={"parity_source_v2":set(),"root":{"AUTH_parity_v2.json"}}
    values={}
    copied=0
    for row in CFG["rows"]:
        directory,name=row["directory"],row["name"]
        need(directory in expected and type(name) is str and
             "/" not in name and "\\" not in name and name not in (".",".."),"flat_fixed_member")
        if directory=="root":
            need(name=="AUTH_parity_v2.json","only_authority_transport")
        key=directory+"/"+name
        if row["kind"]=="copy":
            need(directory=="parity_source_v2" and name in {
                "SOURCE_BUNDLE_01.json","SOURCE_BUNDLE_02.json",
                "SOURCE_BUNDLE_03.json","SOURCE_BUNDLE_04.json"},"four_fixed_copies")
            raw,meta=read_file(FD["old"],name,row["pin"],row["metadata"])
            BEFORE[name]={"pin":row["pin"],"metadata":meta,"complete":True}
            copied+=1
        else:
            need(row["kind"]=="embedded","embedded_or_copy_only")
            raw=row["content"].encode("utf-8")
            need(pin(raw)==row["pin"],"embedded_fixed_bytes")
        values[key]=raw
        expected[directory].add(name)
    need(copied==0 and len(expected["parity_source_v2"])==12 and
         len(expected["root"])==1,"exact_sources_and_copies")
    freeze=json.loads(values["parity_source_v2/SOURCE_FREEZE.json"])
    auth=json.loads(values["root/AUTH_parity_v2.json"])
    need(freeze["source_root"]==CFG["root"]+"/parity_source_v2" and
         set(freeze["files"])==expected["parity_source_v2"]-{"SOURCE_FREEZE.json"},"freeze_inventory")
    for name,p in freeze["files"].items():
        need(pin(values["parity_source_v2/"+name])==p,"full_frozen_source:"+name)
    need(auth["approved"] is True and
         auth["source_freeze"]==pin(values["parity_source_v2/SOURCE_FREEZE.json"]) and
         auth["source_root"]==CFG["root"]+"/parity_source_v2" and
         auth["output_root"]==CFG["root"]+"/parity_run_v2" and
         auth["source_publication"]==CFG["source_publication"],"exact_approved_authority")
    os.mkdir("parity_source_v2",0o700,dir_fd=FD["root"])
    own("parity_source_v2",os.open("parity_source_v2",os.O_RDONLY|os.O_DIRECTORY|
                                os.O_NOFOLLOW,dir_fd=FD["root"]))
    for row in CFG["rows"]:
        directory,name=row["directory"],row["name"];key=directory+"/"+name
        write_new(FD[directory],name,values[key])
        raw,meta=read_file(FD[directory],name,row["pin"])
        need(raw==values[key],"new_full_bytes")
        WRITES[key]={"pin":row["pin"],"metadata":meta,"complete":True}
    need(set(os.listdir(FD["parity_source_v2"]))==expected["parity_source_v2"],"exact_new_inventory")
    os.fsync(FD["parity_source_v2"])
    for row in CFG["rows"]:
        key=row["directory"]+"/"+row["name"]
        raw,meta=read_file(FD[row["directory"]],row["name"],row["pin"])
        FINAL[key]={"pin":row["pin"],"metadata":meta,"complete":True}
        need(FINAL[key]==WRITES[key],"new_final_full_identity")
        if row["kind"]=="copy":
            old,oldmeta=read_file(FD["old"],row["name"],row["pin"],row["metadata"])
            AFTER[row["name"]]={"pin":row["pin"],"metadata":oldmeta,"complete":True}
            need(old==raw and AFTER[row["name"]]==BEFORE[row["name"]],"readonly_parent_unchanged")
    need(set(os.listdir(FD["root"]))==initial_inventory|{"parity_source_v2","AUTH_parity_v2.json"},
         "only_fixed_parity_additions_before_candidate")
    os.fsync(FD["root"]);os.fsync(FD["parent"])
    for key in ("parity_source_v2","old","parent"):
        close(key)
    need(not CLEANUP,"materialization_close_error")
try:
    main()
except BaseException as e:
    FIRST={"type":type(e).__name__,"message":str(e)}
finally:
    for key in list(FD):
        if key!="root":
            close(key)
    if CLEANUP and FIRST is None:
        FIRST={"type":"RuntimeError","message":"materialization_cleanup_errors"}
result={"schema":"hepta.root.anchor48-parity-source-materialization.v1",
        "complete":FIRST is None and len(WRITES)==13 and FINAL==WRITES and len(BEFORE)==0 and AFTER==BEFORE,
        "source_root":CFG["root"]+"/parity_source_v2","source_freeze_sha256":CFG["source_freeze_sha256"],
        "source_publication":CFG["source_publication"],"approval_publication":CFG["approval_publication"],
        "old_source_before":BEFORE,"old_source_after":AFTER,"new_files":WRITES,"final_readback":FINAL,
        "first_error":FIRST,"cleanup_errors":list(CLEANUP),"IO_before_receipt":dict(IO),
        "old_source_writes":0,"candidate_imports":0,"model_calls":0,"Cargo_calls":0,"network_calls":0}
receipt_error=None
try:
    need("root" in FD,"retained_new_root_descriptor")
    raw=(json.dumps(result,sort_keys=True,separators=(",",":"))+"\n").encode()
    need(len(raw)<=32768,"bounded_receipt")
    write_new(FD["root"],"MATERIALIZATION_PARITY_v2.json",raw)
    os.fsync(FD["root"])
except BaseException as e:
    receipt_error={"type":type(e).__name__,"message":str(e)}
finally:
    for key in list(FD):
        close(key)
ok=result["complete"] and not CLEANUP and receipt_error is None
print(json.dumps({"complete":ok,"receipt":CFG["root"]+"/MATERIALIZATION_PARITY_v2.json",
                  "first_error":FIRST,"receipt_error":receipt_error,"cleanup_errors":CLEANUP},
                 sort_keys=True,separators=(",",":")),flush=True)
sys.exit(0 if ok else 1)
