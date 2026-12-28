"""Version-keyed reconstruction of frozen responses, independent of the current learner."""
from hashlib import sha256
from itertools import product
import json
from math import prod
from pathlib import Path
import struct
import sys

from functools import cache

from lineage_arithmetic import sealed_load
from lineage_rule import GRID,PARENT,PAIRS,S
from lineage_source import check,digest,wire

SUPPORT=tuple(product(range(24),range(2),range(2),range(2)))
FRAME=struct.Struct("<B1152H42I")
SLOTS=4
K=462
P=GRID.index(PARENT)
INVALID=2**64-1
HEADER=b"HARC1"


def load(native):
    raw=(native/"manifest.json").read_bytes()
    check(sha256(raw).hexdigest()=="83b707d7dbe594568959a6b76d0f0999c7b98818caca6d4d8deebfc3fe1b87bb")
    here=Path(__file__).resolve().parent
    check((here/"archive_native.json").read_bytes()==raw)
    keep=[]
    ops={}
    for n,item in json.loads(raw)["artifacts"].items():
        check(sha256((here/item["source"]).read_bytes()).hexdigest()==item["source_sha256"])
        ops.update(sealed_load(native/(n+".so"),item,keep,{n:4}))
    return keep,ops["archpush"],ops["archread"]


@cache
def matrices():
    import numpy as np
    w=np.array(GRID,dtype=np.int64)
    a=np.column_stack([6*w,*[-w[:,i]*w[:,j] for i,j in PAIRS]])
    return np,w,a


def unpack(body):
    np,W,A=matrices()
    empty,*v=FRAME.unpack(body)
    check(empty in (0,1) and max(v[:1152])<=S and max(v[1152:])<1<<30)
    heads=np.array(v[:1152],dtype=np.int64).reshape((192,6))
    if empty:
        check(not any(v[1152:]))
        used=[P]*K
    else:
        train,valid=(A@v[k:k+21] for k in (1152,1173))
        check(train.min()>=0 and valid.min()>=0)
        q=train+S*S*(W**2).sum(1)
        choices=np.concatenate([(q-2*S*S*(x@W.T)).argmin(1) for x in np.split(W,66)])
        used=np.where(valid[choices]<valid[P],choices,P).tolist()
    # Canonical classes by increasing deployed weight, merging only equal full maps.
    classes={}
    index={}
    for j in sorted(set(used)):
        responses=tuple((heads@W[j]).tolist())
        index[j]=classes.setdefault(responses,len(classes))
    return tuple(classes),[index[j] for j in used],used


def build_code(catalog,digits,push):
    code,space=0,1
    check(len(catalog)==len(digits)==SLOTS)
    for d,k in zip(catalog,digits,strict=True):
        val=push(code,space,d,k)
        check(val!=INVALID and val==code*d+k)
        space*=d
        code=val
    return code,space


def digit(code,catalog,i,read):
    check(type(i) is int and 0<=i<SLOTS and len(catalog)==SLOTS)
    k=read(code,prod(catalog),prod(catalog[i+1:]),catalog[i])
    check(0<=k<catalog[i])
    return k


def packet(frames,code,catalog):
    bits=(prod(catalog)-1).bit_length()
    check(len(frames)==SLOTS and all(len(f)==FRAME.size for f in frames))
    return HEADER+b"".join(frames)+code.to_bytes((bits+7)//8,"little")


def open_packet(buf,record,read):
    check(buf.startswith(HEADER) and sha256(buf).hexdigest()==record["packet"])
    start=len(HEADER)
    panels=[]
    for _ in range(SLOTS):
        panels.append(unpack(buf[start:start+FRAME.size])[0])
        start+=FRAME.size
    catalog=list(map(len,panels))
    check(catalog==record["catalog"])
    code=int.from_bytes(buf[start:],"little")
    check(len(buf)-start==((prod(catalog)-1).bit_length()+7)//8 and code<prod(catalog))
    ids=record["versions"]
    check(len(set(ids))==len(ids)==SLOTS)
    def fetch(ticket):
        check(ticket in ids)
        i=ids.index(ticket)
        return panels[i][digit(code,catalog,i,read)]
    return fetch


def cold(folder,native,root):
    keep,push,read=load(native)
    raw=(folder/"index.json").read_bytes()
    check(keep and sha256(raw).hexdigest()==root)
    index=json.loads(raw)
    check(len(index)==9)
    restored={}
    packets=altered=missing=0
    for name,r in index.items():
        check(Path(name).name==name and name.endswith(".bin"))
        buf=(folder/name).read_bytes()
        fetch=open_packet(buf,r,read)
        results=[digest(fetch(t)) for t in r["versions"][::-1]][::-1]
        restored[name]=results
        packets+=len(buf)
        try:
            fetch("unknown")
        except ValueError:
            missing+=1
        for pos in (0,len(HEADER)+FRAME.size,len(buf)-1):
            try:
                open_packet(buf[:pos]+bytes([buf[pos]^1])+buf[pos+1:],r,read)
            except ValueError:
                altered+=1
    check(missing==len(index) and altered==3*len(index))
    return dict(root=root,packets=packets,metadata=len(raw),answers=restored,
                mutations=altered,unknown=missing)


if __name__=="__main__":
    sys.stdout.buffer.write(wire(cold(Path(sys.argv[1]),Path(sys.argv[2]),sys.argv[3])))
