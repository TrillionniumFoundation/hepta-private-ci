"""Byte-only custody of the completed fixed exact-interval experiment."""
import hashlib,json,os,stat,time,zipfile,resource,signal
from pathlib import Path
START=time.monotonic()
resource.setrlimit(resource.RLIMIT_CPU,(10,12))
resource.setrlimit(resource.RLIMIT_AS,(256<<20,256<<20))
resource.setrlimit(resource.RLIMIT_FSIZE,(40<<20,40<<20))
signal.signal(signal.SIGALRM,lambda *_:os._exit(124));signal.alarm(20)
os.sched_setaffinity(0,{min(os.sched_getaffinity(0))})
ROOT=Path("/dev/shm/bd719729_wsp/hcsn_exact_interval_consumer_v1_root")
OUT=Path("/dev/shm/bd719729_wsp/exact_interval_actual_custody_v1")
def need(x,c):
    if not x:raise ValueError(c)
def sha(b):return hashlib.sha256(b).hexdigest()
def wire(x):return (json.dumps(x,sort_keys=True,indent=2)+"\n").encode()
def ident(s):return (s.st_dev,s.st_ino,s.st_size,s.st_mtime_ns,s.st_ctime_ns)
def read(p):
    need(p.is_absolute() and p.resolve(strict=True)==p,"CANONICAL_PATH")
    fd=os.open(p,os.O_RDONLY|os.O_NOFOLLOW)
    try:
        s=os.fstat(fd);need(stat.S_ISREG(s.st_mode) and s.st_size<=12<<20,"REGULAR_BOUNDED_FILE")
        chunks=[];left=s.st_size
        while left:
            b=os.read(fd,min(left,65536));need(bool(b),"SHORT_READ");chunks.append(b);left-=len(b)
        need(not os.read(fd,1) and ident(os.fstat(fd))==ident(s),"STABLE_FULL_READ")
        return b"".join(chunks),ident(s)
    finally:os.close(fd)
def paths():
    found=[]
    for p in sorted(ROOT.rglob("*")):
        s=p.lstat();need(not stat.S_ISLNK(s.st_mode),"NO_SYMLINK")
        if stat.S_ISREG(s.st_mode):found.append(p)
        else:need(stat.S_ISDIR(s.st_mode),"NO_SPECIAL_FILE")
    need(1<=len(found)<=256 and sum(p.stat().st_size for p in found)<=24<<20,"ROOT_BOUND")
    return found
def create(p,b):
    fd=os.open(p,os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,0o600)
    try:
        v=memoryview(b)
        while v:
            n=os.write(fd,v);need(n>0,"SHORT_WRITE");v=v[n:]
        os.fsync(fd)
    finally:os.close(fd)
    need(p.read_bytes()==b,"NEW_FILE_READBACK")
def main():
    OUT.mkdir(mode=0o700);entries={};records=[];sources=[]
    original_paths=paths()
    for p in original_paths:
        b,i=read(p);name="root/"+p.relative_to(ROOT).as_posix()
        entries[name]=b;sources.append((p,b,i))
        records.append(dict(member=name,bytes=len(b),sha256=sha(b),original_path=str(p),stat_identity=list(i)))
    cfg=json.loads(entries["root/CONFIG.json"]);sf=json.loads(entries["root/SOURCE_FREEZE.json"])
    need(sha(entries["root/SOURCE_FREEZE.json"])==cfg["source_freeze_sha256"],"ORIGINAL_FREEZE")
    for d in sf["files"]:
        b=entries["root/"+d["path"]]
        need(len(b)==d["bytes"] and sha(b)==d["sha256"],"FROZEN_SOURCE_BYTES")
    req=json.loads(entries["root/INPUT_REQUIREMENTS.json"])["files"]
    need(set(cfg["inputs"])==set(req),"FIVE_INPUTS")
    for role,d in sorted(cfg["inputs"].items()):
        b,i=read(Path(d["path"]));pin=req[role]
        need(len(b)==d["bytes"]==pin["bytes"] and sha(b)==d["sha256"]==pin["sha256"],"FROZEN_INPUT")
        suffix=".f32le" if role in ("l1","l2") else ".private.zip"
        name="inputs/"+role+suffix;entries[name]=b;sources.append((Path(d["path"]),b,i))
        records.append(dict(member=name,bytes=len(b),sha256=sha(b),original_path=d["path"],stat_identity=list(i)))
    need(sum(len(b) for b in entries.values())<=32<<20,"ALL_ORIGINAL_BYTE_BOUND")
    for p,b,i in sources:
        b2,i2=read(p);need(b2==b and i2==i,"SECOND_COMPLETE_BYTE_EQUALITY")
    need(paths()==original_paths,"UNCHANGED_SOURCE_SET")
    index=wire(dict(schema="hepta.exact-interval-consumer.complete-custody-index.v1",
        original_files=len(records),original_bytes=sum(x["bytes"] for x in records),files=records))
    scope=wire(dict(byte_only=True,score_calls=0,Fraction_calls=0,target_imports=0,
        mathematical_recomputation=False,original_fields_inputs_and_outputs_included=True,
        metadata_and_science_external_receipts_included=True,original_NumPy_run_not_reclassified=True))
    entries["CUSTODY_INDEX.private.json"]=index;entries["CUSTODY_SCOPE.json"]=scope
    archive=OUT/"Exact_Interval_Consumer_v1_Complete.private.zip"
    with archive.open("xb") as f:
        with zipfile.ZipFile(f,"w",compression=zipfile.ZIP_DEFLATED,compresslevel=6) as z:
            for name,b in sorted(entries.items()):
                i=zipfile.ZipInfo(name,(1980,1,1,0,0,0));i.create_system=3
                i.external_attr=(stat.S_IFREG|0o600)<<16;i.compress_type=zipfile.ZIP_DEFLATED
                z.writestr(i,b)
        f.flush();os.fsync(f.fileno())
    with zipfile.ZipFile(archive) as z:
        need(z.testzip() is None and set(z.namelist())==set(entries),"ALL_CRC_AND_MEMBERS")
        for name,b in entries.items():need(z.read(name)==b,"ALL_ARCHIVE_MEMBER_BYTES")
    for p,b,i in sources:need(ident(p.stat())==i,"FINAL_ORIGINAL_STAT")
    need(paths()==original_paths,"FINAL_SOURCE_SET")
    raw=archive.read_bytes()
    result=dict(schema="hepta.exact-interval-consumer.custody-result.v1",status="completed",
        archive=dict(path=str(archive),bytes=len(raw),sha256=sha(raw),members=len(entries)),
        original_files=len(records),original_bytes=sum(x["bytes"] for x in records),
        two_complete_original_reads_equal=True,all_zip_CRC_and_member_bytes_equal=True,
        final_original_identity_equal=True,elapsed_before_final_files_fsync=time.monotonic()-START,
        score_calls=0,Fraction_calls=0,target_imports=0)
    create(OUT/"CUSTODY_INDEX.private.json",index)
    create(OUT/"RESULT.json",wire(result))
    d=os.open(OUT,os.O_RDONLY|os.O_DIRECTORY);os.fsync(d);os.close(d)
    print(json.dumps(result))
if __name__=="__main__":main()
