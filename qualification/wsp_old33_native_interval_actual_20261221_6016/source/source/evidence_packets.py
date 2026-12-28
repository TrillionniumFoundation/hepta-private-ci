"""Byte-only packaging after the scientific worker, including complete failure prefixes.
No scientific function, native call, model parser, or retry is invoked here.
"""
from pathlib import Path,PurePosixPath
import hashlib,io,json,os,re,stat,zipfile

PACKET_COUNT=7
PACKET_CAP=3670016
GLOBAL_CAP=1048576
TOTAL_ARTIFACT_CAP=32*1024*1024

def need(value,message):
    if not value:raise ValueError(message)

def canonical(value):
    return json.dumps(value,sort_keys=True,separators=(",",":"),ensure_ascii=False,
                      allow_nan=False).encode()+b"\n"

def read_stable(p):
    fd=os.open(p,os.O_RDONLY|os.O_NOFOLLOW|os.O_NONBLOCK)
    with os.fdopen(fd,"rb") as f:
        a=os.fstat(f.fileno());need(stat.S_ISREG(a.st_mode),"regular raw evidence")
        need(a.st_size<=4*1024*1024,"original per-file raw cap")
        data=f.read(a.st_size+1);z=os.fstat(f.fileno())
    fields=("st_dev","st_ino","st_size","st_mtime_ns","st_ctime_ns")
    need(len(data)==a.st_size and all(getattr(a,k)==getattr(z,k) for k in fields),
         "closed stable raw artifact snapshot")
    return data

def group_of(name):
    pattern=r"^(?:query_probes|policies|queries)/([0-9]{2})_rank_[0-9]{10}(?:[./])"
    m=re.match(pattern,name)
    if m is None:
        m=re.match(r"^native_calls/([0-9]{2})_rank_[0-9]{10}/",name)
    if m is None:return "GLOBAL_OUTPUTS.zip"
    ordinal=int(m.group(1));need(0<=ordinal<28,"known query ordinal")
    return "QUERY_PACKET_%d.zip"%(ordinal//4)

def save_new(path,raw):
    need(not path.exists(),"create-only retained packet")
    fd=os.open(path,os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,0o600)
    try:
        left=memoryview(raw)
        while left:
            n=os.write(fd,left);need(n>0,"positive packet write");left=left[n:]
        os.fsync(fd)
    finally:os.close(fd)
    actual=path.read_bytes();need(actual==raw,"complete packet actual readback")
    return {"path":path.name,"bytes":len(raw),"sha256":hashlib.sha256(raw).hexdigest()}

def package_raw(scientific_root,artifact_root,scientific_key):
    source=Path(scientific_root);target=Path(artifact_root)
    target.mkdir(mode=0o700,parents=True,exist_ok=False)
    names=["QUERY_PACKET_%d.zip"%i for i in range(PACKET_COUNT)]+["GLOBAL_OUTPUTS.zip"]
    groups={n:[] for n in names};inventory=[];total_raw=0
    if source.exists():
        need(source.is_dir() and not source.is_symlink(),"real raw scientific directory")
        for p in sorted(source.rglob("*")):
            if p.is_dir():
                need(not p.is_symlink(),"no directory link in raw outputs");continue
            need(not p.is_symlink(),"no linked raw scientific outputs")
            name=p.relative_to(source).as_posix();rel=PurePosixPath(name)
            need(not rel.is_absolute() and ".." not in rel.parts and name!="PACKET_MEMBERS.json",
                 "safe original member name; packet metadata name reserved")
            raw=read_stable(p);total_raw+=len(raw)
            need(total_raw<=25*1024*1024,"complete scientific raw budget")
            record={"path":name,"bytes":len(raw),"sha256":hashlib.sha256(raw).hexdigest()}
            inventory.append(record);groups[group_of(name)].append((record,raw))
    packets=[];total=0
    for name in names:
        members=groups[name]
        buf=io.BytesIO()
        meta={"scientific_key":scientific_key,"packet":name,"members":[r for r,_ in members],
              "source_root_exists":source.exists(),"scientific_success_claimed":False,
              "empty_packet_is_normal_after_early_failure":True}
        with zipfile.ZipFile(buf,"w",compression=zipfile.ZIP_STORED,allowZip64=False) as z:
            for record,raw in members:
                info=zipfile.ZipInfo(record["path"],date_time=(1980,1,1,0,0,0))
                info.external_attr=0o100600<<16
                z.writestr(info,raw)
            info=zipfile.ZipInfo("PACKET_MEMBERS.json",date_time=(1980,1,1,0,0,0))
            info.external_attr=0o100600<<16
            z.writestr(info,canonical(meta))
        raw=buf.getvalue();cap=GLOBAL_CAP if name=="GLOBAL_OUTPUTS.zip" else PACKET_CAP
        need(len(raw)<=cap,"fixed packet size cap: "+name)
        pin=save_new(target/name,raw);total+=len(raw)
        need(total<=TOTAL_ARTIFACT_CAP,"complete declared artifact collection cap")
        # No codec evaluation: compare all saved archive bytes back to originals.
        with zipfile.ZipFile(io.BytesIO((target/name).read_bytes())) as z:
            need(len(z.namelist())==len(set(z.namelist()))==len(members)+1 and
                 set(z.namelist())=={r["path"] for r,_ in members}|{"PACKET_MEMBERS.json"},
                 "complete packet namespace")
            for record,original in members:
                need(z.read(record["path"])==original,"whole original artifact retained")
        packets.append(pin)
    report={"schema":"hepta.old33q56.raw-packets.v1","scientific_key":scientific_key,
            "packets":packets,"raw_files":inventory,"raw_total_bytes":total_raw,
            "packet_total_bytes":total,"all_fixed_eight_packets_present":True,
            "byte_retention_complete":True,"scientific_success_claimed":False,
            "inputs_referenced_by_the_separate_frozen_preparation":True}
    raw=canonical(report);need(len(raw)<=131072,"bounded complete packet manifest")
    pin=save_new(target/"PACKETS_MANIFEST.json",raw)
    report["manifest_pin"]=pin
    return report
