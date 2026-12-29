"""Bounded append-only original words. No scientific arithmetic is changed."""
import dataclasses
import hashlib
import json
import os
from pathlib import Path
import struct
import time
import traceback

MAGIC=b"WALSHR1\n"
HEADER=struct.Struct("<8sQQ32s32s")
TOTAL_CAP=124<<20
DATA_CAP=120<<20
MAX_FRAME=16<<20
MAX_EVENTS=4096
MAX_NODES=20000
MAX_ARRAYS=4096
MAX_DEPTH=48

def jbytes(v):
    return (json.dumps(v,sort_keys=True,separators=(",",":"),allow_nan=False)+"\n").encode()

class StorageBudget:
    """Original files, separately counted writes/high-water size and rejections."""
    def __init__(self,root):
        self.root=Path(root).resolve()
        self.sizes={}
        self.actual_write_bytes=0
        self.requested_write_bytes=0
        self.rejected_writes=0
        self.reservations=0
    def key(self,path):
        p=Path(path).resolve()
        if p!=self.root and self.root not in p.parents:
            raise ValueError("Output path is outside the declared output root")
        if any(v.is_symlink() for v in (p,*p.parents)):
            raise ValueError("Output link")
        return str(p)
    def check(self,path,end,*,final=False):
        key=self.key(path)
        if type(end) is not int or end<0:raise ValueError("Nonnegative output extent")
        delta=max(0,end-self.sizes.get(key,0))
        limit=TOTAL_CAP if final else DATA_CAP
        if sum(self.sizes.values())+delta>limit:
            self.rejected_writes+=1
            raise OSError("Declared original-output aggregate byte gate")
        self.reservations+=1
        return key
    def wrote(self,key,end,n):
        self.sizes[key]=max(end,self.sizes.get(key,0))
        self.actual_write_bytes+=n
    def write_bytes(self,path,raw,*,final=False):
        path=Path(path);key=self.check(path,len(raw),final=final)
        path.parent.mkdir(parents=True,exist_ok=True)
        fd=os.open(path,os.O_WRONLY|os.O_CREAT|os.O_EXCL,0o600)
        first=None;offset=0
        try:
            while offset<len(raw):
                self.requested_write_bytes+=len(raw)-offset
                n=os.write(fd,memoryview(raw)[offset:])
                if type(n) is not int or not 0<n<=len(raw)-offset:
                    raise OSError("Original write made no progress")
                offset+=n;self.wrote(key,offset,n)
            os.fsync(fd)
        except BaseException as exc:first=exc
        finally:
            try:os.close(fd)
            except BaseException as exc:
                if first is None:first=exc
        if first is not None:raise first
        if path.read_bytes()!=raw:raise OSError("Complete original-file readback")
        return {"bytes":len(raw),"sha256":hashlib.sha256(raw).hexdigest()}
    def save(self,path,value,*,final=False):
        return self.write_bytes(path,(json.dumps(value,sort_keys=True,indent=2,
                   allow_nan=False)+"\n").encode(),final=final)
    def record(self):
        return {"high_water_original_bytes":sum(self.sizes.values()),
          "actual_write_bytes_including_rewrites":self.actual_write_bytes,
          "requested_write_bytes_including_short_write_retries":self.requested_write_bytes,
          "rejected_write_attempts":self.rejected_writes,"reservations":self.reservations,
          "data_cap":DATA_CAP,"final_total_cap":TOTAL_CAP,"files":dict(self.sizes)}

class QuotaFile:
    """Bound ZipFile seeks/rewrites; write-all before returning byte count."""
    def __init__(self,file,budget):
        self.file=file;self.budget=budget;self.path=Path(file.name)
    def write(self,raw):
        self.file.flush()
        start=self.file.tell();view=memoryview(raw);size=len(view)
        key=self.budget.check(self.path,start+size)
        fd=self.file.fileno();os.lseek(fd,start,os.SEEK_SET)
        offset=0
        while offset<size:
            self.budget.requested_write_bytes+=size-offset
            n=os.write(fd,view[offset:])
            if type(n) is not int or not 0<n<=size-offset:
                raise OSError("NPZ original write made no progress")
            offset+=n;self.budget.wrote(key,start+offset,n)
        self.file.seek(start+size)
        return size
    def __getattr__(self,name):
        return getattr(self.file,name)

