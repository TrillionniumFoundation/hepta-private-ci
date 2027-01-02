"""Create-only byte transport. Does not import target source or decode saved data."""
import time
START=time.monotonic()
import base64,hashlib,json,os,pathlib,re,resource,signal,stat,sys

CASE=pathlib.Path("/home/qian-qi/HeptaRuntimeTasks/wsp-train30-wrong-guard-margin-bd719729-v1")
PACKAGE=CASE/"package"
INPUT_DIR=CASE/"inputs"
TRANSPORT=CASE/"transport_once"
KEY="wsp-bd719729-train30-wrong-guard-margin-byte-stage-v1"
SCIENCE_KEY="wsp-bd719729-train30-wrong-guard-margin-counterfactual-v1"
STDIN_ID={"bytes":154902,"sha256":"d10d3f2248510e5ced4bd8b392f78e929897336a05f4027d64afddbf124a91d0"}
FREEZE_ID={"bytes":4439,"sha256":"bccbeff0fd8dd7ca8961890725bc4f17c6ebb5e519443790bd53e8f47d6b9968"}
SOURCE_COUNT=21
SOURCE_BYTES=113335
INPUTS={
 "domain": {
  "name": "DOMAIN.private.json",
  "path": "/home/qian-qi/HeptaRuntimeTasks/wsp-train30-decision-cells-bd719729-r2/package/actual_once/DOMAIN.private.json",
  "bytes": 771029,
  "sha256": "3b075bc9b6d7465d97627c7b191fadef89410ae53649c31b41890a38df74c22e"
 },
 "truth": {
  "name": "UNPROTECTED_TRUTH_ROWS.private.json",
  "path": "/home/qian-qi/HeptaRuntimeTasks/wsp-train30-decision-cells-bd719729-r2/package/actual_once/UNPROTECTED_TRUTH_ROWS.private.json",
  "bytes": 189963,
  "sha256": "d1a8c70a8602d5ca262b63b427494da912d712a6489dda40513ee9072948de66"
 },
 "check": {
  "name": "IDEAL.CHECK.private.json",
  "path": "/home/qian-qi/HeptaRuntimeTasks/wsp-train30-decision-cells-bd719729-r2/package/actual_once/IDEAL.CHECK.private.json",
  "bytes": 487837,
  "sha256": "edad7019c68a1220762173e4009a4e1a4f3ebdc1155da218c0c2152a1302d3b0"
 }
}
MIB=1<<20
class StopStage(BaseException):pass
def need(ok,code):
    if not ok:raise ValueError(code)
def stop(*args):raise StopStage("STAGING_WALL_OR_CPU_LIMIT")
def due():need(time.monotonic()-START<85,"STAGING_WORK_BOUND")
def identity(raw):return {"bytes":len(raw),"sha256":hashlib.sha256(raw).hexdigest()}
def wire(value):return (json.dumps(value,sort_keys=True,separators=(",",":"),ensure_ascii=False,allow_nan=False)+"\n").encode()
def pairs(items):
    out={}
    for k,v in items:
        need(k not in out,"DUPLICATE_JSON_KEY");out[k]=v
    return out
def loads(raw):
    return json.loads(raw,object_pairs_hook=pairs,parse_constant=lambda _:need(False,"NONFINITE_JSON"))
def dirsync(path):
    fd=os.open(path,os.O_RDONLY|os.O_DIRECTORY|os.O_NOFOLLOW)
    try:os.fsync(fd)
    finally:os.close(fd)
def read_regular(path,expected=None):
    path=pathlib.Path(path)
    need(path.is_absolute() and str(path.resolve(strict=True))==str(path),"CANONICAL_REGULAR_PATH")
    fd=os.open(path,os.O_RDONLY|os.O_NOFOLLOW|os.O_NONBLOCK|os.O_CLOEXEC)
    try:
        before=os.fstat(fd)
        need(stat.S_ISREG(before.st_mode) and before.st_nlink==1 and 0<=before.st_size<=MIB,"REGULAR_FILE_BOUND")
        pieces=[];size=0
        while True:
            due();part=os.read(fd,min(65536,MIB+1-size))
            if not part:break
            pieces.append(part);size+=len(part);need(size<=MIB,"FILE_BYTE_CAP")
        after=os.fstat(fd);last=path.lstat()
        stamp=lambda x:(x.st_dev,x.st_ino,x.st_size,x.st_mtime_ns,x.st_ctime_ns,x.st_mode,x.st_nlink)
        need(stamp(before)==stamp(after)==stamp(last) and size==before.st_size,"STABLE_COMPLETE_READ")
        raw=b"".join(pieces)
        need(expected is None or identity(raw)==expected,"EXPECTED_COMPLETE_FILE_IDENTITY")
        return raw
    finally:os.close(fd)
def create(path,raw):
    need(type(raw) is bytes and len(raw)<=MIB,"NEW_FILE_BOUND")
    fd=os.open(path,os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,0o600)
    try:
        view=memoryview(raw)
        while view:
            due();n=os.write(fd,view);need(n>0,"FULL_WRITE");view=view[n:]
        os.fsync(fd)
    finally:os.close(fd)
    need(read_regular(path,identity(raw))==raw,"NEW_FILE_READBACK")
    return identity(raw)
