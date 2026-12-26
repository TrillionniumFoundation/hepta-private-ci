"""Complete content-addressed original words plus per-call structure, no lost duplicate values."""
from dataclasses import fields,is_dataclass
from hashlib import sha256
import io
import json
from pathlib import Path
import re
import struct
import time
import numpy as np
from checked_io import write_bytes
from natural400_records import Meter,capture_error

RAW_CAP=96<<20
FILE_CAP=4096
ARRAY_CAP=16<<20
DOMAINS={"natural400_heads","natural400_readout","natural400_composed"}

class Store:
    def __init__(self,root,deadline):
        self.root=Path(root);self.root.mkdir(parents=True,exist_ok=False)
        self.deadline=deadline;self.sequence=0;self.bytes_completed=0
        self.files_completed=0;self.events=[];self.snapshots=0
        self.snapshots_completed=0;self.blobs={};self.array_blobs={}
    def guard(self):
        if time.monotonic()>=self.deadline:raise TimeoutError("Fixed composition work deadline")
    def put(self,name,raw):
        if type(raw) is not bytes:raise TypeError("Immutable complete file bytes")
        path=self.root/name
        if path.resolve().parent!=self.root.resolve():raise ValueError("Only direct owned files")
        if self.files_completed+1>FILE_CAP or self.bytes_completed+len(raw)>RAW_CAP:
            raise ValueError("Fixed complete-original byte/file cap")
        write_bytes(path,raw);self.files_completed+=1;self.bytes_completed+=len(raw)
        return {"path":name,"bytes":len(raw),"sha256":sha256(raw).hexdigest()}
    def blob(self,raw):
        key=sha256(raw).hexdigest()
        if key in self.blobs:
            found=self.blobs[key]
            if found["bytes"]!=len(raw) or (self.root/found["path"]).read_bytes()!=raw:
                raise OSError("Previously retained content bytes differ")
            return dict(found)
        identity=self.put("words_"+key+".bin",raw)
        self.blobs[key]=dict(identity)
        return identity
    def array_blob(self,raw):
        key=sha256(raw).hexdigest()
        if key in self.array_blobs:
            found=self.array_blobs[key]
            with np.load(self.root/found["file"]["path"],allow_pickle=False) as retained:
                if (retained.files!=["words"] or retained["words"].dtype!=np.dtype("u1")
                        or retained["words"].shape!=(len(raw),)
                        or retained["words"].tobytes()!=raw):
                    raise OSError("Retained exact array words differ")
            return dict(found)
        with io.BytesIO() as buffer:
            np.savez(buffer,words=np.frombuffer(raw,dtype="u1"))
            payload=buffer.getvalue()
        identity=self.put("array_"+key+".npz",payload)
        result={"file":identity,"raw_bytes":len(raw),"raw_sha256":key,
                "member":"words","storage":"uint8 raw C-order bytes; original dtype/shape in snapshot"}
        self.array_blobs[key]=dict(result)
        # Read exactly the just-written bytes before admitting a reusable reference.
        return self.array_blob(raw)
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
        self.snapshots+=1;metadata={}
        def visit(key,item):
            if type(item) is np.ndarray:
                if item.dtype.hasobject or item.nbytes>ARRAY_CAP:
                    raise ValueError("Bounded nonobject raw array")
                raw=item.tobytes(order="C")
                metadata[key]={"kind":"ndarray","dtype":item.dtype.str,
                    "shape":list(item.shape),"strides":list(item.strides),
                    "writeable":bool(item.flags.writeable),"c_order_bytes":self.array_blob(raw)}
            elif type(item) is bytes:
                metadata[key]={"kind":"bytes","raw":self.blob(item)}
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
                if all(type(v) is int and -(1<<63)<=v<(1<<63) for v in item):
                    metadata[key]={"kind":type(item).__name__+"_integers","values":list(item)}
                else:
                    metadata[key]={"kind":type(item).__name__,"length":len(item)}
                    for i,v in enumerate(item):visit(key+"__%04d"%i,v)
            elif type(item) is float:
                metadata[key]={"kind":"python_float","hex":item.hex(),
                               "ieee64_le_hex":struct.pack("<d",item).hex()}
            elif item is None or type(item) in (int,str,bool):
                metadata[key]={"kind":type(item).__name__,"value":item}
            else:raise TypeError("Unsupported retained original type "+type(item).__name__)
        visit("root",value)
        raw=(json.dumps({"structure":metadata,"all_arrays_are_complete_original_words":True},
                        sort_keys=True,indent=2,allow_nan=False)+"\n").encode()
        identity=self.put("snapshot_%05d_%s.json"%(self.snapshots,label),raw)
        self.snapshots_completed+=1
        return {"structure":identity}
    def finish(self,counts):
        self.event("final_counts",counts)
        raw=(json.dumps({"events":self.events,"attempted_snapshots":self.snapshots,
            "completed_snapshots":self.snapshots_completed,"raw_byte_blobs":self.blobs,
            "complete_array_npz_blobs":self.array_blobs,
            "completed_bytes_before_index":self.bytes_completed,
            "completed_files_before_index":self.files_completed},sort_keys=True,
            indent=2,allow_nan=False)+"\n").encode()
        return self.put("EVENT_INDEX.json",raw)