class Typed:
    def __init__(self,np):
        self.np=np;self.nodes=0;self.arrays=[];self.binary=[];self.offset=0;self.seen={}
    def pack(self,value,depth=0):
        self.nodes+=1
        if self.nodes>MAX_NODES or depth>MAX_DEPTH:
            raise ValueError("Bounded original typed graph")
        if value is None or type(value) in (str,bool,int):
            return value
        if type(value) is float:
            return {"float64_le":struct.pack("<d",value).hex()}
        if isinstance(value,self.np.generic):
            a=self.np.asarray(value)
            return {"numpy_scalar_dtype":a.dtype.str,"bytes_hex":a.tobytes().hex()}
        typ=type(value)
        if typ not in (dict,list,tuple,self.np.ndarray) and not dataclasses.is_dataclass(value):
            raise TypeError("Unsupported original type: "+typ.__module__+"."+typ.__qualname__)
        key=id(value)
        if key in self.seen:return {"ref":self.seen[key]}
        identity=len(self.seen);self.seen[key]=identity
        if typ is self.np.ndarray:
            if value.dtype.hasobject or len(self.arrays)>=MAX_ARRAYS:
                raise ValueError("Bounded nonobject original array")
            raw=value.tobytes(order="C")
            if self.offset+len(raw)>MAX_FRAME:raise ValueError("Original-frame byte bound")
            row={"id":identity,"index":len(self.arrays),"dtype":value.dtype.str,
                 "shape":list(value.shape),"order":"C","offset":self.offset,"bytes":len(raw),
                 "sha256":hashlib.sha256(raw).hexdigest()}
            self.arrays.append(row);self.binary.append(raw);self.offset+=len(raw)
            return {"array":row}
        if typ in (tuple,list):
            return {"id":identity,"kind":typ.__name__,
                    "items":[self.pack(v,depth+1) for v in value]}
        if typ is dict:
            return {"id":identity,"kind":"dict",
                    "items":[[self.pack(k,depth+1),self.pack(v,depth+1)] for k,v in value.items()]}
        allowed={"initial_walsh_field.Owner","initial_walsh_field.Tape",
          "natural400_input.Weights","natural400_input.Tape",
          "qvi_batch.State","qvi_batch.Step","qvi_batch.Rollout"}
        name=typ.__module__+"."+typ.__qualname__
        if name not in allowed:raise TypeError("Undeclared original dataclass: "+name)
        return {"id":identity,"kind":name,
          "fields":[[field.name,self.pack(getattr(value,field.name),depth+1)]
                    for field in dataclasses.fields(value)]}

