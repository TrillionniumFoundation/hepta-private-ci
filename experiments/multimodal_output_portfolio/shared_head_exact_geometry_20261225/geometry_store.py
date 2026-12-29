"""Create-only write-all geometry originals, with bounded hexadecimal rational records."""
from dataclasses import fields, is_dataclass
from fractions import Fraction
import json
import math
import os
from pathlib import Path
from checked_io import write_all, write_bytes

RAW_CAP = 64 << 20


def plain(value):
    if type(value) is Fraction:
        return {"numerator_hex":format(value.numerator,"x"),"denominator_hex":format(value.denominator,"x")}
    if is_dataclass(value):
        return {"type":type(value).__name__,**{x.name:plain(getattr(value,x.name)) for x in fields(value)}}
    if type(value) is dict:
        return {str(k):plain(v) for k,v in value.items()}
    if type(value) in (tuple,list):
        return [plain(v) for v in value]
    if value is None or type(value) in (str,int,bool):
        return value
    if type(value) is float and math.isfinite(value):
        return value
    raise TypeError("Unsupported result value: "+type(value).__name__)


def encoded(value):
    return (json.dumps(plain(value),sort_keys=True,ensure_ascii=False,allow_nan=False)+"\n").encode()


class Store:
    def __init__(self, root):
        self.root=Path(root);self.root.mkdir(parents=True,exist_ok=False)
        self.sequence=0;self.bytes=0
        self.fd=os.open(self.root/"journal.jsonl",os.O_WRONLY|os.O_CREAT|os.O_EXCL,0o600)

    def admitted(self, raw):
        if self.bytes+len(raw)>RAW_CAP:
            raise RuntimeError("Declared retained-prefix byte cap")

    def event(self, event_name, **fields):
        raw=encoded({"sequence":self.sequence,"event":event_name,"fields":fields})
        self.admitted(raw)
        write_all(self.fd,raw);os.fsync(self.fd)
        self.sequence+=1;self.bytes+=len(raw)

    def save(self, name, value):
        path=self.root/name
        if Path(name).is_absolute() or ".." in Path(name).parts:
            raise ValueError("Relative retained result name")
        raw=encoded(value);self.admitted(raw)
        path.parent.mkdir(parents=True,exist_ok=True)
        write_bytes(path,raw);self.bytes+=len(raw)

    def raw(self,name,raw):
        path=self.root/name
        if type(raw) is not bytes or Path(name).is_absolute() or ".." in Path(name).parts:
            raise ValueError("Relative immutable raw input")
        self.admitted(raw);path.parent.mkdir(parents=True,exist_ok=True)
        write_bytes(path,raw);self.bytes+=len(raw)

    def close(self):
        error=None
        try:os.fsync(self.fd)
        except BaseException as caught:error=caught
        try:os.close(self.fd)
        except BaseException:
            if error is None:raise
        if error is not None:raise error
