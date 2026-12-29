"""Create-only durable scientific records. No retry or overwrite path."""
from decimal import Decimal
from fractions import Fraction
import hashlib
import json
import os
from pathlib import Path
import time

def json_default(value):
    if isinstance(value, Decimal):
        if not value.is_finite():
            return {"decimal_nonfinite":str(value)}
        return str(value)
    if isinstance(value, Fraction):
        return {"numerator":value.numerator,"denominator":value.denominator}
    raise TypeError(type(value).__name__)

def encode(value):
    return (json.dumps(value,sort_keys=True,indent=2,ensure_ascii=False,
                       allow_nan=False,default=json_default)+"\n").encode("utf-8")

def raw_write(path, data):
    path=Path(path)
    path.parent.mkdir(parents=True,exist_ok=True)
    with path.open("xb") as stream:
        stream.write(data)
        stream.flush()
        os.fsync(stream.fileno())
    directory=os.open(path.parent,os.O_RDONLY)
    try:
        os.fsync(directory)
    finally:
        os.close(directory)
    return {"path":str(path),"bytes":len(data),"sha256":hashlib.sha256(data).hexdigest()}

class Recorder:
    def __init__(self, output):
        self.root=Path(output)
        self.root.mkdir(parents=True,exist_ok=False)
        self.last=None
        self.rows=[]
        self.started_ns=time.monotonic_ns()
    def write(self, relative, value):
        path=Path(relative)
        if path.is_absolute() or ".." in path.parts:
            raise ValueError("unsafe artifact relative name")
        record=raw_write(self.root/path,encode(value))
        record["path"]=path.as_posix()
        self.last={"artifact":record,"value":value}
        return record
    def journal(self, stage, detail):
        row={"stage":stage,"elapsed_ns":time.monotonic_ns()-self.started_ns,"detail":detail}
        data=(json.dumps(row,sort_keys=True,allow_nan=False,default=json_default)+"\n").encode()
        with (self.root/"JOURNAL.jsonl").open("ab") as stream:
            stream.write(data);stream.flush();os.fsync(stream.fileno())
    def require(self, condition, name):
        if not condition:
            raise ValueError(name)
    def failure(self, error, counts, numeric_current=None):
        return self.write("FAILURE_CURRENT.json",{
            "status":"failed","error_type":type(error).__name__,"message":str(error),
            "last_saved":self.last,"actual_call_counts":counts,"current_numeric_state":numeric_current,
            "elapsed_ns":time.monotonic_ns()-self.started_ns})
    def seal(self):
        members=[]
        for path in sorted(self.root.rglob("*")):
            if not path.is_file():
                continue
            if path.name=="MANIFEST.json":
                raise ValueError("manifest already exists")
            data=path.read_bytes()
            members.append({"path":path.relative_to(self.root).as_posix(),
                            "bytes":len(data),"sha256":hashlib.sha256(data).hexdigest()})
        raw_write(self.root/"MANIFEST.json",encode({
            "schema":"hepta-frozen-first-passage-science-artifacts-v1",
            "payload_files":len(members),"files":members}))
