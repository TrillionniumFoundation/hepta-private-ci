"""Complete retained-byte admission and bounded create-only qualification records."""
import gzip
import hashlib
import io
import json
import os
from pathlib import Path
import stat
import zipfile

def pin(raw):
    return dict(bytes=len(raw), sha256=hashlib.sha256(raw).hexdigest())

def encoded(value):
    return (json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False)+"\n").encode()

def parsed(raw):
    def unique(items):
        answer={}
        for key,value in items:
            if key in answer: raise ValueError("duplicate JSON key")
            answer[key]=value
        return answer
    def invalid(value): raise ValueError("nonfinite JSON constant")
    return json.loads(raw, object_pairs_hook=unique, parse_constant=invalid)

def checked(raw, expected):
    if pin(raw)!=expected: raise ValueError("whole original pin differs")
    return raw

def read(path, expected, cap):
    fd=os.open(path,os.O_RDONLY|os.O_NOFOLLOW|os.O_CLOEXEC)
    try:
        before=os.fstat(fd)
        if not stat.S_ISREG(before.st_mode) or before.st_size>cap:
            raise ValueError("bounded regular original input")
        with os.fdopen(fd,"rb",closefd=False) as stream: raw=stream.read(cap+1)
        after=os.fstat(fd)
        if (before.st_dev,before.st_ino,before.st_size,before.st_mtime_ns,before.st_ctime_ns)!=(after.st_dev,after.st_ino,after.st_size,after.st_mtime_ns,after.st_ctime_ns):
            raise ValueError("input changed during complete read")
        if len(raw)>cap: raise ValueError("input byte cap")
        return checked(raw,expected)
    finally: os.close(fd)

def archive(raw, *, count=None, total_cap=64<<20, member_cap=16<<20):
    with zipfile.ZipFile(io.BytesIO(raw)) as z:
        infos=z.infolist()
        if (not 0<len(infos)<=512 or (count is not None and len(infos)!=count)
                or len({x.filename for x in infos})!=len(infos)
                or sum(x.file_size for x in infos)>total_cap
                or any(x.is_dir() or x.flag_bits&1 or x.file_size>member_cap
                    or x.filename.startswith("/") or "\\" in x.filename
                    or ".." in Path(x.filename).parts for x in infos)):
            raise ValueError("complete bounded unique ZIP layout")
        # z.read checks CRC of every member, including metadata not interpreted.
        return {x.filename:z.read(x) for x in infos}

def find_original(members, expected):
    matches=[(name,raw) for name,raw in members.items() if pin(raw)==expected]
    if not matches: raise ValueError("frozen original leaf absent")
    first=matches[0][1]
    if any(raw!=first for _,raw in matches): raise ValueError("same-pin ambiguous bytes")
    return first,[name for name,_ in sorted(matches)]

def manifest_archive(raw, manifest_name, *, count=None):
    members=archive(raw,count=count)
    manifest=parsed(members[manifest_name])
    if (type(manifest) is not dict or set(members)!=set(manifest)|{manifest_name}
            or any(type(v) is not dict or set(v)!={"bytes","sha256"} for v in manifest.values())):
        raise ValueError("complete original member manifest")
    for name,expected in manifest.items(): checked(members[name],expected)
    return members

def gunzip_json(raw, cap=16<<20):
    with gzip.GzipFile(fileobj=io.BytesIO(raw)) as stream: decoded=stream.read(cap+1)
    if len(decoded)>cap: raise ValueError("decoded JSON cap")
    return parsed(decoded)

class Store:
    """Own flat result directory; every successfully returned record is fsynced."""
    def __init__(self,root):
        self.root=Path(root);self.root.mkdir(mode=0o700,exist_ok=False)
        self.total=0;self.files={};self._sync(self.root.parent)
    @staticmethod
    def _sync(directory):
        fd=os.open(directory,os.O_RDONLY|os.O_DIRECTORY|os.O_CLOEXEC)
        try: os.fsync(fd)
        finally: os.close(fd)
    def _name(self,name):
        if Path(name).name!=name or name in ("",".",".."): raise ValueError("flat owned record")
        return self.root/name
    def put(self,name,raw):
        path=self._name(name)
        if name in self.files or len(self.files)>=512 or len(raw)>8<<20 or self.total+len(raw)>64<<20:
            raise ValueError("qualification retention cap")
        with path.open("xb") as stream:
            if stream.write(raw)!=len(raw): raise OSError("short qualification record")
            stream.flush();os.fsync(stream.fileno())
        self._sync(self.root)
        if path.read_bytes()!=raw: raise ValueError("record byte readback")
        self.total+=len(raw);self.files[name]=pin(raw)
        return self.files[name]
    def json(self,name,value): return self.put(name,encoded(value))
    def arrays(self,name,**arrays):
        import numpy as np
        stream=io.BytesIO();np.savez_compressed(stream,**arrays)
        return self.put(name,stream.getvalue())
    def append(self,name,value):
        raw=encoded(value);path=self._name(name)
        old=self.files.get(name,dict(bytes=0))
        if len(raw)>65536 or old["bytes"]+len(raw)>16<<20 or self.total+len(raw)>64<<20:
            raise ValueError("bounded returned-oracle journal")
        if name not in self.files and len(self.files)>=512: raise ValueError("file count")
        with path.open("ab" if name in self.files else "xb") as stream:
            if stream.write(raw)!=len(raw): raise OSError("short journal record")
            stream.flush();os.fsync(stream.fileno())
        self._sync(self.root)
        self.total+=len(raw);self.files[name]=dict(bytes=old["bytes"]+len(raw),append_only=True)
        return dict(bytes=len(raw),sha256=hashlib.sha256(raw).hexdigest())
    def finalize_journals(self):
        for name,entry in list(self.files.items()):
            if entry.get("append_only"):
                raw=(self.root/name).read_bytes()
                if len(raw)!=entry["bytes"]: raise ValueError("complete journal length")
                self.files[name]=pin(raw)
