"""Small create-only array/event recorder; complete bytes precede assertions."""
from dataclasses import fields,is_dataclass
from hashlib import sha256
import io
import json
from pathlib import Path
import re
import struct
import time
import numpy as np
from checked_io import write_bytes,report_error

RAW_CAP=64<<20
FILE_CAP=4096
ARRAY_CAP=16<<20
DOMAINS={"natural400_input","natural400_readout","qvi_batch"}

class Store:
    def __init__(self,root,deadline):
        self.root=Path(root);self.root.mkdir(parents=True,exist_ok=False)
        self.deadline=deadline;self.sequence=0;self.bytes_completed=0
        self.files_completed=0;self.events=[];self.snapshots=0;self.snapshots_completed=0
    def guard(self):
        if time.monotonic()>=self.deadline:
            raise TimeoutError("Fixed natural400 work deadline")
    def put(self,name,raw):
        if type(raw) is not bytes:raise TypeError("Immutable complete file bytes")
        path=self.root/name
        if path.resolve().parent!=self.root.resolve():
            raise ValueError("Only direct owned recorder files")
        if self.files_completed+1>FILE_CAP or self.bytes_completed+len(raw)>RAW_CAP:
            raise ValueError("Fixed original byte/file cap")
        write_bytes(path,raw)
        self.files_completed+=1;self.bytes_completed+=len(raw)
        return {"path":name,"bytes":len(raw),"sha256":sha256(raw).hexdigest()}
    def event(self,label,value):
        if re.fullmatch("[a-z0-9_]+",label) is None:raise ValueError("Event label")
        self.sequence+=1
        raw=(json.dumps({"sequence":self.sequence,"label":label,"value":value},
             sort_keys=True,indent=2,allow_nan=False)+"\n").encode()
        identity=self.put("event_%05d.json"%self.sequence,raw)
        self.events.append({"sequence":self.sequence,"label":label,**identity})
        return identity
    def snapshot(self,label,value):
        if re.fullmatch("[a-z0-9_]+",label) is None:raise ValueError("Snapshot label")
        arrays={};metadata={}
        def visit(key,item):
            if type(item) is np.ndarray:
                if item.dtype.hasobject or item.nbytes>ARRAY_CAP:
                    raise ValueError("Only bounded nonobject original arrays")
                raw=item.tobytes(order="C")
                arrays[key]=item
                metadata[key]={"kind":"ndarray","dtype":item.dtype.str,
                    "shape":list(item.shape),"strides":list(item.strides),
                    "writeable":bool(item.flags.writeable),"bytes":len(raw),
                    "c_order_sha256":sha256(raw).hexdigest()}
            elif is_dataclass(item) and type(item).__module__ in DOMAINS:
                metadata[key]={"kind":"dataclass","module":type(item).__module__,
                               "name":type(item).__name__}
                for f in fields(item):visit(key+"__"+f.name,getattr(item,f.name))
            elif type(item) is dict:
                if any(type(k) is not str or re.fullmatch("[A-Za-z0-9_]+",k) is None for k in item):
                    raise ValueError("Explicit safe record keys")
                metadata[key]={"kind":"dict","keys":list(item)}
                for k,v in item.items():visit(key+"__"+k,v)
            elif type(item) in (tuple,list):
                metadata[key]={"kind":type(item).__name__,"length":len(item)}
                for i,v in enumerate(item):visit(key+"__%04d"%i,v)
            elif type(item) is float:
                metadata[key]={"kind":"python_float","hex":item.hex(),
                               "ieee64_le_hex":struct.pack("<d",item).hex()}
            elif item is None or type(item) in (int,str,bool):
                metadata[key]={"kind":type(item).__name__,"value":item}
            else:
                raise TypeError("Unsupported retained return type "+type(item).__name__)
        visit("root",value)
        self.snapshots+=1;stem="snapshot_%05d_%s"%(self.snapshots,label)
        with io.BytesIO() as buffer:
            np.savez(buffer,**arrays);payload=buffer.getvalue()
        data=self.put(stem+".npz",payload)
        meta=(json.dumps({"arrays_npz":data,"structure":metadata},sort_keys=True,
                        indent=2,allow_nan=False)+"\n").encode()
        structure=self.put(stem+".json",meta)
        self.snapshots_completed+=1
        return {"data":data,"structure":structure}
    def finish(self,counts):
        self.event("final_counts",counts)
        raw=(json.dumps({"events":self.events,"attempted_snapshots":self.snapshots,
            "completed_snapshots":self.snapshots_completed,
            "completed_recorder_bytes_before_index":self.bytes_completed,
            "completed_recorder_files_before_index":self.files_completed},
            sort_keys=True,indent=2,allow_nan=False)+"\n").encode()
        return self.put("EVENT_INDEX.json",raw)

def capture_error(error):
    return {"type":type(error).__name__,"message":str(error)}

class Meter:
    def __init__(self,store):
        self.store=store;self.phase="positive";self.case="setup"
        self.counts={};self.logging_errors=[]
        self.arithmetic={"objective_dot_attempted":0,"objective_dot_completed":0,
                         "analytic_dot_attempted":0,"analytic_dot_completed":0}
    def record(self):
        return {"calls":{k:dict(v) for k,v in self.counts.items()},
                "arithmetic":dict(self.arithmetic),
                "logging_errors":[dict(x) for x in self.logging_errors]}
    def call(self,label,function,*args,**kwargs):
        key=self.phase+":"+label
        counts=self.counts.setdefault(key,{"requested":0,"attempted":0,
                                          "returned":0,"failed":0})
        counts["requested"]+=1
        self.store.guard()
        request=self.store.snapshot(label+"_request",{"args":args,"kwargs":kwargs})
        self.store.event("call_intent",{"phase":self.phase,"case":self.case,
                         "operation":label,"request":request,"counts":self.record()})
        counts["attempted"]+=1;started=time.perf_counter_ns()
        try:
            result=function(*args,**kwargs)
        except BaseException as error:
            counts["failed"]+=1
            try:
                self.store.event("call_raised",{"phase":self.phase,"case":self.case,
                    "operation":label,"elapsed_ns":time.perf_counter_ns()-started,
                    "error":capture_error(error),"counts":self.record()})
            except BaseException as retention_error:
                report_error(self.logging_errors,"raised_return_retention",retention_error)
            raise
        elapsed=time.perf_counter_ns()-started
        counts["returned"]+=1
        retained=self.store.snapshot(label+"_returned",result)
        self.store.event("call_returned",{"phase":self.phase,"case":self.case,
            "operation":label,"elapsed_ns":elapsed,"returned":retained,
            "counts":self.record()})
        return result
    def dot(self,a,b,kind):
        if kind not in ("objective","analytic"):raise ValueError("Fixed dot kind")
        self.store.guard();self.arithmetic[kind+"_dot_attempted"]+=1
        value=float(np.sum(a*b))
        self.arithmetic[kind+"_dot_completed"]+=1
        saved=self.store.snapshot(kind+"_dot",np.array([value],dtype="<f8"))
        self.store.event("dot_returned",{"case":self.case,"kind":kind,
                         "value":saved,"counts":self.record()})
        if not np.isfinite(value):raise FloatingPointError("Nonfinite directional scalar")
        return value
