"""Durable new readback evidence; existing inputs are never rewritten."""
from collections import Counter
import hashlib
import json
from pathlib import Path
import re
import time
from checked_io import write_bytes
from outer_support import record
from selector_store import encode,decode

class Evidence:
    def __init__(self,root,deadline):
        self.root=Path(root);self.root.mkdir(parents=True,exist_ok=False)
        (self.root/"raw").mkdir();(self.root/"events").mkdir()
        self.deadline=deadline;self.attempted=self.completed=0
        self.bytes=0;self.files={};self.labels=Counter();self.pending=None;self.closed=False
    def gate(self):
        if self.closed:raise RuntimeError("Closed evidence writer")
        if time.monotonic()>=self.deadline:raise TimeoutError("Readback cooperative deadline")
    def _raw(self,raw):
        if len(raw)>8<<20:raise ValueError("One exact raw evidence bound")
        digest=hashlib.sha256(raw).hexdigest();name="raw/"+digest+".bin"
        wanted={"bytes":len(raw),"sha256":digest}
        if name in self.files:
            if record(self.root/name)!=wanted:raise OSError("Retained original bytes changed")
        else:
            if self.bytes+len(raw)>48<<20:raise ValueError("Complete new evidence byte bound")
            write_bytes(self.root/name,raw)
            if record(self.root/name)!=wanted:raise OSError("Complete raw readback differs")
            self.files[name]=wanted;self.bytes+=len(raw)
        return {"original_bytes_file":name,**wanted}
    def _prepare(self,value,depth=0):
        if depth>64:raise ValueError("Evidence nesting bound")
        if type(value) is bytes:return self._raw(value)
        if type(value) is tuple:return tuple(self._prepare(v,depth+1) for v in value)
        if type(value) is list:return [self._prepare(v,depth+1) for v in value]
        if type(value) is dict:return {k:self._prepare(v,depth+1) for k,v in value.items()}
        return value
    def retain(self,label,value):
        self.gate();self.attempted+=1
        if (self.attempted>512 or type(label) is not str
            or re.fullmatch("[a-z_]{1,64}",label) is None):
            raise ValueError("Evidence count/label bound")
        self.pending={"ordinal":self.attempted,"label":label,"all_completed_files":len(self.files)}
        typed=encode(self._prepare(value))
        row={"schema":"natural400.all-nine.readback-original.v1",
             "ordinal":self.attempted,"label":label,"value":typed}
        raw=(json.dumps(row,sort_keys=True,separators=(",",":"),allow_nan=False)+"\n").encode()
        name="events/%04d_%s.json"%(self.attempted,label)
        if len(raw)>2<<20 or self.bytes+len(raw)>48<<20:
            raise ValueError("Evidence metadata/aggregate bound")
        wanted={"bytes":len(raw),"sha256":hashlib.sha256(raw).hexdigest()}
        self.pending.update(file=name,expected=wanted)
        write_bytes(self.root/name,raw)
        if record(self.root/name)!=wanted:raise OSError("Complete event readback differs")
        self.files[name]=wanted;self.bytes+=len(raw)
        self.completed+=1;self.labels[label]+=1;self.pending=None
        return name
    def status(self):
        return {"attempted":self.attempted,"completed":self.completed,"bytes":self.bytes,
            "labels":dict(self.labels),"pending":self.pending,"closed":self.closed}
    def readback(self):
        self.gate()
        if self.pending is not None or self.attempted!=self.completed:
            raise ValueError("Incomplete readback originals")
        actual={str(p.relative_to(self.root)) for p in self.root.rglob("*") if p.is_file()}
        if actual!=set(self.files):raise ValueError("Complete new evidence membership")
        for name,wanted in self.files.items():
            self.gate()
            if record(self.root/name)!=wanted:raise OSError("New original changed")
            if name.startswith("events/"):
                row=json.loads((self.root/name).read_bytes())
                if encode(decode(row["value"]))!=row["value"]:
                    raise ValueError("Complete scalar-container decode differs")
        return {"complete":True,"files":dict(self.files),"events":self.completed,
                "original_models_or_selector_replayed":False}
    def close(self):
        self.closed=True
        if self.pending is not None:raise OSError("An incomplete event prefix remains")
