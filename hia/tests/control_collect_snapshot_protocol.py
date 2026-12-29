"""Full original snapshot values and bounded borrowed-buffer transport."""
import struct

MASK=(1<<64)-1
SOURCE=14272
BODY=14336
REPLY=15104
WORK=1024
MAXIMUM=1048576
INVALID=0xFFFFFFFF
SHORT=0xFFFFFFFE
REQUIRED=192
OWNERS=4544
REQ_ORDER=BODY
OWNER_ORDER=BODY+128
OWNER_REQUIRED=BODY+256
REQUIRED_OWNER=BODY+384
MISSING=BODY+512
FLAGS=BODY+640

def put(data,at,value):struct.pack_into("<Q",data,at,value)
def word(data,at):return struct.unpack_from("<Q",data,at)[0]
def digest(value):
    if isinstance(value,int):
        assert 0<=value<256
        return bytes([value])*32
    value=bytes(value);assert len(value)==32;return value
def id_row(value):
    raw=value.encode("ascii")
    assert 1<=len(raw)<=128 and all(chr(c).isalnum() or c in b"._-:" for c in raw)
    return struct.pack("<Q",len(raw))+raw+bytes(128-len(raw))
def owner_row(value):
    row=bytearray(304);row[:136]=id_row(value["id"])
    put(row,136,value.get("revision",1))
    row[144:176]=digest(value.get("objective",1));put(row,176,value.get("generation",1))
    row[184:216]=digest(value.get("configuration",2))
    put(row,216,value.get("observed",90));put(row,224,value.get("expires",190))
    put(row,232,value.get("readiness",0))
    row[240:272]=digest(value.get("source",5));row[272:304]=digest(value.get("support",6))
    return bytes(row)
def header(value,public,counts):
    row=bytearray(192)
    for at,number in ((0,1),(8,int(public)),(16,counts[0]),(24,counts[1]),
                     (64,value.get("generation",1)),(168,value.get("collected",100)),
                     (176,value.get("maximum_age",20)),(184,value.get("expires",200))):
        put(row,at,number)
    for at,name,default in ((32,"objective",1),(72,"configuration",2),
                            (104,"revocation",3),(136,"policy",4)):
        row[at:at+32]=digest(value.get(name,default))
    return row
def frame(value,public=False,counts=None):
    counts=counts or (len(value["required"]),len(value["owners"]))
    out=bytearray(SOURCE);out[:192]=header(value,public,counts)
    if max(counts)<=32:
        assert counts==(len(value["required"]),len(value["owners"]))
        for i,owner in enumerate(value["required"]):out[REQUIRED+i*136:REQUIRED+(i+1)*136]=id_row(owner)
        for i,owner in enumerate(value["owners"]):out[OWNERS+i*304:OWNERS+(i+1)*304]=owner_row(owner)
    return bytes(out)
def snapshot_record(value):
    counts=len(value["required"]),len(value["owners"])
    return bytes(header(value,False,counts))+b"".join(map(id_row,value["required"]))+b"".join(map(owner_row,value["owners"]))
def records(rows):
    return struct.pack("<Q",len(rows))+b"".join(struct.pack("<Q",len(row))+row for row in rows)
def split_records(raw):
    at=8;out=[]
    for _ in range(word(raw,0)):
        size=word(raw,at);at+=8;out.append(raw[at:at+size]);at+=size
    assert at==len(raw);return out
