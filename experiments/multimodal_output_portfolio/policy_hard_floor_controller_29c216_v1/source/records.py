"""Lossless bounded original-return stream; fsync and full byte readback precede ACK."""
from dataclasses import dataclass
from fractions import Fraction
from pathlib import Path
import base64
import hashlib
import json
import os
import struct
import time
import traceback

import protocol as P

@dataclass(frozen=True)
class Vector:
    values: tuple

    def __post_init__(self):
        if type(self.values) is not tuple or any(type(x) is not float for x in self.values):
            raise TypeError("Vector requires an explicit tuple of original Python binary64 values")

def sha(data):
    return hashlib.sha256(data).hexdigest()

def json_bytes(value):
    return (json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",",":"), allow_nan=False)+"\n").encode("utf-8")

def sync_dir(path):
    fd=os.open(path,os.O_RDONLY|os.O_DIRECTORY)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)

def make_dir(path):
    path=Path(path)
    path.mkdir()
    sync_dir(path)
    sync_dir(path.parent)
    return path

def write_new(path,data):
    path=Path(path)
    if type(data) is not bytes:
        raise TypeError("Original bytes required")
    with path.open("xb") as f:
        count=f.write(data)
        if count!=len(data):
            raise OSError("Short write")
        f.flush()
        os.fsync(f.fileno())
    sync_dir(path.parent)
    with path.open("rb") as f:
        actual=f.read()
    if actual!=data:
        raise OSError("Create-only original byte readback mismatch")
    return {"path":str(path),"bytes":len(data),"sha256":sha(data)}

def encode(value,receipts):
    raw=bytearray()
    def rec(v):
        if isinstance(v,Vector):
            offset=len(raw)
            for x in v.values:
                raw.extend(struct.pack("<d",x))
            return {"$vector_f64":[offset,len(v.values)]}
        if type(v) is float:
            offset=len(raw)
            raw.extend(struct.pack("<d",v))
            return {"$f64":offset}
        if type(v) is Fraction:
            return {"$fraction":[str(v.numerator),str(v.denominator)]}
        if type(v) is bytes:
            return {"$bytes":base64.b64encode(v).decode("ascii")}
        if type(v) is tuple:
            return {"$tuple":[rec(x) for x in v]}
        if type(v) is list:
            return [rec(x) for x in v]
        if type(v) is dict:
            if tuple(v)==("record_id","bytes","sha256","durable"):
                i=v["record_id"]
                if (type(i) is int and 0<=i<len(receipts) and v["durable"] is True
                    and receipts[i]["bytes"]==v["bytes"] and receipts[i]["sha256"]==v["sha256"]):
                    return {"$receipt":i}
            if any(type(k) is not str for k in v):
                raise TypeError("Only explicit string mapping keys")
            return {"$dict":[[k,rec(x)] for k,x in v.items()]}
        if v is None or type(v) in (str,int,bool):
            return v
        raise TypeError("Unregistered original return type: "+type(v).__name__)
    encoded=rec(value)
    return encoded,bytes(raw)

