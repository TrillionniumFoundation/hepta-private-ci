# Copyright 2026 TrillionniumFoundation
# SPDX-License-Identifier: Apache-2.0
"""Small exact byte contracts; definitions only, no numeric packages."""
from __future__ import annotations
import hashlib,json,os,stat,struct,time
from pathlib import Path
LAYERS=(("scorer.1",(768,768),589824),("scorer.3",(1,768),768),("act_head.2",(2,256),512))
TOTAL_WORDS=591104
PAGE_CAPACITY=1024
PAGE_MAGIC=int.from_bytes(b"DYNPAGE1","little")
PAGE_OUTPUT=int.from_bytes(b"DYNOUT01","little")
MERGE_MAGIC=int.from_bytes(b"DYNMRG01","little")
FINAL_MAGIC=int.from_bytes(b"DYNFIN01","little")
THRESHOLD_K=5764607523034235
LAYER_Q=60
GLOBAL_Q=61
def need(value,message):
    if not value:raise ValueError(message)
def sha(raw):return hashlib.sha256(raw).hexdigest()
def wire(value):return (json.dumps(value,sort_keys=True,indent=2,allow_nan=False)+"\n").encode()
def exact_path(value):
    p=Path(value)
    need(p.is_absolute() and p.resolve()==p,"ABSOLUTE_CANONICAL_PATH")
    return p
def create(path,raw):
    need(type(raw) is bytes,"RAW_BYTES_ONLY")
    p=exact_path(path);p.parent.mkdir(parents=True,exist_ok=True,mode=0o700)
    fd=os.open(p,os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,0o600)
    try:
        with os.fdopen(fd,"wb",closefd=False) as f:f.write(raw);f.flush();os.fsync(f.fileno())
    finally:os.close(fd)
    fd=os.open(p.parent,os.O_RDONLY|os.O_DIRECTORY)
    try:os.fsync(fd)
    finally:os.close(fd)
    return {"path":str(p),"bytes":len(raw),"sha256":sha(raw)}
def read_exact(d,*,retain=True):
    need(type(d) is dict and type(d["bytes"]) is int and 0<=d["bytes"]<=4*1024**3
         and type(d["sha256"]) is str and len(d["sha256"])==64,"FILE_DESCRIPTOR")
    p=exact_path(d["path"]);fd=os.open(p,os.O_RDONLY|os.O_NOFOLLOW)
    parts=[];h=hashlib.sha256();n=0
    try:
        a=os.fstat(fd);need(stat.S_ISREG(a.st_mode) and a.st_size==d["bytes"],"FILE_EXTENT")
        while True:
            part=os.read(fd,1024*1024)
            if not part:break
            n+=len(part);need(n<=d["bytes"],"INPUT_GREW");h.update(part)
            if retain:parts.append(part)
        b=os.fstat(fd);identity=lambda s:(s.st_dev,s.st_ino,s.st_size,s.st_mtime_ns,s.st_ctime_ns)
        need(identity(a)==identity(b),"INPUT_CHANGED_DURING_READ")
    finally:os.close(fd)
    need(n==d["bytes"] and h.hexdigest()==d["sha256"],"FROZEN_ORIGINAL_INPUT")
    return b"".join(parts) if retain else None
def finite_image(raw,words):
    need(type(raw) is bytes and type(words) is int and len(raw)==4*words,
         "F32_COMPLETE_IMAGE_EXTENT")
    need(all(w&0x7f800000!=0x7f800000 for (w,) in struct.iter_unpack("<I",raw)),
         "NONFINITE_F32_REJECTED_BEFORE_NATIVE")
def page_input(parent,candidate,offset,n):
    need(type(offset) is int and type(n) is int and 0<=offset
         and 1<=n<=1024 and len(parent)==len(candidate) and len(parent)%4==0
         and offset+n<=len(parent)//4,"EXACT_PAGE_COVERAGE")
    value=bytearray(struct.pack("<QQQQ",PAGE_MAGIC,n,0,0))
    for i in range(offset,offset+n):
        value.extend(parent[4*i:4*i+4]);value.extend(candidate[4*i:4*i+4])
    need(len(value)==32+8*n,"PAGE_WIRE_EXTENT")
    return bytes(value)
def decode_page(raw,expected_n):
    need(type(raw) is bytes and len(raw)==160,"PAGE_COMPLETE_OUTPUT")
    q=struct.unpack("<20Q",raw)
    need(q[0]==PAGE_OUTPUT and q[1]==expected_n,"PAGE_HEADER")
    S=sum(w<<(64*i) for i,w in enumerate(q[2:11]))
    D=sum(w<<(64*i) for i,w in enumerate(q[11:20]))
    return S,D
def merge_input(records,n,mode):
    need(type(mode) is int and mode in (1,2) and type(n) is int and 1<=n<=TOTAL_WORDS
         and type(records) is list and 1<=len(records)<=578,"MERGE_DOMAIN")
    counts=[]
    for raw in records:
        need(type(raw) is bytes and len(raw)==160,"EXACT_PAGE_RECORD")
        q=struct.unpack("<QQ",raw[:16]);need(q[0]==PAGE_OUTPUT and 1<=q[1]<=1024,"PAGE_RECORD_HEADER")
        counts.append(q[1])
    need(sum(counts)==n,"COMPLETE_MERGE_WORD_COVERAGE")
    return struct.pack("<QQQQ",MERGE_MAGIC,n,len(records),mode)+b"".join(records)
def decode_final(raw,n,mode):
    need(type(raw) is bytes and len(raw)==384,"MERGE_COMPLETE_OUTPUT")
    w=struct.unpack("<48Q",raw)
    need(w[:3]==(FINAL_MAGIC,n,mode) and w[3] in (1,2) and w[46:]==(0,0),"FINAL_HEADER_AND_RESERVED")
    join=lambda seq:sum(x<<(64*i) for i,x in enumerate(seq))
    S,D,left,right=join(w[4:13]),join(w[13:22]),join(w[22:34]),join(w[34:46])
    q=LAYER_Q if mode==1 else GLOBAL_Q
    need(D>0 and S<1<<576 and D<1<<574 and left==S<<(2*q)
         and right==D*THRESHOLD_K*THRESHOLD_K,"EXACT_THRESHOLD_CROSS_PRODUCTS")
    need((w[3]==1)==(left<=right),"EXACT_NATIVE_DECISION")
    return {"S":str(S),"D":str(D),"left":str(left),"right":str(right),"q":q,
            "threshold_k":str(THRESHOLD_K),"decision":"PASS" if w[3]==1 else "FAIL"}
