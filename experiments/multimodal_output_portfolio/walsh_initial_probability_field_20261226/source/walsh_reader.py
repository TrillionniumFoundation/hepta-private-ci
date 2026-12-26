"""Read only complete typed frames; no scientific object reconstruction."""
import hashlib
import json
from pathlib import Path
from walsh_retention import HEADER,MAGIC,MAX_FRAME,MAX_EVENTS,DATA_CAP

DTYPES={"<f8":8,"<f4":4,"<i8":8,"<i4":4,"<u8":8,"<u4":4,"|u1":1,"|i1":1,"|b1":1}

def verify(path):
    path=Path(path);size=path.stat().st_size
    if not 0<=size<=DATA_CAP:raise ValueError("Bounded original stream")
    offset=0;seq=0;arrays=0;calls={};by_role={}
    with path.open("rb") as stream:
        while offset<size:
            head=stream.read(HEADER.size)
            if len(head)!=HEADER.size:raise ValueError("Incomplete frame header")
            magic,nmeta,nraw,hmeta,hraw=HEADER.unpack(head)
            if magic!=MAGIC or nmeta<2 or nmeta+nraw>MAX_FRAME:
                raise ValueError("Frame format and declared size")
            meta=stream.read(nmeta);raw=stream.read(nraw)
            if len(meta)!=nmeta or len(raw)!=nraw:raise ValueError("Incomplete original frame")
            if hashlib.sha256(meta).digest()!=hmeta or hashlib.sha256(raw).digest()!=hraw:
                raise ValueError("Frame SHA mismatch")
            value=json.loads(meta)
            if value["schema"]!="hepta.walsh.typed-frame.v1" or value["sequence"]!=seq:
                raise ValueError("Original sequence/schema")
            seen=set();array_rows=[]
            def walk(v):
                if v is None or type(v) in (str,int,bool):return
                if type(v) is not dict:raise ValueError("Declared typed node")
                if set(v)=={"ref"}:
                    if v["ref"] not in seen:raise ValueError("Unbound local alias")
                    return
                if set(v)=={"float64_le"}:
                    if len(bytes.fromhex(v["float64_le"]))!=8:raise ValueError("F64 word")
                    return
                if set(v)=={"numpy_scalar_dtype","bytes_hex"}:
                    if v["numpy_scalar_dtype"] not in DTYPES or len(bytes.fromhex(v["bytes_hex"]))!=DTYPES[v["numpy_scalar_dtype"]]:
                        raise ValueError("Numpy scalar word")
                    return
                if "array" in v:
                    a=v["array"];identity=a["id"]
                    if identity in seen or a["dtype"] not in DTYPES or a["order"]!="C":
                        raise ValueError("Array identity/dtype")
                    seen.add(identity);words=1
                    if type(a["shape"]) is not list or len(a["shape"])>8:
                        raise ValueError("Array shape rank")
                    for dim in a["shape"]:
                        if type(dim) is not int or dim<0:raise ValueError("Array dimension")
                        words*=dim
                        if words*DTYPES[a["dtype"]]>MAX_FRAME:raise ValueError("Array length bound")
                    if a["bytes"]!=words*DTYPES[a["dtype"]]:raise ValueError("Array byte length")
                    array_rows.append(a)
                    return
                identity=v["id"]
                if type(identity) is not int or identity in seen:raise ValueError("Node identity")
                seen.add(identity);kind=v["kind"]
                if kind in ("list","tuple"):
                    for x in v["items"]:walk(x)
                elif kind=="dict":
                    for a,b in v["items"]:walk(a);walk(b)
                elif kind in ("initial_walsh_field.Owner","initial_walsh_field.Tape",
                    "natural400_input.Weights","natural400_input.Tape",
                    "qvi_batch.State","qvi_batch.Step","qvi_batch.Rollout"):
                    for name,x in v["fields"]:
                        if type(name) is not str:raise ValueError("Field name")
                        walk(x)
                else:raise ValueError("Unknown typed node")
            walk(value["value"]);end=0
            for j,a in enumerate(array_rows):
                if a["index"]!=j or a["offset"]!=end:raise ValueError("Contiguous array words")
                piece=raw[end:end+a["bytes"]]
                if len(piece)!=a["bytes"] or hashlib.sha256(piece).hexdigest()!=a["sha256"]:
                    raise ValueError("Original array SHA")
                end+=a["bytes"]
            if end!=len(raw) or len(array_rows)!=value["array_count"]:
                raise ValueError("Complete raw-array consumption")
            role=value["role"];phase=value["phase"];cid=value["call_id"]
            counts=by_role.setdefault(role,{})
            counts[phase]=counts.get(phase,0)+1
            if phase=="REQUEST":
                if type(cid) is not int or cid in calls:raise ValueError("Unique original request")
                calls[cid]=(role,False)
            elif phase in ("RETURN","ERROR","ADMISSION_REFUSAL"):
                if cid not in calls or calls[cid]!=(role,False):raise ValueError("Matched original response")
                calls[cid]=(role,True)
            elif phase!="SNAPSHOT" or cid is not None:raise ValueError("Declared frame phase")
            offset+=HEADER.size+nmeta+nraw;seq+=1;arrays+=len(array_rows)
            if seq>MAX_EVENTS:raise ValueError("Original event cap")
        if stream.read(1):raise ValueError("Trailing unbounded bytes")
    return {"schema":"hepta.walsh.complete-frame-readback.v1","bytes":size,
      "sha256":hashlib.sha256(path.read_bytes()).hexdigest(),
      "frames":seq,"array_occurrences":arrays,"by_role":by_role,
      "requests":len(calls),"all_requests_closed":all(v[1] for v in calls.values()),
      "object_classes_reconstructed":0,"scientific_functions_replayed":0}
