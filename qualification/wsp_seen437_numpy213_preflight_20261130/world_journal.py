"""Bounded append-only CURRENT frames; no evaluator, sampler or retry authority."""
import hashlib
import json
import os
from pathlib import Path
import struct
import numpy as np

MAGIC=b"HEPTA-RENEWAL-WORLD-1\n"
HEADER=struct.Struct("<cQ")
CAP=32<<20


def canonical(value):return json.dumps(value,sort_keys=True,separators=(",",":"),allow_nan=False).encode()
def digest(raw):return hashlib.sha256(raw).hexdigest()


def sync_directory(path):
    fd=os.open(path,os.O_RDONLY|os.O_DIRECTORY)
    try:os.fsync(fd)
    finally:os.close(fd)


class Journal:
    """Single caller, immutable registered inputs, synchronous fsync checkpoint.

    Completed arrays are retained as their actual dtype/shape/words. A partial
    last frame leaves every earlier complete checkpoint readable. This is not
    permission to resume a failed scientific world or to replace its schedule.
    """
    def __init__(self,path,index,public,work,budget=lambda:None):
        self.path,self.index,self.work,self.budget=Path(path),index,work,budget
        self.blobs,self.fixed,self.objects=set(),{},{}
        self.sequence,self.failed=0,False
        if type(index) is not int or not 0<=index<512:raise ValueError("fixed batch world index")
        if self.path.is_symlink() or (self.path.exists() and self.path.stat().st_size):
            raise ValueError("CURRENT must be owned and empty before a new world")
        self.stream=self.path.open("r+b" if self.path.exists() else "xb",buffering=0)
        try:
            self._append(MAGIC)
            sync_directory(self.path.parent)
            self.register("public",public)
            self.checkpoint("WORLD_BEFORE_GRAPH",None)
        except BaseException:
            self.failed=True
            self.stream.close()
            raise

    def _append(self,raw):
        self.work["journal_write_calls_attempted"]=self.work.get("journal_write_calls_attempted",0)+1
        self.budget()
        if self.stream.tell()+len(raw)>CAP:raise ValueError("complete indivisible world exceeds32MiB")
        remaining=memoryview(raw)
        while remaining:
            n=self.stream.write(remaining)
            if not n:raise OSError("CURRENT short write")
            self.work["journal_bytes_written"]=self.work.get("journal_bytes_written",0)+n
            remaining=remaining[n:]
        self.work["journal_write_calls_completed"]=self.work.get("journal_write_calls_completed",0)+1

    def _frame(self,kind,raw):
        header=HEADER.pack(kind,len(raw))
        self._append(header+hashlib.sha256(header+raw).digest()+raw)

    def _blob(self,raw):
        self.work["journal_blob_bytes_hashed"]=self.work.get("journal_blob_bytes_hashed",0)+len(raw)
        key=digest(raw)
        if key not in self.blobs:
            self._frame(b"B",raw);self.blobs.add(key)
            self.work["journal_distinct_blobs"]=self.work.get("journal_distinct_blobs",0)+1
        return key

    def encode(self,value):
        if isinstance(value,np.ndarray):
            if value.dtype.kind not in "biuf" or value.dtype.itemsize not in (1,2,4,8):
                raise ValueError("nonobject bounded numerical array required")
            arr=np.ascontiguousarray(value)
            return {"$array":dict(sha256=self._blob(arr.tobytes()),dtype=arr.dtype.str,shape=list(arr.shape))}
        if isinstance(value,np.generic):return self.encode(value.item())
        if type(value) is float:return {"$f64":struct.pack("<d",value).hex()}
        if type(value) in (str,int,bool) or value is None:return value
        if type(value) is tuple:return {"$tuple":[self.encode(x) for x in value]}
        if type(value) is list:return [self.encode(x) for x in value]
        if type(value) is dict:
            if any(type(k) is not str or k.startswith("$") for k in value):
                raise ValueError("source dictionary keys must not collide with frame tags")
            return {k:self.encode(v) for k,v in value.items()}
        raise TypeError("unsupported scientific retention type: "+type(value).__name__)

    def json_ref(self,value):return {"$json":self._blob(canonical(self.encode(value)))}

    def register(self,name,value):
        if self.failed or name in self.fixed:raise ValueError("immutable construction field or failed writer")
        try:self.fixed[name]=self.json_ref(value);self.objects[name]=value
        except BaseException:
            self.failed=True
            raise

    def checkpoint(self,stage,prefix):
        if self.failed:raise RuntimeError("failed CURRENT writer cannot resume")
        self.work["journal_checkpoints_attempted"]=self.work.get("journal_checkpoints_attempted",0)+1
        try:
            encoded=None
            if prefix is not None:
                if prefix["graph"] is not self.objects.get("graph") or prefix["hidden"] is not self.objects.get("hidden"):
                    raise ValueError("paired prefix must use the registered construction objects")
                encoded=self.encode({k:v for k,v in prefix.items() if k not in
                    ("graph","hidden","exact_certificates","result")})
                encoded["graph"],encoded["hidden"]=self.fixed["graph"],self.fixed["hidden"]
                encoded["exact_certificates"]={a:self.json_ref(v) for a,v in prefix["exact_certificates"].items()}
                encoded["result"]=None if prefix["result"] is None else self.json_ref(prefix["result"])
            self.sequence+=1
            raw=canonical(dict(schema="hepta-world-checkpoint-v1",index=self.index,sequence=self.sequence,
                stage=stage,construction=self.fixed,prefix=encoded,writer_work_before_fsync=dict(self.work)))
            self._frame(b"C",raw)
            self.work["journal_fsync_attempted"]=self.work.get("journal_fsync_attempted",0)+1
            os.fsync(self.stream.fileno())
            self.work["journal_fsync_completed"]=self.work.get("journal_fsync_completed",0)+1
            self.work["journal_checkpoints_completed"]=self.work.get("journal_checkpoints_completed",0)+1
            self.budget()
        except BaseException:
            self.failed=True
            raise

    def __call__(self,prefix):self.checkpoint(prefix["checkpoint"]["stage"],prefix)

    def close(self):self.stream.close()