class Recorder:
    def __init__(self,root,np,budget,deadline):
        self.root=Path(root);self.np=np;self.budget=budget;self.deadline=deadline
        self.path=self.root/"API_RECORDS.original.bin"
        self.fd=os.open(self.path,os.O_RDWR|os.O_CREAT|os.O_EXCL,0o600)
        self.offset=0;self.events=0;self.event_attempts=0;self.call_id=0
        self.by_role={};self.open_calls={};self.failures=[];self.unknown_tail=False
    def check(self):
        if time.monotonic()>self.deadline:raise TimeoutError("Science cooperative deadline")
    def capture(self,role,phase,value,call_id=None):
        self.event_attempts+=1
        if self.event_attempts>MAX_EVENTS:raise ValueError("Original event-count cap")
        typed=Typed(self.np);tree=typed.pack(value)
        meta=jbytes({"schema":"hepta.walsh.typed-frame.v1","sequence":self.events,
          "role":role,"phase":phase,"call_id":call_id,"value":tree,
          "array_count":len(typed.arrays),"nodes":typed.nodes})
        raw=b"".join(typed.binary)
        if len(meta)+len(raw)>MAX_FRAME:raise ValueError("Declared original-frame bytes")
        header=HEADER.pack(MAGIC,len(meta),len(raw),hashlib.sha256(meta).digest(),
                           hashlib.sha256(raw).digest())
        payload=header+meta+raw;start=self.offset
        key=self.budget.check(self.path,start+len(payload))
        view=memoryview(payload);at=0
        try:
            while at<len(view):
                self.budget.requested_write_bytes+=len(view)-at
                n=os.write(self.fd,view[at:])
                if type(n) is not int or not 0<n<=len(view)-at:
                    raise OSError("Frame write made no progress")
                at+=n;self.offset+=n;self.budget.wrote(key,self.offset,n)
            os.fsync(self.fd)
            got=bytearray()
            while len(got)<len(payload):
                block=os.pread(self.fd,min(1<<20,len(payload)-len(got)),start+len(got))
                if not block:raise OSError("Short complete-frame readback")
                got.extend(block)
            if got!=payload:raise OSError("Original frame readback differs")
        except BaseException:
            self.unknown_tail=True
            raise
        self.events+=1
        return {"sequence":self.events-1,"offset":start,"bytes":len(payload),
                "sha256":hashlib.sha256(payload).hexdigest(),"durable_readback":True}
    def call(self,role,function,args,kwargs):
        self.call_id+=1;cid=self.call_id
        row=self.by_role.setdefault(role,{"attempted":0,"request_retained":0,
             "computed_returned":0,"return_retained":0,"raised":0,"error_retained":0,
             "admission_refused":0,"capture_failures":0})
        row["attempted"]+=1
        self.open_calls[cid]={"role":role,"phase":"request"}
        try:
            self.capture(role,"REQUEST",{"args":args,"kwargs":kwargs},cid)
            row["request_retained"]+=1
        except BaseException as exc:
            row["capture_failures"]+=1
            self.failures.append({"call_id":cid,"role":role,"stage":"request_capture",
                                  "type":type(exc).__name__,"message":str(exc)})
            raise
        try:self.check()
        except BaseException as exc:
            row["admission_refused"]+=1
            self.open_calls[cid]["phase"]="admission_refused"
            try:self.capture(role,"ADMISSION_REFUSAL",{"type":type(exc).__name__,"message":str(exc)},cid)
            except BaseException as secondary:
                row["capture_failures"]+=1
                self.failures.append({"call_id":cid,"stage":"admission_refusal_capture","error":repr(secondary)})
            raise
        self.open_calls[cid]["phase"]="executing"
        try:
            returned=function(*args,**kwargs)
        except BaseException as exc:
            row["raised"]+=1
            self.open_calls[cid]["phase"]="raised"
            error={"type":type(exc).__name__,"message":str(exc),"traceback":traceback.format_exc()}
            try:self.capture(role,"ERROR",error,cid);row["error_retained"]+=1
            except BaseException as secondary:
                row["capture_failures"]+=1
                self.failures.append({"call_id":cid,"stage":"error_capture","error":repr(secondary)})
            self.open_calls.pop(cid,None)
            raise
        row["computed_returned"]+=1;self.open_calls[cid]["phase"]="returned"
        try:
            self.capture(role,"RETURN",returned,cid)
            row["return_retained"]+=1
        except BaseException as exc:
            row["capture_failures"]+=1
            self.failures.append({"call_id":cid,"role":role,"stage":"return_capture",
                                  "type":type(exc).__name__,"message":str(exc)})
            raise
        self.open_calls.pop(cid,None)
        # No deadline check can suppress this completed original return.
        self.check()
        return returned
    def snapshot(self,role,value):
        return self.capture(role,"SNAPSHOT",value)
    def close(self):
        if self.fd is None:return
        first=None
        try:os.fsync(self.fd)
        except BaseException as exc:first=exc
        try:os.close(self.fd)
        except BaseException as exc:
            if first is None:first=exc
        self.fd=None
        if first is not None:raise first
    def counts(self):
        return {"schema":"hepta.walsh.record-counts.v1","call_id_upper_bound":self.call_id,
          "wrapped_api_attempts":sum(v["attempted"] for v in self.by_role.values()),
          "event_attempts":self.event_attempts,"complete_durable_events":self.events,
          "actual_stream_bytes":self.offset,"unknown_or_incomplete_tail":self.unknown_tail,
          "by_role":self.by_role,"open_calls":dict(self.open_calls),
          "recording_failures":list(self.failures),"storage":self.budget.record()}

class Installed:
    """Temporary observation wrappers; the original functions and arguments are used once."""
    def __init__(self,recorder,qualifier,field,rank,input_module,q,np):
        self.r=recorder;self.changes=[];self.qualifier=qualifier
        targets=[(field,n,"initial."+n) for n in
          ("make_owner","forward","pullback","project","project_pullback")]
        targets += [(q,n,"physical."+n) for n in
          ("initial_state","initial_pullback","rollout","step","pullback")]
        targets += [(input_module,n,"input."+n) for n in ("weights","forward","pullback")]
        targets += [(rank,"fixed_missing_gate","exact_rank"),
                    (np.linalg,"eigvalsh","softmax_minor_eigenvalues")]
        for module,name,role in targets:
            original=getattr(module,name)
            def wrapped(*args,_fn=original,_role=role,**kwargs):
                return self.r.call(_role,_fn,args,kwargs)
            self.changes.append((module,name,original));setattr(module,name,wrapped)
        original_save=qualifier.save_json
        self.changes.append((qualifier,"save_json",original_save))
        qualifier.save_json=lambda path,value:self.r.budget.save(path,value)
        original_npz=np.savez_compressed
        def save_npz(file,*args,**kwargs):
            if args:raise ValueError("Declared named NPZ arrays only")
            return original_npz(QuotaFile(file,self.r.budget),**kwargs)
        self.changes.append((np,"savez_compressed",original_npz))
        np.savez_compressed=save_npz
    def close(self):
        for module,name,original in reversed(self.changes):setattr(module,name,original)
        self.changes.clear()
