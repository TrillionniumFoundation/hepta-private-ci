"""Source only: create-only bounded evidence and an explicit dynamic preparation registry."""
import gzip
import hashlib
import json
import os
from pathlib import Path
from margin_certificate import need



def encoded(value):
    return (json.dumps(value,sort_keys=True,separators=(",",":"),allow_nan=False)+"\n").encode()


def ordinary_relative(name):
    path=Path(name)
    need(type(name) is str and name and not path.is_absolute()
         and all(part not in ("",".","..") for part in path.parts)
         and str(path)==name, "canonical_relative_output")
    return path


class Output:
    def __init__(self,root,checkpoint,total=1<<28):
        self.root,self.checkpoint=Path(root),checkpoint
        need(self.root.is_absolute() and self.root.resolve(strict=True)==self.root, "ordinary_output_root")
        self.limit,self.reserved=total,0
        self.files,self.streams,self.records,self.raw,self.errors={},{},{},{},[]
        self.attempts=[]

    def reserve_bytes(self,name,amount,kind):
        self.checkpoint()
        need(type(amount) is int and amount>=0 and self.reserved+amount<=self.limit,
             "output_reserved_before_write")
        self.reserved+=amount
        row=dict(index=len(self.attempts),name=name,kind=kind,reserved=amount,returned=False)
        self.attempts.append(row)
        return row

    def json(self,name,value):
        raw=encoded(value)
        need(len(raw)<=1<<24, "bounded_JSON")
        path=self.root/ordinary_relative(name)
        need(name not in self.files and name not in self.streams and not path.exists(), "one_output_name")
        row=self.reserve_bytes(name,len(raw),"JSON")
        created=False
        try:
            path.parent.mkdir(parents=True,exist_ok=True)
            with path.open("xb") as stream:
                created=True
                stream.write(raw);stream.flush();os.fsync(stream.fileno())
            observed=path.read_bytes()
            need(observed==raw, "JSON_complete_byte_readback")
            self.files[name]=dict(bytes=len(raw),sha256=hashlib.sha256(raw).hexdigest())
            row["returned"]=True
            self.checkpoint()
        except BaseException as error:
            row["failure"]=dict(type=type(error).__name__,message=str(error))
            self.errors.append(dict(name=name,**row["failure"]))
            raise
        finally:
            row["actual_file_bytes"]=path.stat().st_size if created else 0

    def append(self,name,value):
        raw=encoded(value)
        need(name.endswith(".jsonl.gz") and len(raw)<=1<<23
             and self.raw.get(name,0)+len(raw)<=1<<27, "bounded_stream_line")
        row=self.reserve_bytes(name,2*len(raw)+1024,"gzip_line")
        path=self.root/ordinary_relative(name)
        try:
            if name not in self.streams:
                need(name not in self.files, "closed_stream_not_reopened")
                path.parent.mkdir(parents=True,exist_ok=True)
                base=path.open("xb")
                self.streams[name]=(base,gzip.GzipFile(filename="",mode="wb",fileobj=base,mtime=0))
                self.records[name]=self.raw[name]=0
            self.raw[name]+=len(raw)
            base,stream=self.streams[name]
            stream.write(raw);stream.flush();base.flush();os.fsync(base.fileno())
            self.records[name]+=1
            row["returned"]=True
            self.checkpoint()
        except BaseException as error:
            row["failure"]=dict(type=type(error).__name__,message=str(error))
            self.errors.append(dict(name=name,**row["failure"]))
            raise
        finally:
            row["actual_file_bytes"]=path.stat().st_size if path.exists() else 0

    def close(self):
        failures=[]
        for name,(base,stream) in list(self.streams.items()):
            try:
                stream.close();base.flush();os.fsync(base.fileno());base.close()
                raw=(self.root/name).read_bytes()
                need(len(raw)<=1<<27, "closed_stream_cap")
                self.files[name]=dict(bytes=len(raw),sha256=hashlib.sha256(raw).hexdigest())
                del self.streams[name]
            except BaseException as error:
                entry=dict(file=name,type=type(error).__name__,message=str(error))
                self.errors.append(entry);failures.append(entry)
        if failures:
            raise RuntimeError("one_or_more_evidence_streams_failed_to_close")

    def report(self):
        actual={}
        for path in sorted(self.root.rglob("*")):
            need(not path.is_symlink() and (path.is_file() or path.is_dir()), "ordinary_output_inventory")
            if path.is_file():
                actual[str(path.relative_to(self.root))]=path.stat().st_size
        return dict(files=dict(self.files),actual_file_bytes=actual,
            actual_total_bytes=sum(actual.values()),reserved_upper_bytes=self.reserved,
            records_written=dict(self.records),raw_reserved_bytes=dict(self.raw),
            open_streams=sorted(self.streams),errors=list(self.errors),attempts=list(self.attempts),
            caps=dict(total=self.limit,json=1<<24,line=1<<23,stream_raw=1<<27))