def exact_tree(root,names):
    seen=set()
    for path in root.rglob("*"):
        need(not path.is_symlink(),"NO_STAGE_SYMLINK")
        if path.is_dir():continue
        need(path.is_file(),"ONLY_REGULAR_STAGE_MEMBERS")
        seen.add(path.relative_to(root).as_posix())
    need(seen==set(names),"EXACT_COMPLETE_STAGE_TREE")
def main():
    os.umask(0o077)
    for sig in (signal.SIGALRM,signal.SIGXCPU,signal.SIGTERM):signal.signal(sig,stop)
    signal.setitimer(signal.ITIMER_REAL,max(.001,85-(time.monotonic()-START)))
    signal.pthread_sigmask(signal.SIG_UNBLOCK,{signal.SIGALRM,signal.SIGXCPU,signal.SIGTERM})
    resource.setrlimit(resource.RLIMIT_CPU,(12,14))
    resource.setrlimit(resource.RLIMIT_AS,(256*MIB,256*MIB))
    resource.setrlimit(resource.RLIMIT_FSIZE,(MIB,MIB))
    resource.setrlimit(resource.RLIMIT_CORE,(0,0))
    allowed=os.sched_getaffinity(0);need(bool(allowed),"ONE_CPU")
    os.sched_setaffinity(0,{min(allowed)})
    nice=os.getpriority(os.PRIO_PROCESS,0)
    if nice<15:os.nice(15-nice)
    owned=False;phase="validate_transport";written_sources=[];written_inputs=[]
    try:
        packet_raw=sys.stdin.buffer.read(MIB+1)
        need(len(packet_raw)<=MIB and identity(packet_raw)==STDIN_ID,"EXACT_STAGE_PACKET")
        packet=loads(packet_raw)
        need(type(packet) is dict and set(packet)=={"schema","operation_key","source_files","original_inputs"}
             and packet["schema"]=="hepta.train30.mirror-release.byte-stage-input.v1"
             and packet["operation_key"]==KEY and packet["original_inputs"]==INPUTS,"EXACT_STAGE_METADATA")
        entries=packet["source_files"];need(type(entries) is list and len(entries)==SOURCE_COUNT,"SOURCE_MEMBER_COUNT")
        blobs={};descriptors={}
        for item in entries:
            need(type(item) is dict and set(item)=={"path","bytes","sha256","base64"},"SOURCE_MEMBER_SCHEMA")
            name=item["path"];pp=pathlib.PurePosixPath(name)
            need(type(name) is str and not pp.is_absolute() and ".." not in pp.parts and str(pp)==name
                 and name not in blobs and re.fullmatch(r"[A-Za-z0-9_.\/-]{1,200}",name),"SOURCE_MEMBER_PATH")
            raw=base64.b64decode(item["base64"],validate=True)
            desc={k:item[k] for k in ("bytes","sha256")}
            need(identity(raw)==desc and len(raw)<=MIB,"SOURCE_MEMBER_BYTES")
            blobs[name]=raw;descriptors[name]=desc
        need(sum(map(len,blobs.values()))==SOURCE_BYTES and identity(blobs["SOURCE_FREEZE.json"])==FREEZE_ID,
             "SOURCE_PACKAGE_TOTAL_AND_FREEZE")
        mf=loads(blobs["MANIFEST.json"])
        need(mf["schema"]=="hepta.train30.mirror-release.source-package-manifest.v1"
             and mf["execution_id"]==SCIENCE_KEY and mf["scientific_execution_admitted"] is False
             and mf["self_excluded"] is True and mf["source_freeze_sha256"]==FREEZE_ID["sha256"]
             and len(mf["files"])==SOURCE_COUNT-1
             and {r["path"] for r in mf["files"]}==set(blobs)-{"MANIFEST.json"},"FROZEN_COMPLETE_MANIFEST")
        for row in mf["files"]:need(descriptors[row["path"]]=={k:row[k] for k in ("bytes","sha256")},"MANIFEST_ALL_SHA")
        source_freeze=loads(blobs["SOURCE_FREEZE.json"])
        need(source_freeze["schema"]=="hepta.train30.mirror-release.execution-freeze.v1"
             and source_freeze["execution_id"]==SCIENCE_KEY
             and source_freeze["scientific_execution_admitted"] is False,"SCIENCE_SOURCE_FREEZE")
        phase="read_original_inputs";original={}
        for key,desc in INPUTS.items():
            original[key]=read_regular(desc["path"],{k:desc[k] for k in ("bytes","sha256")})
        cfg={"schema":"hepta.train30.mirror-release.run-config.v1","execution_id":SCIENCE_KEY,
             "inputs":{k:{"path":str(INPUT_DIR/v["name"]),"bytes":v["bytes"],"sha256":v["sha256"]} for k,v in INPUTS.items()}}
        cfg_raw=blobs["ROOT_INPUT_CONFIG.template.json"]
        need(loads(cfg_raw)==cfg,"FIXED_COPY_INPUT_CONFIG")
        need(CASE.parent.is_dir() and str(CASE.parent.resolve(strict=True))==str(CASE.parent),"EXISTING_TASK_PARENT")
        need(not CASE.exists() and not CASE.is_symlink(),"FRESH_CREATE_ONLY_NAMESPACE")
        phase="create";CASE.mkdir(mode=0o700);owned=True
        for path in (PACKAGE,INPUT_DIR,TRANSPORT):path.mkdir(mode=0o700)
        create(TRANSPORT/"STAGING_INTENT.json",wire({"schema":"hepta.train30.mirror-release.byte-stage-intent.v1",
          "operation_key":KEY,"science_key":SCIENCE_KEY,"source_freeze":FREEZE_ID,"packet":STDIN_ID,
          "target_imports":0,"target_function_calls":0,"metadata_executions":0,"science_executions":0}))
        create(TRANSPORT/"SOURCE_PACKET.json",packet_raw)
        phase="copy_source"
        for name,raw in sorted(blobs.items()):
            path=PACKAGE/name;path.parent.mkdir(parents=True,exist_ok=True,mode=0o700)
            written_sources.append({"path":name,**create(path,raw)})
        phase="copy_inputs"
        for key,desc in INPUTS.items():
            copied=create(INPUT_DIR/desc["name"],original[key])
            written_inputs.append({"key":key,"path":str(INPUT_DIR/desc["name"]),**copied})
        cfg_id=create(PACKAGE/"ROOT_INPUT_CONFIG.json",cfg_raw)
        phase="final_raw_verification"
        exact_tree(PACKAGE,set(blobs)|{"ROOT_INPUT_CONFIG.json"})
        exact_tree(INPUT_DIR,{v["name"] for v in INPUTS.values()})
        for row in written_sources:read_regular(PACKAGE/row["path"],{k:row[k] for k in ("bytes","sha256")})
        for key,desc in INPUTS.items():
            expected={k:desc[k] for k in ("bytes","sha256")}
            need(read_regular(desc["path"],expected)==original[key],"ORIGINAL_INPUT_UNCHANGED")
            need(read_regular(INPUT_DIR/desc["name"],expected)==original[key],"COPIED_INPUT_UNCHANGED")
        read_regular(PACKAGE/"ROOT_INPUT_CONFIG.json",cfg_id)
        receipt={"schema":"hepta.train30.mirror-release.byte-stage-receipt.v1","operation_key":KEY,"science_key":SCIENCE_KEY,
          "package_root":str(PACKAGE),"source_freeze":FREEZE_ID,"source_files":written_sources,"inputs":written_inputs,
          "config":cfg_id,"original_inputs_unchanged":True,"copied_bytes_equal_original":True,
          "target_imports":0,"target_function_calls":0,"saved_input_JSON_decodes":0,
          "source_metadata_JSON_decodes_only":True,"source_compile_calls":0,"metadata_executions":0,"science_executions":0,
          "receipt_before_final_directory_fsync":True,"actual_external_exit_still_required":True,"automatic_retry":False}
        rid=create(TRANSPORT/"STAGING_RECEIPT.json",wire(receipt))
        for path in sorted([CASE]+[p for p in CASE.rglob("*") if p.is_dir()],key=lambda p:len(p.parts),reverse=True):dirsync(path)
        dirsync(CASE.parent);due()
        u=resource.getrusage(resource.RUSAGE_SELF)
        need(u.ru_utime+u.ru_stime<=12,"FINAL_CPU_SUCCESS_GATE")
        sys.stdout.write(wire({"operation_key":KEY,"completed":True,"source_count":SOURCE_COUNT,"input_count":3,
          "receipt":rid,"source_freeze":FREEZE_ID,"config":cfg_id,"target_calls":0,
          "elapsed_after_fsync":time.monotonic()-START,"external_terminal_still_required":True}).decode())
        sys.stdout.flush();due()
        return 0
    except BaseException as exc:
        failure={"schema":"hepta.train30.mirror-release.byte-stage-failure.v1","operation_key":KEY,"phase":phase,
          "error_class":type(exc).__name__,"error_code":exc.args[0] if type(exc) in (ValueError,StopStage)
           and len(exc.args)==1 and type(exc.args[0]) is str and re.fullmatch(r"[A-Z0-9_]{1,100}",exc.args[0]) else None,
          "complete_written_sources":len(written_sources),"complete_written_inputs":len(written_inputs),
          "target_calls":0,"original_files_overwritten":False,"automatic_retry":False,"owned_case":owned}
        if owned:
            try:create(TRANSPORT/"STAGING_FAILURE.json",wire(failure));dirsync(TRANSPORT);dirsync(CASE)
            except BaseException:pass
        sys.stdout.write(wire(failure).decode());sys.stdout.flush()
        return 1
if __name__=="__main__":raise SystemExit(main())
