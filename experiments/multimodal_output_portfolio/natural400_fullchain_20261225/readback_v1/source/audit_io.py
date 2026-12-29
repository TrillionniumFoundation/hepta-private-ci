"""Bounded immutable inventory and ZIP verification; never imports scientific modules."""
import hashlib
import json
from pathlib import Path
import time
import zipfile

def json_bytes(raw):
    def pairs(items):
        out={}
        for key,value in items:
            if key in out:raise ValueError("Duplicate JSON key")
            out[key]=value
        return out
    def bad(value):raise ValueError("Nonstandard JSON numeric token: "+value)
    return json.loads(raw,object_pairs_hook=pairs,parse_constant=bad)

class AuditIO:
    def __init__(self,deadline):
        self.deadline=deadline;self.bytes_streamed=0;self.files_streamed=0
        self.zip_members_streamed=0;self.records={};self.stats={}
    def gate(self):
        if time.monotonic()>=self.deadline:raise TimeoutError("Read-only audit work deadline")
    def stream(self,stream):
        digest=hashlib.sha256();size=0
        while True:
            self.gate()
            block=stream.read(1<<20)
            if not block:break
            size+=len(block);self.bytes_streamed+=len(block);digest.update(block)
            if size>8<<30 or self.bytes_streamed>32<<30:
                raise ValueError("Fixed readback I/O byte bound")
        return {"bytes":size,"sha256":digest.hexdigest()}
    def file(self,path):
        self.gate();path=Path(path)
        before=path.stat()
        if path.is_symlink() or not path.is_file() or before.st_nlink!=1 or before.st_size>8<<30:
            raise ValueError("Single-link regular retained file required")
        with path.open("rb") as stream:row=self.stream(stream)
        after=path.stat()
        if (row["bytes"]!=before.st_size or
            (before.st_dev,before.st_ino,before.st_size,before.st_mtime_ns)!=
            (after.st_dev,after.st_ino,after.st_size,after.st_mtime_ns)):
            raise ValueError("Original changed during readback")
        self.files_streamed+=1;self.records[str(path)]=row
        self.stats[str(path)]=(after.st_dev,after.st_ino,after.st_size,after.st_mtime_ns)
        return row
    def read_json(self,path,expected=None):
        path=Path(path);row=self.records.get(str(path))
        if row is None:row=self.file(path)
        if expected is not None and row["sha256"]!=expected:
            raise ValueError("Fixed JSON original identity differs: "+path.name)
        if row["bytes"]>8<<20:raise ValueError("Bounded JSON record required")
        raw=path.read_bytes();self.bytes_streamed+=len(raw);self.gate()
        if len(raw)!=row["bytes"] or hashlib.sha256(raw).hexdigest()!=row["sha256"]:
            raise ValueError("JSON changed after inventory")
        return json_bytes(raw)
    def manifest(self,root,filename,expected_sha,*,exact=True):
        root=Path(root)
        if root.is_symlink() or not root.is_dir() or root.resolve(strict=True)!=root:
            raise ValueError("Canonical original directory required")
        value=self.read_json(root/filename,expected_sha)
        files=value.get("files")
        if type(files) is not dict or not 1<=len(files)<=100000:
            raise ValueError("Bounded manifest file map required")
        if value.get("inventory_errors",[])!=[]:raise ValueError("Original inventory failed")
        for name,wanted in files.items():
            self.gate()
            rel=Path(name)
            if (type(name) is not str or rel.is_absolute() or ".." in rel.parts
                    or str(rel)!=name or name==filename
                    or type(wanted) is not dict or set(wanted)!={"bytes","sha256"}):
                raise ValueError("Unsafe original manifest member")
            path=root/rel
            if path.resolve(strict=True)!=path:
                raise ValueError("Linked original manifest member")
            observed=self.records.get(str(path))
            if observed is None:observed=self.file(path)
            if observed!=wanted:raise ValueError("Original member differs: "+name)
        if exact:
            actual={str(p.relative_to(root)) for p in root.rglob("*") if p.is_file()}
            if actual!=set(files)|{filename}:raise ValueError("Original membership changed")
        return value
    def archive(self,path,root,manifest):
        path,root=Path(path),Path(root)
        archive_record=self.records.get(str(path))
        if archive_record is None:archive_record=self.file(path)
        files=manifest["files"];expected={**files,"FILE_MANIFEST.json":self.records[str(root/"FILE_MANIFEST.json")]}
        with zipfile.ZipFile(path) as archive:
            names=archive.namelist()
            if len(names)!=len(set(names)) or set(names)!=set(expected):
                raise ValueError("ZIP full member inventory differs")
            for name in names:
                info=archive.getinfo(name)
                if info.is_dir() or info.flag_bits&1 or info.file_size!=expected[name]["bytes"]:
                    raise ValueError("ZIP member flags or length differ")
                with archive.open(name) as stream:observed=self.stream(stream)
                self.zip_members_streamed+=1
                if observed!=expected[name]:
                    raise ValueError("ZIP original content differs: "+name)
        return {"file":archive_record,"payload_files":len(files),"members":len(expected),
                "all_member_SHA_and_EOF_CRC":True,"duplicate_members":False}
    def unchanged(self):
        for name,wanted in self.stats.items():
            self.gate();path=Path(name);stat=path.stat()
            if path.is_symlink() or (stat.st_dev,stat.st_ino,stat.st_size,stat.st_mtime_ns)!=wanted:
                raise ValueError("Original file identity changed during complete audit")
        return {"files":len(self.stats),"unchanged_stat_bindings":True}
    def counters(self):
        return {"streamed_file_archive_JSON_bytes":self.bytes_streamed,
                "regular_files_streamed":self.files_streamed,
                "zip_members_streamed":self.zip_members_streamed,
                "frame_scanner_and_typed_reader_internal_reads_not_in_this_byte_counter":True}
