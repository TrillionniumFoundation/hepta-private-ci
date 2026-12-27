"""Create-only bounded raw evidence for the one residual597 execution."""
import hashlib
import json
import os
from fractions import Fraction
from pathlib import Path

MIB = 1048576
MAX_TOTAL = 10*MIB - 65536  # reserve for one bounded emergency failure receipt
MAX_FILE = MIB
MAX_ROW = 12*1024
PER_PAGE = 24

def need(ok, message):
    if not ok:
        raise ValueError(message)

def pin(raw):
    return {"bytes":len(raw),"sha256":hashlib.sha256(raw).hexdigest()}

def default(value):
    if type(value) is Fraction:
        need(value.numerator.bit_length() <= 4096 and value.denominator.bit_length() <= 4096,
             "bounded exact rational, no truncation")
        # Full signed hexadecimal integers, not rounded decimal approximations.
        return {"numerator_hex":hex(value.numerator),"denominator_hex":hex(value.denominator)}
    raise TypeError(type(value).__name__)

def encoded(value):
    return (json.dumps(value,sort_keys=True,separators=(",",":"),allow_nan=False,
                       default=default)+"\n").encode()

def allowed_names():
    names={"STARTED.json","BEFORE_READBACK.json","AFTER_READBACK.json","INPUT_BINDING.json",
           "PREFLIGHT_PROFILE.json","FENV_SAMPLES.jsonl","EVENTS.jsonl",
           "SCALE_SELECTION.json","RESIDUAL_MODEL.json","CONTROL_MODEL.json",
           "RESIDUAL_PARAMETERS.f64le","CONTROL_PARAMETERS.f64le",
           "PREPASS_TRACE171.f64le","PREPASS_GATES.f64le",
           "CONTROL_TRACE171.f64le","CONTROL_Q6.f64le","CONTROL_ACTIONS.u8",
           "CANDIDATE_TRACE171.f64le","CANDIDATE_Q6.f64le","CANDIDATE_ACTIONS.u8",
           "GATE_QUALIFICATION_SUMMARY.json","PAIRED_SUMMARY.json",
           "RESULT.json","FAILURE.json","OUTPUT_MANIFEST.json"}
    names.update("GATE_BOUND_"+str(i).zfill(2)+".jsonl" for i in range(25))
    names.update("PAIRED_ROWS_"+str(i).zfill(2)+".jsonl" for i in range(25))
    return names

class Evidence:
    def __init__(self, root):
        self.root=Path(root);self.total=0;self.streams={};self.records={};self.poisoned=False
        self.completed_rows={"GATE_BOUND":0,"PAIRED_ROWS":0}
        self.allowed=allowed_names()
    def _name(self,name):
        need(type(name) is str and name in self.allowed, "declared artifact basename")
        return self.root/name
    def start(self,name):
        need(not self.poisoned and name not in self.records and name not in self.streams,
             "unpoisoned create-only evidence")
        fd=os.open(self._name(name),os.O_CREAT|os.O_EXCL|os.O_WRONLY|os.O_NOFOLLOW,0o600)
        self.streams[name]={"fd":fd,"bytes":0}
    def append(self,name,raw,sync=False):
        need(type(raw) is bytes and not self.poisoned and name in self.streams,"live raw stream")
        state=self.streams[name]
        need(state["bytes"]+len(raw)<=MAX_FILE and self.total+len(raw)<=MAX_TOTAL,
             "complete incoming record fits frozen byte caps")
        try:
            view=memoryview(raw)
            while view:
                n=os.write(state["fd"],view)
                need(n>0,"positive byte-write progress")
                state["bytes"]+=n;self.total+=n;view=view[n:]
            if sync:os.fsync(state["fd"])
        except BaseException:
            self.poisoned=True
            raise
    def finish(self,name):
        need(name in self.streams and not self.poisoned,"complete unpoisoned stream")
        state=self.streams[name]
        try:
            os.fsync(state["fd"]);os.close(state["fd"]);state["fd"]=None
            raw=(self.root/name).read_bytes()
            need(len(raw)==state["bytes"],"complete output readback")
            self.records[name]={"name":name,**pin(raw)}
            del self.streams[name]
            return self.records[name]
        except BaseException:
            self.poisoned=True
            raise
    def save(self,name,raw):
        self.start(name);self.append(name,raw);return self.finish(name)
    def json(self,name,value):
        return self.save(name,encoded(value))
    def row(self,kind,index,value):
        need(kind in self.completed_rows and index==self.completed_rows[kind] and index<597,
             "complete increasing row sequence")
        raw=encoded(value)
        cap=MAX_ROW if kind=="GATE_BOUND" else 1024
        need(len(raw)<=cap,"newline, quotes and full rational included")
        name=kind+"_"+str(index//PER_PAGE).zfill(2)+".jsonl"
        if index%PER_PAGE==0:self.start(name)
        self.append(name,raw)
        self.completed_rows[kind]+=1
        if self.completed_rows[kind]%PER_PAGE==0 or index==596:self.finish(name)
    def event(self,stage,data):
        name="EVENTS.jsonl"
        if name not in self.streams:self.start(name)
        raw=encoded({"stage":stage,"data":data})
        need(len(raw)<=16*1024,"bounded stage event")
        self.append(name,raw,True)
    def fenv(self,sample):
        name="FENV_SAMPLES.jsonl"
        if name not in self.streams:self.start(name)
        self.append(name,encoded(sample),True)
    def sync_streams(self,names):
        need(not self.poisoned,"unpoisoned checkpoint")
        try:
            for name in names:os.fsync(self.streams[name]["fd"])
        except BaseException:
            self.poisoned=True
            raise
    def readback(self,name,expected):
        need(name in self.records and not self.poisoned,"completed own artifact")
        raw=(self.root/name).read_bytes()
        need(pin(raw)=={k:self.records[name][k] for k in ("bytes","sha256")}
             and raw==expected,"original serialized bytes loaded without change")
        return raw
    def close_all(self):
        partial=[]
        for name,state in list(self.streams.items()):
            error=None
            try:
                if state["fd"] is not None:
                    os.fsync(state["fd"]);os.close(state["fd"]);state["fd"]=None
                raw=(self.root/name).read_bytes()
                partial.append({"name":name,**pin(raw),"tracked_bytes":state["bytes"],
                                "complete_artifact_claimed":False,"poisoned":self.poisoned})
            except BaseException as exc:
                error=type(exc).__name__+":"+str(exc)
                partial.append({"name":name,"tracked_bytes":state["bytes"],
                                "complete_artifact_claimed":False,"error":error})
                self.poisoned=True
            finally:
                if state["fd"] is not None:
                    try:os.close(state["fd"])
                    except OSError:pass
                del self.streams[name]
        return partial

