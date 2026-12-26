"""Streaming exact prefix/archive verification; no scientific replay."""
from hashlib import sha256
import os
from pathlib import Path
import stat
import zipfile
from fresh_io import canonical,write,stable,relative
from range_stage_common import need,identity,member_map

def file_identity(path,cap):
    path=Path(path)
    need(path.is_absolute() and not any(p.is_symlink() for p in (path,*path.parents)),"Canonical original file")
    h=sha256();size=0
    with path.open("rb") as f:
        before=os.fstat(f.fileno())
        need(stat.S_ISREG(before.st_mode) and before.st_nlink==1 and 0<=before.st_size<=cap,"Bounded original file")
        for data in iter(lambda:f.read(1048576),b""):
            size+=len(data);h.update(data)
        after=os.fstat(f.fileno())
    token=lambda s:(s.st_dev,s.st_ino,s.st_size,s.st_mtime_ns,s.st_ctime_ns)
    need(token(before)==token(after) and size==before.st_size,"Stable complete original byte identity")
    return {"bytes":size,"sha256":h.hexdigest()}

def inventory(root,cap):
    rows={};total=0
    for p in sorted(root.rglob("*")):
        need(not p.is_symlink(),"No output symlink")
        if p.is_file():
            row=file_identity(p,cap)
            total+=row["bytes"]
            need(total<=cap and len(rows)<16384,"Bounded complete prefix inventory")
            rows[p.relative_to(root).as_posix()]=row
    return rows

def source_originals(root,expected):
    raw=stable(root/"SOURCE_MANIFEST.json",1024**2)
    need(identity(raw)["sha256"]==expected,"Exact published source manifest")
    mf=parse_source(raw)
    members=member_map(mf)
    need(set(p.name for p in root.iterdir())==set(members)|{"SOURCE_MANIFEST.json"},"Complete flat source closure")
    originals={"SOURCE_MANIFEST.json":raw}
    for name,pin in members.items():
        need("/" not in name and name not in ("",".",".."),"Flat frozen source filename")
        value=stable(root/name,1024**2)
        need(identity(value)==pin,"Source bytes differ")
        originals[name]=value
    need(sum(map(len,originals.values()))<=2*1024**2,"Bounded source closure")
    return originals

def parse_source(raw):
    from fresh_io import parse
    value=parse(raw)
    need(value.get("schema")=="natural400.ranged-generate-score.source.v1","Independent new source profile")
    return value

def preserve(root,plan,primary,errors):
    rows=inventory(root,plan["prefix_bytes"])
    mf=write(root/"FILE_MANIFEST.json",canonical({
        "schema":"natural400.ranged-generate-score.prefix.v1","members":rows,
        "primary_error":primary,"finalization_errors":list(errors),
        "private_target_originals_may_be_in_frames":True}))
    rows["FILE_MANIFEST.json"]=mf
    partial=Path(str(root)+".original.partial.zip");final=Path(str(root)+".original.zip")
    need(not final.exists(),"One immutable original archive")
    with partial.open("xb") as f:
        with zipfile.ZipFile(f,"w",compression=zipfile.ZIP_STORED,allowZip64=True) as z:
            for name in sorted(rows):z.write(relative(root,name),name)
        f.flush();os.fsync(f.fileno())
    need(partial.stat().st_size<=plan["archive_bytes"],"Actual complete ZIP extent")
    with zipfile.ZipFile(partial) as z:
        need(len(z.infolist())==len(rows) and set(z.namelist())==set(rows),"Exact ZIP membership")
        for name,pin in rows.items():
            h=sha256();n=0
            with z.open(name) as f:
                for raw in iter(lambda:f.read(1048576),b""):
                    n+=len(raw);h.update(raw)
            need({"bytes":n,"sha256":h.hexdigest()}==pin,"Full original ZIP member SHA/CRC/EOF")
    os.rename(partial,final)
    fd=os.open(str(final.parent),os.O_RDONLY|os.O_DIRECTORY)
    try:os.fsync(fd)
    finally:os.close(fd)
    return {"path":str(final),**file_identity(final,plan["archive_bytes"]),
        "members":len(rows),"all_member_SHA_CRC_EOF":True,"private_target_originals_included":True,
        "publish_raw_target_frames_to_Git":False}