def validate_encoded(value,raw,prior_count):
    ranges=[]
    def visit(v):
        if type(v) is list:
            for x in v:
                visit(x)
            return
        if type(v) is dict:
            if set(v)=={"$receipt"}:
                i=v["$receipt"]
                if type(i) is not int or not 0<=i<prior_count:
                    raise ValueError("Receipt cannot resolve to an earlier full original index entry")
            elif set(v)=={"$vector_f64"}:
                off,n=v["$vector_f64"]
                if type(off) is not int or type(n) is not int or off<0 or n<0:
                    raise ValueError("Invalid original vector descriptor")
                ranges.append((off,off+8*n))
            elif set(v)=={"$f64"}:
                off=v["$f64"]
                if type(off) is not int or off<0:
                    raise ValueError("Invalid original scalar descriptor")
                ranges.append((off,off+8))
            elif set(v)=={"$fraction"}:
                n,d=v["$fraction"]
                if str(int(n))!=n or str(int(d))!=d or int(d)<=0:
                    raise ValueError("Noncanonical Fraction words")
            elif set(v)=={"$bytes"}:
                base64.b64decode(v["$bytes"],validate=True)
            elif set(v)=={"$tuple"}:
                if type(v["$tuple"]) is not list:
                    raise ValueError("Tuple layout")
                visit(v["$tuple"])
            elif set(v)=={"$dict"}:
                pairs=v["$dict"]
                if type(pairs) is not list:
                    raise ValueError("Mapping layout")
                keys=[p[0] for p in pairs]
                if len(keys)!=len(set(keys)) or any(type(k) is not str for k in keys):
                    raise ValueError("Mapping key uniqueness/type")
                for _,x in pairs:
                    visit(x)
            else:
                raise ValueError("Unregistered typed tag")
            return
        if v is not None and type(v) not in (str,int,bool):
            raise ValueError("Untyped non-integral value")
    visit(value)
    cursor=0
    for lo,hi in sorted(ranges):
        if lo!=cursor or hi<lo or hi>len(raw):
            raise ValueError("Original raw word ranges do not exactly partition payload")
        cursor=hi
    if cursor!=len(raw):
        raise ValueError("Unreferenced original binary64 bytes")

class Store:
    def __init__(self,root):
        self.root=make_dir(root)
        self.path=self.root/"RETURNS.bin"
        self.file=self.path.open("x+b",buffering=0)
        os.fsync(self.file.fileno())
        sync_dir(self.root)
        self.entries=[]
        self.open_calls={}
        self.failures=[]
        self.next_call=0
        self.started=time.monotonic()
        self.closed=False
        self.bytes=0

    def before(self):
        if self.closed or time.monotonic()-self.started>P.MATH_SECONDS:
            raise TimeoutError("Fixed mathematical phase budget exhausted")

    def _append(self,event,label,value,*,call_id=None,references=()):
        if self.closed or len(self.entries)>=P.MAX_FRAMES:
            raise RuntimeError("Closed store or fixed frame cap exhausted")
        for ref in references:
            i=ref["record_id"]
            if type(i) is not int or not 0<=i<len(self.entries):
                raise ValueError("Reference is not to an earlier durable original")
            if self.entries[i]["sha256"]!=ref["sha256"] or ref.get("durable") is not True:
                raise ValueError("Reference identity mismatch")
        encoded,raw=encode(value,self.entries)
        validate_encoded(encoded,raw,len(self.entries))
        # Prior IDs losslessly resolve to complete receipt dictionaries through
        # the immutable full-frame index. The index hash covers header AND words.
        header=[event,label,call_id,[r["record_id"] for r in references],encoded]
        hb=json_bytes(header)
        frame=struct.pack("<QQ",len(hb),len(raw))+hb+raw
        cap=P.SMALL_RECORD_CAP
        if event=="return" and label=="actor.row_forward":
            cap=P.ROOT_FORWARD_CAP
        elif event=="return" and label=="actor.row_reverse":
            cap=P.ROOT_GRAD_CAP
        elif label in ("complete_experiment_result","actor.complete_arm"):
            cap=P.RESULT_RECORD_CAP
        if len(frame)>cap or self.bytes+len(frame)>P.RECORDS_CAP:
            raise RuntimeError("Original-return frame or total byte cap exhausted")
        offset=self.bytes
        if self.file.write(frame)!=len(frame):
            raise OSError("Short original-return frame write")
        os.fsync(self.file.fileno())
        if os.pread(self.file.fileno(),len(frame),offset)!=frame:
            raise OSError("Original frame durable readback mismatch")
        entry={"record_id":len(self.entries),"offset":offset,"bytes":len(frame),"sha256":sha(frame),
               "label":label,"event":event,"call_id":call_id}
        self.entries.append(entry)
        self.bytes+=len(frame)
        return {"record_id":entry["record_id"],"bytes":entry["bytes"],
                "sha256":entry["sha256"],"durable":True}

    def call(self,label,request,fn,*,references=()):
        self.before()
        cid=self.next_call
        self.next_call+=1
        req=self._append("request",label,request,call_id=cid,references=references)
        self.open_calls[cid]={"label":label,"request":req}
        try:
            result=fn()
        except BaseException as exc:
            failure={"type":type(exc).__name__,"message":str(exc),"traceback":traceback.format_exc()}
            self.failures.append({"call_id":cid,"label":label,"failure":failure})
            try:
                self._append("failed",label,failure,call_id=cid,references=(req,))
                self.open_calls.pop(cid,None)
            except BaseException:
                pass
            raise
        ret=self._append("return",label,result,call_id=cid,references=(req,))
        self.open_calls.pop(cid)
        return result,ret

    def snapshot(self,label,value,*,references=()):
        return self._append("snapshot",label,value,references=references)

    def close(self):
        if self.closed:
            raise RuntimeError("Store may be closed only once")
        self.closed=True
        try:
            os.fsync(self.file.fileno())
        finally:
            self.file.close()
        index={"schema":"ndu.portable.original-return-stream.v1",
               "entry_layout":"offset, bytes, sha256; each hash covers complete header and original words",
               "header_layout":"event, label, call_id, earlier_receipt_ids, encoded_return",
               "entries":[[e["offset"],e["bytes"],e["sha256"]] for e in self.entries],
               "calls":self.next_call,"open_calls":self.open_calls,"failures":self.failures,
               "bytes":self.bytes}
        data=json_bytes(index)
        if len(data)>P.INDEX_CAP:
            raise RuntimeError("Fixed index byte cap exhausted")
        pin=write_new(self.root/"INDEX.json",data)
        return {"index":pin,"records_bytes":self.bytes,"frames":len(self.entries),
                "calls":self.next_call,"open_calls":len(self.open_calls),"failures":len(self.failures)}

