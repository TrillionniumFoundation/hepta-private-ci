"""Independent cold read of four versions per site with identical prebound root checks."""
from hashlib import sha256
import json
from pathlib import Path
import struct
import sys

from archive_cell import GRID,K,SLOTS,digit,load,open_packet
from lineage_source import check,digest,wire

HEAD=struct.Struct("<1152H")
LENGTH=192*13//8


def packed(seq):
    check(len(seq)==192 and all(type(v) is int and 0<=v<=6144 for v in seq))
    return sum(v<<(13*i) for i,v in enumerate(seq)).to_bytes(LENGTH,"little")


def restore(buf):
    check(len(buf)==LENGTH)
    word=int.from_bytes(buf,"little")
    result=tuple((word>>(13*i))&8191 for i in range(192))
    check(max(result)<=6144)
    return result


def maps(body,record):
    check(record["count"] in range(1,37))
    check(sha256(body).hexdigest()==record["packet"])
    check(body[:5]==b"MAPS1" and len(body)==5+LENGTH*record["count"])
    bank=[restore(body[i:i+LENGTH]) for i in range(5,len(body),LENGTH)]
    check(sorted(set(bank))==bank)
    return bank


def read_packet(mode,buf,meta,read,bank):
    if mode=="M":
        return open_packet(buf,meta,read)
    check(sha256(buf).hexdigest()==meta["packet"])
    check(mode in ("W","D"))
    count=K if mode=="W" else len(bank)
    check(meta["catalog"]==[count]*SLOTS)
    length=((count**SLOTS-1).bit_length()+7)//8
    start=5+(SLOTS*HEAD.size if mode=="W" else 0)
    check(len(buf)==start+length and buf[:5]==(b"WGHT1" if mode=="W" else b"DICT1"))
    code=int.from_bytes(buf[start:],"little")
    check(code<count**SLOTS)
    ids=meta["versions"]
    check(len(set(ids))==len(ids)==SLOTS)
    def fetch(ticket):
        check(ticket in ids)
        i=ids.index(ticket)
        j=digit(code,meta["catalog"],i,read)
        if mode=="D":
            return bank[j]
        w=GRID[j]
        m=HEAD.unpack_from(buf,5+i*HEAD.size)
        check(max(m)<=1024)
        return tuple(sum(m[o+b]*w[b] for b in range(6)) for o in range(0,1152,6))
    return fetch


def reject(f,*args):
    try:
        f(*args)
    except ValueError:
        return 1
    raise ValueError("accepted negative sample")


def run(mode,folder,native,root,negatives=False):
    keep,push,read=load(native)
    raw=(folder/"index.json").read_bytes()
    check(keep and sha256(raw).hexdigest()==root)
    idx=json.loads(raw)
    bank=None
    size=0
    refused=0
    if mode=="D":
        body=(folder/"maps.bin").read_bytes()
        mapmeta=idx.pop("_table")
        bank=maps(body,mapmeta)
        size+=len(body)
        if negatives:
            refused+=reject(maps,body[:-1],mapmeta)
            refused+=reject(maps,body[:5]+bytes([body[5]^1])+body[6:],mapmeta)
    check(len(idx)==9)
    restored={}
    for name,row in idx.items():
        check(Path(name).name==name and name.endswith(".bin"))
        buf=(folder/name).read_bytes()
        fetch=read_packet(mode,buf,row,read,bank)
        restored[name]=[digest(fetch(t)) for t in row["versions"][::-1]][::-1]
        size+=len(buf)
        if negatives:
            refused+=reject(fetch,"missing")
            for pos in (0,len(buf)//2,len(buf)-1):
                wrong=buf[:pos]+bytes([buf[pos]^1])+buf[pos+1:]
                refused+=reject(read_packet,mode,wrong,row,read,bank)
            alt=next(x for other,x in idx.items() if other!=name)
            refused+=reject(fetch,alt["versions"][0])
    return dict(mode=mode,root=root,packets=size,index=len(raw),answers=digest(restored),
                distinct=len(set(x for a in restored.values() for x in a)),refused=refused)


if __name__=="__main__":
    sys.stdout.buffer.write(wire(run(sys.argv[1],Path(sys.argv[2]),Path(sys.argv[3]),sys.argv[4])))
