"""Strict saved-input readers; this module does not import numerical libraries."""
import ast
import gzip
import hashlib
import io
import json
import math
from pathlib import PurePosixPath
import struct
import zipfile

MIB=1<<20

def need(ok,code):
    if not ok: raise ValueError(code)

def digest(raw):
    need(type(raw) is bytes,"BYTE_INPUT")
    return dict(bytes=len(raw),sha256=hashlib.sha256(raw).hexdigest())

def unique(pairs):
    out={}
    for k,v in pairs:
        need(k not in out,"DUPLICATE_JSON_KEY");out[k]=v
    return out

def loads(raw):
    return json.loads(raw,object_pairs_hook=unique,
        parse_constant=lambda s:(_ for _ in ()).throw(ValueError("NONFINITE_JSON_"+s)))

def wire(v):
    return (json.dumps(v,sort_keys=True,separators=(",",":"),allow_nan=False)+"\n").encode()

def archive(raw,*,count,byte_cap=12*MIB):
    need(type(raw) is bytes and len(raw)<=4*MIB,"INPUT_ARCHIVE_BOUND")
    with zipfile.ZipFile(io.BytesIO(raw)) as z:
        entries=z.infolist()
        need(len(entries)==count,"EXACT_ARCHIVE_MEMBER_COUNT")
        names=[i.filename for i in entries]
        need(len(set(names))==count and sum(i.file_size for i in entries)<=byte_cap,"ARCHIVE_UNIQUE_TOTAL")
        out={}
        for i in entries:
            p=PurePosixPath(i.filename)
            need(not i.is_dir() and not p.is_absolute() and p.as_posix()==i.filename
                 and all(x not in ("","..",".") for x in p.parts)
                 and not (i.flag_bits&1) and 0<=i.file_size<=4*MIB,"REGULAR_BOUNDED_MEMBER")
            need((i.external_attr>>16)&0o170000 in (0,0o100000),"NO_SPECIAL_MEMBER")
            b=z.read(i)
            need(len(b)==i.file_size,"COMPLETE_MEMBER_CRC_READ")
            out[i.filename]=b
    return out

def small_npz(raw):
    need(type(raw) is bytes and len(raw)<=65536,"SMALL_FROZEN_NPZ")
    with zipfile.ZipFile(io.BytesIO(raw)) as z:
        ns=z.namelist()
        need(1<=len(ns)<=8 and len(set(ns))==len(ns),"NPZ_MEMBER_INVENTORY")
        out={}
        for n in ns:
            need("/" not in n and "\\" not in n and n.endswith(".npy"),"FLAT_NPY_MEMBER")
            b=z.read(n);need(len(b)<=4096,"FROZEN_FIELD_NPY_SIZE");out[n]=b
        return out

def npy_payload(raw,shape,descr):
    need(type(raw) is bytes and raw[:6]==b"\x93NUMPY","NPY_MAGIC")
    need(raw[6:8] in (b"\x01\x00",b"\x02\x00"),"NPY_VERSION")
    start=10 if raw[6]==1 else 12
    hlen=int.from_bytes(raw[8:start],"little")
    need(1<=hlen<=16384 and start+hlen<=len(raw),"NPY_HEADER_BOUND")
    h=raw[start:start+hlen]
    need(h.endswith(b"\n"),"NPY_HEADER_NEWLINE")
    d=ast.literal_eval(h.decode("latin1"))
    need(type(d) is dict and set(d)=={"descr","fortran_order","shape"}
         and d["descr"]==descr and d["fortran_order"] is False
         and type(d["shape"]) is tuple and d["shape"]==shape
         and all(type(n) is int and n>0 for n in d["shape"]),"EXACT_NPY_LAYOUT")
    size=4 if descr=="<f4" else 8 if descr=="<f8" else None
    need(size is not None,"FLOAT_ONLY_FROZEN_ARRAY")
    n=1
    for v in shape:n*=v
    payload=raw[start+hlen:]
    need(len(payload)==n*size,"EXACT_NPY_PAYLOAD")
    return payload

def records(raw,count):
    need(type(raw) is bytes and len(raw)<=4*MIB,"JSONL_BYTE_CAP")
    lines=raw.splitlines(keepends=True)
    need(len(lines)==count and all(0<len(s)<=65536 and s.endswith(b"\n") for s in lines),
         "EXACT_COMPLETE_JSONL_ROWS")
    return tuple(loads(s) for s in lines)

def train_records(raw):
    with gzip.GzipFile(fileobj=io.BytesIO(raw)) as z:
        b=z.read(4*MIB+1)
    need(len(b)<=4*MIB,"TRAIN_GZIP_EXPANSION")
    rows=records(b,384)
    need(all(type(r) is dict and r.get("split")=="train"
             and type(r.get("row_id")) is int and "label" in r
             and "latent_evaluation_path" in r for r in rows),"ORIGINAL_TRAIN_SCHEMA")
    need(len({r["row_id"] for r in rows})==384,"UNIQUE_TRAIN_ROW_IDS")
    return rows,len(b)

def finite_hex(s):
    need(type(s) is str and 1<=len(s)<=64,"BOUNDED_HEX_F64")
    v=float.fromhex(s)
    need(math.isfinite(v) and v.hex()==s,"CANONICAL_FINITE_HEX_F64")
    return v

def ratio(n,d):
    need(type(n) is int and type(d) is int and d>0,"INTEGER_RATIO")
    g=math.gcd(n,d)
    return dict(numerator=str(n//g),denominator=str(d//g))

def f64_bits(v):
    return struct.pack("<d",v).hex()