def readback(root):
    root=Path(root)
    index=json.loads((root/"INDEX.json").read_bytes())
    pending={}
    seen_calls=set()
    seen_records=[]
    labels={}
    return_labels={}
    offset=0
    raw_hash=hashlib.sha256()
    raw_bytes=0
    with (root/"RETURNS.bin").open("rb") as f:
        for item in index["entries"]:
            at,size,digest=item
            frame=f.read(size)
            if len(frame)!=size or sha(frame)!=digest or at!=offset:
                raise ValueError("Original frame identity mismatch")
            hn,rn=struct.unpack("<QQ",frame[:16])
            if 16+hn+rn!=len(frame):
                raise ValueError("Invalid original framing")
            header=json.loads(frame[16:16+hn])
            raw=frame[16+hn:]
            if type(header) is not list or len(header)!=5:
                raise ValueError("Original fixed header layout")
            event,label,cid,reference_ids,encoded=header
            validate_encoded(encoded,raw,len(seen_records))
            raw_hash.update(raw)
            raw_bytes+=len(raw)
            for i in reference_ids:
                if type(i) is not int or not 0<=i<len(seen_records):
                    raise ValueError("Broken original reference")
            if event=="request":
                if type(cid) is not int or cid in seen_calls:
                    raise ValueError("Repeated original call identifier")
                seen_calls.add(cid)
                pending[cid]=label
            elif event in ("return","failed"):
                if pending.pop(cid,None)!=label:
                    raise ValueError("Unmatched actual return")
                if event=="return":
                    return_labels[label]=return_labels.get(label,0)+1
            elif event!="snapshot" or cid is not None:
                raise ValueError("Unknown original event")
            labels[event]=labels.get(event,0)+1
            seen_records.append(digest)
            offset+=len(frame)
        if f.read(1) or offset!=index["bytes"] or len(seen_calls)!=index["calls"]:
            raise ValueError("Incomplete original stream or call index")
    if sorted(pending)!=sorted(int(x) for x in index["open_calls"]):
        raise ValueError("Failure frontier mismatch")
    return {"schema":"ndu.portable.original-return-readback.v1","frames":len(seen_records),
            "calls":len(seen_calls),"events":labels,"bytes":offset,"full_word_readback":True,
            "return_labels":return_labels,
            "concatenated_raw_sha256":raw_hash.hexdigest(),"raw_word_bytes":raw_bytes,
            "eof":True,"all_calls_closed":not pending,"passed":not pending and not index["failures"]}

