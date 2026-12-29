"""Create-only returned-value retention for this small fixed qualification.

Alias references are expanded; cycles are rejected, never executed via pickle.
A complete return is acknowledged only after full write, fsync and readback.
OS/disk failures can leave a prefix and do not acquire successful-return status.
"""
import base64
import dataclasses
from fractions import Fraction as Q
import hashlib
import io
import json
import math
import os
from pathlib import Path
import re
import struct
import time
from checked_io import write_all,write_bytes,write_json

RAW_CAP=128<<20
RECORD_CAP=16<<20
ADMIN_RESERVE=1<<20
CLASSES={
 ("head_edit_contracts","FeatureRow"),("head_edit_contracts","SparseRow"),
 ("head_edit_contracts","QP"),("head_quantization","Cell"),
 ("head_atanh_enclosure","AtanhEnclosure"),("head_edit_certificates","Solution"),
 ("head_edit_certificates","Farkas"),("dyadic_intervals","Interval"),
 ("natural400_heads","HeadOwner"),("natural400_heads","HeadTape"),
 ("natural400_media","ObservedPacket"),("memory_codec","Memory")}


def plain(value):
    nodes=[0];active=set()
    def encode(x):
        nodes[0]+=1
        if nodes[0]>250000:raise ValueError("Declared serialization node limit")
        if x is None or type(x) in (str,int,bool):return x
        if type(x) is float:return {"float_hex":x.hex(),"f64le_hex":struct.pack("<d",x).hex()}
        if type(x) is Q:return {"fraction_numerator":str(x.numerator),
                                "fraction_denominator":str(x.denominator)}
        if type(x) is bytes:return {"bytes_hex":x.hex(),"length":len(x),
                                   "sha256":hashlib.sha256(x).hexdigest()}
        if type(x).__module__=="numpy" and type(x).__name__=="ndarray":
            import numpy as np
            if type(x) is not np.ndarray or x.dtype.hasobject:
                raise TypeError("Only non-object ndarray returns")
            buffer=io.BytesIO();np.save(buffer,x,allow_pickle=False);raw=buffer.getvalue()
            if len(raw)>RECORD_CAP:raise ValueError("Returned array payload cap")
            return {"npy_base64":base64.b64encode(raw).decode("ascii"),
                    "bytes":len(raw),"sha256":hashlib.sha256(raw).hexdigest(),
                    "dtype":x.dtype.str,"shape":list(x.shape)}
        identity=id(x)
        if identity in active:raise ValueError("Cycles are outside this fixed return layout")
        active.add(identity)
        try:
            if type(x) is tuple:return {"tuple":[encode(v) for v in x]}
            if type(x) is list:return [encode(v) for v in x]
            if type(x) is dict:
                if any(type(k) is not str for k in x):raise TypeError("String record keys required")
                return {k:encode(v) for k,v in x.items()}
            cls=(type(x).__module__,type(x).__name__)
            if cls in CLASSES and dataclasses.is_dataclass(x):
                return {"dataclass":list(cls),"fields":{
                    field.name:encode(getattr(x,field.name)) for field in dataclasses.fields(x)}}
            raise TypeError("Unsupported returned type: "+repr(cls))
        finally:active.remove(identity)
    return encode(value)


def raw_json(value):
    return (json.dumps(value,sort_keys=True,separators=(",",":"),allow_nan=False)+"\n").encode()


