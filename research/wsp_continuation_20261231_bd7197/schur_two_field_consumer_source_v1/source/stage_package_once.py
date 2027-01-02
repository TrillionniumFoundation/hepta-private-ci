"""Create-only source/data custody for one fixed-field consumer; never import task."""
import time
START=time.monotonic()
import argparse,ast,base64,hashlib,io,json,os,resource,signal,stat,sys,zipfile
from pathlib import Path,PurePosixPath
MIB=1<<20
KEY="wsp-bd719729-schur-two-field-original-consumer-once-v1"
CASE=Path("/home/qian-qi/HeptaRuntimeTasks/wsp-schur-two-field-original-consumer-bd719729-v1")
FIXED_INPUTS={"baseline_cache":{"bytes":192163,"sha256":"0039b9f8f1bc565dda3344f061a97cd4db73c77a201e4a0d3bd4dfcb54cae2d0"},"exposed64":{"bytes":2618199,"sha256":"2ca2d20286aec256cd675d6f01577b477de5d5dfe03f850033d267adf83236dc"},"stage_a":{"bytes":748086,"sha256":"6c747e1ead028d99149c8f07c973f98a334c51864f9c63efcbbf62f9bc74935e"},"direct":{"bytes":384,"sha256":"94b763194d300b531f424dc9cbc9ed28ffe2ae17566aecd256463b1e49901ccf"},"bp":{"bytes":384,"sha256":"45f7fc9d9c900193e0d15f38dfe9d84dba60e2c7e555ef10a804ffb55292fea6"}}
def need(x,m):
    if not x:raise ValueError(m)
def sha(b):return hashlib.sha256(b).hexdigest()
def wire(x):return (json.dumps(x,sort_keys=True,indent=2,allow_nan=False)+"\n").encode()
def unique(ps):
    d={}
    for k,v in ps:need(k not in d,"DUPLICATE_JSON_KEY");d[k]=v
    return d
def loads(b):return json.loads(b,object_pairs_hook=unique,parse_constant=lambda x:(_ for _ in ()).throw(ValueError(x)))
def regular(path,limit):
    p=Path(path);need(p.is_absolute() and p.resolve(strict=True)==p,"CANONICAL_INPUT_PATH")
    fd=os.open(p,os.O_RDONLY|os.O_NOFOLLOW)
    try:
        a=os.fstat(fd);need(stat.S_ISREG(a.st_mode) and 0<=a.st_size<=limit,"REGULAR_INPUT_BOUND")
        with os.fdopen(fd,"rb",closefd=False) as f:b=f.read(limit+1)
        z=os.fstat(fd)
        need((a.st_dev,a.st_ino,a.st_size,a.st_mtime_ns,a.st_ctime_ns)==
             (z.st_dev,z.st_ino,z.st_size,z.st_mtime_ns,z.st_ctime_ns) and len(b)==a.st_size,"STABLE_INPUT_READ")
        return b
    finally:os.close(fd)
def create(p,b):
    need(type(b) is bytes and len(b)<=4*MIB,"OUTPUT_FILE_BOUND")
    p.parent.mkdir(parents=True,exist_ok=True,mode=0o700)
    with p.open("xb") as f:
        os.fchmod(f.fileno(),0o600);need(f.write(b)==len(b),"FULL_WRITE");f.flush();os.fsync(f.fileno())
    need(regular(str(p),4*MIB)==b,"BYTE_READBACK")
def fsync_dir(p):
    fd=os.open(p,os.O_RDONLY|os.O_DIRECTORY)
    try:os.fsync(fd)
    finally:os.close(fd)
