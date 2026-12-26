"""Final quotes for a shared set of 32 eligible slot IDs."""
from math import comb
from ..direct_flight.simulator import check,PROFILES
from ..direct_flight_meter.codec import narrow,BASE,SLOTS
from ..direct_flight_half.codec import MARKER
from ..direct_flight_hintcode.codec import frame as old_frame,decode as previous


def catalogue(keys):
    agenda = tuple(sorted(keys))
    check(len(agenda)==len(set(agenda))==32 and 0<=agenda[0] and agenda[-1]<SLOTS,"window")
    return agenda


def available(k,v):
    check(0<=v<65536,"amount")
    n = PROFILES[k%3][1]
    return v%n==0 and v//n<4096


def ranks(xs):
    return sum(comb(x,j) for j,x in enumerate(xs,1))


def restore(n,rank):
    check(1<=n<=32 and 0<=rank<comb(32,n),"subset")
    out = []
    x = 31
    for j in range(n,0,-1):
        while comb(x,j)>rank:
            x -= 1
        rank -= comb(x,j)
        out.append(x)
        x -= 1
    check(rank==0,"ordinal")
    return tuple(reversed(out))


def pack(prices,keys):
    if not prices:
        return b""
    agenda = catalogue(keys)
    items = sorted(prices.items())
    positions = [agenda.index(k) for k,v in items]
    compact = all(available(k,v) for k,v in items)
    width = 12 if compact else 16
    n = len(items)
    word = ranks(positions)
    for k,v in items:
        check(0<=v<65536,"price")
        word = (word<<width)+(v//PROFILES[k%3][1] if compact else v)
    if n==1:
        return ((BASE<<16)+word).to_bytes(3,"big") if compact else bytes([BASE+2])+word.to_bytes(3,"big")
    length = (6+(comb(32,n)-1).bit_length()+n*width+7)//8
    tag = 2*(n-1)+int(not compact)
    return bytes([BASE+3])+((tag<<(8*length-6))+word).to_bytes(length,"big")


def unpack(raw,keys):
    check(raw,"missing support")
    if raw[0]<BASE:
        return {},0
    agenda = catalogue(keys)
    if raw[0]<=BASE+1:
        n,width,length = 1,12,3
        word = int.from_bytes(raw[:length],"big")-(BASE<<16)
    elif raw[0]==BASE+2:
        n,width,length = 1,16,4
        word = int.from_bytes(raw[1:length],"big")
    else:
        check(raw[0]==BASE+3 and len(raw)>1,"marker")
        n = 1+(raw[1]>>3)
        check(2<=n<=32,"count")
        width = 16 if raw[1]&4 else 12
        length = 1+(6+(comb(32,n)-1).bit_length()+n*width+7)//8
        word = int.from_bytes(raw[1:length],"big")&((1<<(8*(length-1)-6))-1)
    check(len(raw)>=length,"truncated price")
    subset = restore(n,word>>(n*width))
    data = {}
    for i in reversed(subset):
        k = agenda[i]
        data[k] = (word&((1<<width)-1))*(PROFILES[k%3][1] if width==12 else 1)
        word >>= width
    check(pack(data,agenda)==raw[:length],"canonical prices")
    return data,length


def skip(raw,up):
    check(raw,"frame")
    if raw[0]<MARKER:
        return 0
    if raw[0]==MARKER:
        check(len(raw)>=3 and raw[1]&128,"partial")
        field = int.from_bytes(raw[1:3],"big")-32768
        if up:
            check(0<field<1024 and field%512<=SLOTS,"upload")
            return 3+8*(field>>9)+4*(field%512)
        return 3+8*field
    check(raw[0]!=255,"control marker")
    return 9 if raw[0]==MARKER+1 else 6


def frame(t,edges,up,parts,answers,full,mask,keys):
    check(not answers.keys()&full.keys(),"distinct")
    header,n = old_frame(t,edges,True,up,parts,answers,{},mask)
    return header[:n]+pack(full,keys)+header[n:]


def decode(t,edges,up,raw,keys):
    n = skip(raw,up)
    check(len(raw)>n,"prefix")
    full,used = unpack(raw[n:],keys)
    check(len(raw)>n+used and raw[n+used]<BASE,"support")
    transformed = raw[:n]+narrow(full)+raw[n+used:]
    parts,answers,whole,mask = previous(t,edges,True,up,transformed)
    check(whole==full and not whole.keys()&answers.keys(),"decoded")
    return parts,answers,whole,mask