class Store:
    def __init__(self,root,seconds=60):
        self.root=Path(root)
        self.root.mkdir(mode=0o700,parents=False,exist_ok=False)
        (self.root/"returns").mkdir()
        self.start=time.monotonic();self.seconds=seconds;self.bytes=0;self.sequence=0
        self.calls={"attempted":0,"returned":0,"retained":0,"raised":0}
        self.cases=[];self.capture_names=[];self.closed=False
        self.fd=os.open(self.root/"events.jsonl",os.O_WRONLY|os.O_CREAT|os.O_EXCL,0o600)
    def check_before(self):
        if self.closed:raise RuntimeError("Store is closed")
        if time.monotonic()-self.start>=self.seconds:
            raise TimeoutError("Cooperative qualification boundary")
        if self.bytes+RECORD_CAP+ADMIN_RESERVE>RAW_CAP:
            raise RuntimeError("No complete-return reserve remains")
    def event(self,tag,data):
        value={"sequence":self.sequence,"tag":tag,"data":plain(data)}
        raw=raw_json(value)
        if len(raw)>RECORD_CAP or self.bytes+len(raw)>RAW_CAP+ADMIN_RESERVE:
            raise RuntimeError("Event record limit")
        write_all(self.fd,raw);os.fsync(self.fd)
        self.bytes+=len(raw);self.sequence+=1
    def capture(self,name,value):
        if type(name) is not str or not re.fullmatch(r"[A-Za-z0-9_.-]{1,160}",name):
            raise ValueError("Bounded capture name")
        # Serialize immediately; no event/quota check can preempt this returned value.
        raw=raw_json({"schema":"head-edit-return.v1","name":name,"value":plain(value)})
        if len(raw)>RECORD_CAP or self.bytes+len(raw)>RAW_CAP:
            raise RuntimeError("Completed return exceeds its declared retention layout/cap")
        path=self.root/"returns"/("%04d_%s.json"%(len(self.capture_names),name))
        write_bytes(path,raw)
        self.bytes+=len(raw);self.capture_names.append(name)
        return {"path":str(path.relative_to(self.root)),"bytes":len(raw),
                "sha256":hashlib.sha256(raw).hexdigest()}
    def call(self,name,fn):
        self.check_before()
        self.event("call_intent",{"name":name,"calls":dict(self.calls)})
        self.calls["attempted"]+=1
        try:value=fn()
        except BaseException as error:
            self.calls["raised"]+=1
            self.event("call_raised",{"name":name,"type":type(error).__name__,
                                     "message":str(error),"calls":dict(self.calls)})
            raise
        self.calls["returned"]+=1
        try:locator=self.capture(name,value)
        except BaseException as error:
            self.event("returned_but_unretained",{"name":name,"type":type(error).__name__,
                         "message":str(error),"calls":dict(self.calls)})
            raise
        self.calls["retained"]+=1
        self.event("call_retained",{"name":name,"locator":locator,"calls":dict(self.calls)})
        return value
    def passed(self,name):
        if name in self.cases:raise ValueError("Duplicate qualification case")
        self.cases.append(name)
        self.event("case_passed",{"name":name,"actual_count":len(self.cases)})
    def refusal(self,name,fn,expected,diagnostics=None):
        self.check_before()
        self.event("refusal_intent",{"name":name,"expected":[t.__name__ for t in expected]})
        self.calls["attempted"]+=1
        try:value=fn()
        except BaseException as error:
            self.calls["raised"]+=1
            record={"name":name,"type":type(error).__name__,"message":str(error),
                    "matched":type(error) in expected,"calls":dict(self.calls),
                    "diagnostics":None if diagnostics is None else diagnostics()}
            self.capture("refusal_"+name,record)
            if type(error) not in expected:raise
            self.passed("refusal_"+name)
            return
        self.calls["returned"]+=1
        self.capture("unexpected_return_"+name,value)
        self.calls["retained"]+=1
        raise AssertionError("Expected refusal returned normally: "+name)
    def close(self):
        if self.closed:raise RuntimeError("Store already closed")
        errors=[]
        try:
            self.event("journal_close",{"calls":dict(self.calls),"cases":list(self.cases),
                       "return_names":list(self.capture_names),"bytes_before_close":self.bytes})
        except BaseException as error:
            errors.append({"phase":"close_event","error":repr(error)})
        self.closed=True
        try:os.close(self.fd)
        except BaseException as error:
            errors.append({"phase":"close_fd","error":repr(error)})
        if errors:
            try:write_json(self.root/"CLOSE_FAILURE.json",{"errors":errors})
            except BaseException as error:
                errors.append({"phase":"close_failure_retention","error":repr(error)})
            raise RuntimeError(json.dumps(errors,sort_keys=True))
        journal=self.root/"events.jsonl"
        raw=journal.read_bytes()
        close={"closed":True,"events":self.sequence,"calls":dict(self.calls),
               "cases":list(self.cases),"bytes":self.bytes,"journal_sha256":hashlib.sha256(raw).hexdigest()}
        write_json(self.root/"JOURNAL_CLOSE.json",close)
        return close