def stop(*x):raise TimeoutError("metadata stager wall or CPU limit")
def main():
    p=argparse.ArgumentParser();p.add_argument("--stdin-sha256",required=True);p.add_argument("--source-freeze-sha256",required=True)
    args=p.parse_args()
    signal.signal(signal.SIGALRM,stop);signal.signal(signal.SIGXCPU,stop)
    signal.setitimer(signal.ITIMER_REAL,max(.001,START+85-time.monotonic()))
    resource.setrlimit(resource.RLIMIT_CPU,(15,17));resource.setrlimit(resource.RLIMIT_AS,(256*MIB,256*MIB))
    resource.setrlimit(resource.RLIMIT_FSIZE,(4*MIB,4*MIB));resource.setrlimit(resource.RLIMIT_CORE,(0,0))
    os.sched_setaffinity(0,{min(os.sched_getaffinity(0))})
    raw=sys.stdin.buffer.read(MIB+1);need(len(raw)<=MIB and sha(raw)==args.stdin_sha256,"ROOT_BOUND_STDIN")
    request=loads(raw)
    need(set(request)=={"schema","execution_id","case","source_zip_base64","source_zip","inputs"}
         and request["schema"]=="hepta.schur-two-field-consumer.materialization.v1"
         and request["execution_id"]==KEY and request["case"]==str(CASE),"EXACT_STAGING_REQUEST")
    need(not CASE.exists() and CASE.parent.resolve(strict=True)==CASE.parent,"NEW_CANONICAL_CASE")
    zb=base64.b64decode(request["source_zip_base64"],validate=True)
    need(len(zb)<=256*1024 and request["source_zip"]==dict(bytes=len(zb),sha256=sha(zb)),"SOURCE_ZIP_IDENTITY")
    with zipfile.ZipFile(io.BytesIO(zb)) as z:
        infos=z.infolist();need(1<=len(infos)<=64 and len({i.filename for i in infos})==len(infos)
             and sum(i.file_size for i in infos)<=2*MIB,"SOURCE_ZIP_EXTENT")
        members={}
        for i in infos:
            n=PurePosixPath(i.filename)
            need(not n.is_absolute() and n.as_posix()==i.filename and
                 all(x not in ("",".","..") for x in n.parts) and not i.is_dir()
                 and stat.S_ISREG(i.external_attr>>16) and i.file_size<=256*1024,"REGULAR_SAFE_SOURCE_MEMBER")
            members[i.filename]=z.read(i)
    sf=loads(members["SOURCE_FREEZE.json"])
    need(sha(members["SOURCE_FREEZE.json"])==args.source_freeze_sha256
         and sf["schema"]=="hepta.schur-two-field-consumer.source-freeze.v1"
         and sf["execution_id"]==KEY,"ROOT_BOUND_SOURCE_FREEZE")
    ds=sf["files"];paths=[d["path"] for d in ds]
    need(len(set(paths))==len(paths) and set(members)==set(paths)|{"SOURCE_FREEZE.json"},"EXACT_SOURCE_CLOSURE")
    for d in ds:
        need(dict(bytes=len(members[d["path"]]),sha256=sha(members[d["path"]]))==
             {k:d[k] for k in ("bytes","sha256")},"SOURCE_DESCRIPTOR")
        if d["path"].endswith(".py"):ast.parse(members[d["path"]],filename=d["path"])
    required=set(FIXED_INPUTS)
    need(type(request["inputs"]) is dict and set(request["inputs"])==required,"ALL_FIVE_INPUT_ROLES")
    inputs={}
    for role,d in request["inputs"].items():
        need(type(d) is dict and set(d)=={"path","bytes","sha256"},"EXACT_INPUT_DESCRIPTOR")
        b=regular(d["path"],4*MIB)
        need(dict(bytes=len(b),sha256=sha(b))=={k:d[k] for k in ("bytes","sha256")},"INPUT_BYTES_MATCH")
        if role in FIXED_INPUTS:need({k:d[k] for k in ("bytes","sha256")}==FIXED_INPUTS[role],"FIXED_FIELD_OR_DATA_PIN")
        inputs[role]=b
    need(len({d["path"] for d in request["inputs"].values()})==5
         and sum(map(len,inputs.values()))+sum(map(len,members.values()))<=8*MIB,"FIVE_PATHS_AND_PACKAGE_BOUND")
    need(time.monotonic()<START+80,"CUSTODY_BEFORE_CREATE_DEADLINE")
    CASE.mkdir(mode=0o700);package=CASE/"package";package.mkdir(mode=0o700)
    for n,b in members.items():create(package/n,b)
    rows=[];roles={}
    for role,b in sorted(inputs.items()):
        name="inputs/"+role+(".zip" if role in ("stage_a","exposed64","baseline_cache") else ".f32le")
        create(package/name,b);rows.append(dict(path=name,bytes=len(b),sha256=sha(b)));roles[role]=name
    inf=wire(dict(schema="hepta.schur-two-field-consumer.input-freeze.v1",execution_id=KEY,
                  files=rows,roles=roles,all_sources_and_data_byte_copied_only=True))
    create(package/"INPUT_FREEZE.json",inf)
    create(CASE/"METADATA_STAGING_RECEIPT.json",wire(dict(schema="hepta.schur-two-field-consumer.staging-receipt.v1",
        execution_id=KEY,source_freeze_sha256=args.source_freeze_sha256,input_freeze=dict(bytes=len(inf),sha256=sha(inf)),
        original_input_descriptors=request["inputs"],sources=len(ds),inputs=rows,
        task_imports=0,array_decodes=0,labels_decoded=0,scientific_calls=0,automatic_retry=False)))
    fsync_dir(package);fsync_dir(CASE);fsync_dir(CASE.parent)
    need(time.monotonic()<START+85,"COMPLETE_STAGING_BOUND")
    print(wire(dict(status="metadata_source_and_inputs_staged",package=str(package),
        source_freeze_sha256=args.source_freeze_sha256,input_freeze_sha256=sha(inf),
        scientific_calls=0,elapsed=time.monotonic()-START)).decode(),flush=True)
    return 0
if __name__=="__main__":raise SystemExit(main())