def recover(raw,work,budget=lambda:None):
    """Read complete frames only; return invalid-tail status without replaying work."""
    if type(raw) is not bytes or len(raw)>CAP:raise ValueError("bounded CURRENT bytes required")
    blobs,checkpoint,position={},None,len(MAGIC)
    status="COMPLETE"
    if not raw.startswith(MAGIC):
        return dict(checkpoint=None,tail="EMPTY" if not raw else "INCOMPLETE_HEADER",verified_bytes=0)
    def decode(value,depth=0):
        if depth>64:raise ValueError("bounded retained object depth")
        if type(value) is list:return [decode(v,depth+1) for v in value]
        if type(value) is not dict:return value
        if set(value)=={"$f64"}:return struct.unpack("<d",bytes.fromhex(value["$f64"]))[0]
        if set(value)=={"$tuple"}:return tuple(decode(v,depth+1) for v in value["$tuple"])
        if set(value)=={"$json"}:return decode(json.loads(blobs[value["$json"]]),depth+1)
        if set(value)=={"$array"}:
            item=value["$array"];dtype=np.dtype(item["dtype"])
            if dtype.kind not in "biuf" or dtype.itemsize not in (1,2,4,8):raise ValueError("retained array dtype")
            shape=item["shape"]
            if not isinstance(shape,list) or any(type(n) is not int or n<0 for n in shape):raise ValueError("array shape")
            return np.frombuffer(blobs[item["sha256"]],dtype=dtype).reshape(shape)
        return {k:decode(v,depth+1) for k,v in value.items()}
    verified=position;last_kind=None
    while position<len(raw):
        work["journal_frames_read_attempted"]=work.get("journal_frames_read_attempted",0)+1;budget()
        if len(raw)-position<HEADER.size+32:status="INCOMPLETE_FRAME";break
        header=raw[position:position+HEADER.size];kind,size=HEADER.unpack(header)
        if kind not in (b"B",b"C") or size>CAP:status="INVALID_FRAME_HEADER";break
        end=position+HEADER.size+32+size
        if end>len(raw):status="INCOMPLETE_FRAME";break
        payload=raw[position+HEADER.size+32:end]
        if hashlib.sha256(header+payload).digest()!=raw[position+HEADER.size:position+HEADER.size+32]:
            status="INVALID_FRAME_HASH";break
        if kind==b"B":blobs[digest(payload)]=payload
        else:
            latest=json.loads(payload)
            if (latest["schema"]!="hepta-world-checkpoint-v1" or type(latest["index"]) is not int
                    or not 0<=latest["index"]<512 or (checkpoint is not None and latest["index"]!=checkpoint["index"]) or
                    latest["sequence"]!=(1 if checkpoint is None else checkpoint["sequence"]+1)):
                raise ValueError("ordered complete retained checkpoints")
            checkpoint=latest
        position=end;verified=end;last_kind=kind
        work["journal_frames_read_completed"]=work.get("journal_frames_read_completed",0)+1
    if status=="COMPLETE" and last_kind==b"B":status="UNCOMMITTED_BLOBS"
    result=dict(checkpoint=None if checkpoint is None else decode(checkpoint),tail=status,verified_bytes=verified)
    budget()
    return result
