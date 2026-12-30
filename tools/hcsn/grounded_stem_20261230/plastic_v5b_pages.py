"""Experimental single-file append, whole 4096-byte pages, one or two complete updates."""
from hashlib import sha256
from struct import Struct,pack,unpack_from
if __package__:
    from . import plastic_v5_bench as bench
else:
    import plastic_v5_bench as bench

s,c,e=bench.s,bench.c,bench.e
need=s.need
PAGE=4096
MAGIC=b"HCPAGE51"
HEADER=Struct(">8sIHH32s")
CAP=PAGE-HEADER.size-32
ZERO=bytes(32)


def pulse(slot):
    need(0<=slot<9,"slot")
    return (pack(">Q",9)+b"".join(pack(">Q",(1<<24)*int(j==slot)) for j in range(9)))*2


def decode_record(item):
    need(len(item)>1,"empty item")
    if item[0]!=3:
        return c.decode_frame(item)
    need(len(item) in (810,811) and item[5]==0,"commit record")
    frame=item[1:230]+pulse(item[230])+item[231:]
    need(len(frame)==unpack_from(">I",frame)[0]+36,"expanded length")
    return frame


def encode_record(frame,k):
    kind=k%3
    size=(4600,70,932)[kind]+int(k>=30)
    need(len(frame)==size+36 and unpack_from(">I",frame)[0]==size
         and frame[4]==(3,4,0)[kind],"fixed layout only")
    if kind==2:
        slot=next((x for x in range(9) if frame[229:389]==pulse(x)),None)
        need(slot is not None,"noncanonical Q24 pair")
        item=b"\3"+frame[:229]+bytes([slot])+frame[389:]
    else:
        item=c.encode_frame(frame)
        need(item[0]==int(kind==0),"out of domain")
    need(decode_record(item)==frame,"representation")
    return item


def make_page(index,group,previous,journal,witness,frames):
    need(group in (1,2) and 0<=index<32//group and len(previous)==32,"window")
    buf=bytearray(c.MAGIC+journal[:40]+witness[:112] if index==0 else b"")
    for k in range(index*group*3,(index+1)*group*3):
        item=encode_record(frames[k],k)
        buf+=pack(">H",len(item))+item+witness[112*(k+1):112*(k+2)]
    used=len(buf)
    need(used<=CAP,"page overflow")
    raw=HEADER.pack(MAGIC,index,group,used,previous)+buf.ljust(CAP,b"\0")
    page=raw+sha256(raw).digest()
    need(len(page)==PAGE,"unit")
    return page,CAP-used


def recover(blob,anchor,group,strict=True):
    number,digest=anchor
    need(group in (1,2) and 0<=number<=32//group and len(digest)==32,"ack")
    cut=number*PAGE
    need(len(blob)>=cut and (not strict or len(blob)==cut),"missing or surplus")
    previous=ZERO
    witness=bytearray()
    packed=bytearray()
    for i in range(number):
        page=blob[i*PAGE:(i+1)*PAGE]
        magic,index,batch,n,prior=HEADER.unpack_from(page)
        need((magic,index,batch,prior)==(MAGIC,i,group,previous) and n<=CAP,
             "page identity")
        previous=sha256(page[:-32]).digest()
        need(page[-32:]==previous,"page checksum")
        payload=page[HEADER.size:-32]
        need(not any(payload[n:]),"noncanonical padding")
        if i==0:
            need(n>=160,"headers")
            packed+=payload[:48]
            witness+=payload[48:160]
        pos=160 if i==0 else 0
        for k in range(i*group*3,(i+1)*group*3):
            need(pos+2<=n,"missing record")
            length=unpack_from(">H",payload,pos)[0]
            pos+=2
            need(pos+length+112<=n,"record exceeds page")
            coded=payload[pos:pos+length]
            raw=decode_record(coded)
            need(encode_record(raw,k)==coded,"noncanonical record")
            packed+=b"\0"+raw
            pos+=length
            witness+=payload[pos:pos+112]
            pos+=112
        need(pos==n,"page trailing data")
    need(previous==digest,"wrong receipt")
    if number==0:
        return b"",b"",len(blob)
    result=c.recover(bytes(packed),bytes(witness),number*group*3)
    return result,bytes(witness),len(blob)-cut
