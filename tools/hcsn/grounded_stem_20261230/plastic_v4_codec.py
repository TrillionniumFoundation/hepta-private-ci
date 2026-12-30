"""V4 side representation of HPTACJ03. Never writes the V3 sessions."""
from hashlib import sha256
from struct import Struct,pack,unpack_from
import json

MAGIC=b"HCSNV401"
FIELDS=Struct(">BB8H32s32H")
WIDTH=512
VECTOR=8*WIDTH
SAVING=VECTOR-FIELDS.size
assert FIELDS.size==114


def need(ok,label):
    if not ok:
        raise ValueError(label)


def integer(x,upper):
    return type(x) is int and 0<=x<=upper


def wire(x):
    return json.dumps(x,sort_keys=True,separators=(",",":"),allow_nan=False).encode()


def expand(raw):
    need(len(raw)<=1536 and b"\0" not in raw, "wire")
    padded=raw.ljust(1536,b"\0")
    return b"".join(bytes(5)+padded[i:i+3] for i in range(0,1536,3))


def observation(body):
    need(len(body) in (4600,4601) and body[0]==3 and body[-9:]==pack(">QB",9,0)
         and body[-4113:-4105]==pack(">Q",WIDTH),"admission")
    vector=body[-4105:-9]
    raw=b"".join(vector[i+5:i+8] for i in range(0,VECTOR,8)).rstrip(b"\0")
    need(len(raw)<=358 and expand(raw)==vector,"feature padding")
    return raw


def compact(raw):
    d=json.loads(raw)
    need(type(d) is dict and set(d)=={"case","index","table"} and wire(d)==raw,"canonical")
    row=d["case"]
    need(type(row) is dict and set(row)=={"context","seal","loss"} and
         integer(d["index"],45) and d["index"]>=14 and integer(row["context"],3),"schema")
    cost=row["loss"]
    need(type(cost) is list and len(cost)==8 and all(integer(x,320) for x in cost),"cost")
    seal=row["seal"]
    need(type(seal) is str and len(seal)==64 and bytes.fromhex(seal).hex()==seal,"seal")
    table=d["table"]
    need(type(table) is list and len(table)==4 and
         all(type(a) is list and len(a)==8 and all(integer(x,60160) for x in a)
             for a in table),"table")
    return FIELDS.pack(d["index"],row["context"],*cost,bytes.fromhex(seal),
                       *(v for a in table for v in a))


def unpack_fields(blob):
    need(len(blob)==114,"fields")
    index,context,*rest=FIELDS.unpack(blob)
    result=wire(dict(index=index,case=dict(context=context,loss=rest[:8],seal=rest[8].hex()),
                     table=[rest[i:i+8] for i in range(9,41,8)]))
    need(compact(result)==blob,"round trip")
    return result


def decode_frame(coded):
    need(len(coded)>=37 and coded[0] in (0,1),"storage tag")
    n=unpack_from(">I",coded,1)[0]
    need(1<=n<=131072 and len(coded)==37+n-coded[0]*SAVING,"length")
    if coded[0]==0:
        return coded[1:]
    need(n in (4600,4601),"unsupported width")
    raw=unpack_fields(coded[-155:-41])
    restored=coded[1:-155]+expand(raw)+coded[-41:]
    need(observation(restored[4:-32])==raw,"unpacked vector")
    return restored


def encode_frame(frame):
    need(len(frame)>=37 and unpack_from(">I",frame)[0]==len(frame)-36<=131072,"raw frame")
    try:
        packed=compact(observation(frame[4:-32]))
    except (ValueError,RecursionError):
        return b"\0"+frame
    out=b"\1"+frame[:-4137]+packed+frame[-41:]
    need(decode_frame(out)==frame,"changed frame")
    return out


def chunks(raw):
    need(raw[:8]==b"HPTACJ03" and len(raw)>=40,"journal header")
    pos=40
    while pos<len(raw):
        need(pos+4<=len(raw),"prefix")
        n=unpack_from(">I",raw,pos)[0]
        need(1<=n<=131072 and pos+36+n<=len(raw),"truncated")
        yield raw[pos:pos+36+n]
        pos+=36+n


def recover(blob,witness,expected_count):
    """Verify exactly the externally committed prefix. No acceptance of an earlier prefix."""
    need(blob[:8]==MAGIC and len(blob)>=48 and blob[8:16]==b"HPTACJ03","storage header")
    need(0<=expected_count<=96 and len(witness)==112*(1+expected_count)
         and witness[:8]==b"HPTNWA01" and sha256(witness[:80]).digest()==witness[80:112],
         "witness size or header")
    raw=bytearray(blob[8:48])
    prev=sha256(raw).digest()
    pos=48
    for i in range(1,expected_count+1):
        need(pos+5<=len(blob) and blob[pos] in (0,1),"prefix length")
        n=unpack_from(">I",blob,pos+1)[0]
        size=37+n-blob[pos]*SAVING
        need(1<=n<=131072 and size>37 and pos+size<=len(blob),"frame size")
        frame=decode_frame(blob[pos:pos+size])
        link=sha256(b"hepta.cell.journal.frame.v1"+prev+pack(">QQ",i,n)+frame[4:-32]).digest()
        need(link==frame[-32:],"invalid journal chain")
        record=pack(">Q32sQ32s",i-1,bytes(32) if i==1 else prev,i,link)
        need(witness[112*i:112*(i+1)]==record+sha256(record).digest(),"witness mismatch")
        raw.extend(frame)
        prev=link
        pos+=size
    need(pos==len(blob),"trailing data")
    return bytes(raw)
