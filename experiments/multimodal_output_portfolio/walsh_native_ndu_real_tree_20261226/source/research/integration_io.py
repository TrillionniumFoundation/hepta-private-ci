"""Bounded create-only metadata and byte identities; no scientific import."""
import hashlib
import json
import os
from pathlib import Path
import stat

def sha(raw):
    return hashlib.sha256(raw).hexdigest()

def plain(value):
    from fractions import Fraction
    if type(value) is Fraction:
        return {"numerator":str(value.numerator),"denominator":str(value.denominator)}
    if value is None or type(value) in (str,bool,int,float):
        return value
    if type(value) in (tuple,list):
        return [plain(x) for x in value]
    if type(value) is dict:
        if any(type(k) is not str for k in value):
            return {"ordered_pairs":[[plain(k),plain(v)] for k,v in value.items()]}
        return {k:plain(v) for k,v in value.items()}
    raise TypeError("Only declared plain report fields")

def raw_json(value):
    return (json.dumps(plain(value),sort_keys=True,indent=2,allow_nan=False)+"\n").encode()

def write(path,raw):
    path=Path(path)
    path.parent.mkdir(parents=True,exist_ok=True)
    fd=os.open(path,os.O_WRONLY|os.O_CREAT|os.O_EXCL,0o600)
    first=None
    try:
        view=memoryview(raw)
        while view:
            n=os.write(fd,view)
            if type(n) is not int or not 0<n<=len(view):
                raise OSError("Nonprogressing metadata write")
            view=view[n:]
        os.fsync(fd)
    except BaseException as e:
        first=e
    finally:
        try:os.close(fd)
        except BaseException as e:
            if first is None:first=e
    if first is not None:raise first
    if path.read_bytes()!=raw:raise OSError("Metadata complete readback differs")
    return {"bytes":len(raw),"sha256":sha(raw)}

def save(path,value):
    return write(path,raw_json(value))

def record(path,*,cap):
    p=Path(path)
    if not p.is_absolute() or any(x.is_symlink() for x in (p,*p.parents)):
        raise ValueError("Absolute regular no-link path")
    st=p.stat()
    if not stat.S_ISREG(st.st_mode) or st.st_nlink!=1 or not 0<=st.st_size<=cap:
        raise ValueError("Bounded regular file required")
    h=hashlib.sha256()
    with p.open("rb") as f:
        while True:
            b=f.read(1<<20)
            if not b:break
            h.update(b)
    after=p.stat()
    if (st.st_dev,st.st_ino,st.st_size,st.st_mtime_ns)!=(after.st_dev,after.st_ino,after.st_size,after.st_mtime_ns):
        raise ValueError("File changed while hashing")
    return {"bytes":st.st_size,"sha256":h.hexdigest()}

def read_bound(path,wanted,*,cap):
    if record(path,cap=cap)!=wanted:
        raise ValueError("Bound original file differs: "+str(path))
    raw=Path(path).read_bytes()
    if len(raw)!=wanted["bytes"] or sha(raw)!=wanted["sha256"]:
        raise ValueError("Read changed after file admission")
    return raw

def source_manifest(root,expected):
    root=Path(root).resolve(strict=True)
    raw=(root/"SOURCE_MANIFEST.json").read_bytes()
    if sha(raw)!=expected:
        raise ValueError("Frozen complete manifest differs")
    v=json.loads(raw);rows=v["files"]
    if type(rows) is not dict or not 1<=len(rows)<=160:
        raise ValueError("Bounded complete source map")
    actual=set()
    for p in root.rglob("*"):
        if p.is_symlink():raise ValueError("Source link")
        if p.is_file():actual.add(p.relative_to(root).as_posix())
    if actual!=set(rows)|{"SOURCE_MANIFEST.json"}:
        raise ValueError("Complete source membership differs")
    for name,wanted in rows.items():
        p=Path(name)
        if p.is_absolute() or ".." in p.parts or p.as_posix()!=name:
            raise ValueError("Source relative name")
        if record(root/name,cap=1<<20)!=wanted:
            raise ValueError("Frozen source member differs: "+name)
    return rows

def inventory(root):
    root=Path(root);out={}
    for p in sorted(root.rglob("*")):
        if p.is_symlink():raise ValueError("Output link")
        if p.is_file():
            out[p.relative_to(root).as_posix()]=record(p.resolve(),cap=2<<30)
    return out
