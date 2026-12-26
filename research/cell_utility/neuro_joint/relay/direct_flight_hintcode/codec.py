from math import comb,isqrt
from ..direct_flight.simulator import check,PROFILES
from ..direct_flight_meter.codec import SUPPORT,narrow
from ..direct_flight_half.codec import MARKER,prefix,pack,unpack,decode as previous,valid
from ..direct_flight_hint.wire import encode as old_upload,decode as upload_received


BASE = MARKER+1
LIMIT = 1351
RANGE = comb(LIMIT,2)
MASS = 384*2*18*1394
check(BASE==238 and MASS*RANGE<=16*256**5<MASS*comb(LIMIT+1,2),"capacity")


def stations(edges,k):
    a,b = edges[k//3]
    check(0<=a<20 and 0<=b<20 and a!=b,"roster")
    return [i for i in range(20) if i not in (a,b)]


def code(row,edges,compact):
    k,side,u,time,p,d = row
    check(valid(row),"record")
    airports = stations(edges,k)
    check(u in airports,"station")
    count = PROFILES[k%3][1]
    if not compact or time%60 or p%count or d%count or d>=LIMIT*count:
        return bytes([BASE])+pack(row)
    x,y = p//count,d//count
    minute = time//60-(1+45*side)
    check(0<=minute<1394,"clock")
    ordinal = ((2*k+side)*18+airports.index(u))*1394+minute
    word = ordinal*RANGE+comb(y,2)+x
    return ((BASE+1)*256**5+word).to_bytes(6,"big")


def restore(edges,raw):
    if len(raw)==9:
        check(raw[0]==BASE,"wide marker")
        item = unpack(raw[1:])
        check(item[2] in stations(edges,item[0]),"wide station")
        return item
    check(len(raw)==6 and BASE<raw[0]<255,"short width")
    word = int.from_bytes(raw,"big")-(BASE+1)*256**5
    check(word < MASS*RANGE,"unused")
    clock,r = divmod(word,RANGE)
    route,minute = divmod(clock,1394)
    pair,station = divmod(route,18)
    k,side = divmod(pair,2)
    u = stations(edges,k)[station]
    y = (1+isqrt(1+8*r))//2
    x = r-comb(y,2)
    count = PROFILES[k%3][1]
    result = k,side,u,60*(minute+1+45*side),x*count,y*count
    check(valid(result),"restored")
    return result


def frame(t,edges,compact,uplink,halves,answers,full,mask):
    check(t in range(1,145) and t%12 and (uplink or not answers),"barrier")
    if len(halves)==1 and not answers:
        raw = code(halves[0],edges,compact)
        return raw+narrow(full)+SUPPORT.encode(t,mask),len(raw)
    if uplink:
        return old_upload(t,halves,answers,full,mask)
    batch = prefix(halves)
    return batch+narrow(full)+SUPPORT.encode(t,mask),len(batch)


def decode(t,edges,compact,uplink,raw):
    check(t in range(1,145) and t%12 and raw,"date")
    if raw[0]>=BASE:
        n = 9 if raw[0]==BASE else 6
        check(len(raw)>n,"missing support")
        row = restore(edges,raw[:n])
        check(code(row,edges,compact)==raw[:n],"canonical")
        h,whole,mask = previous(t,raw[n:])
        check(not h,"extra prefix")
        return (row,),{},whole,mask
    if uplink:
        h,aid,whole,mask = upload_received(t,raw)
    else:
        h,whole,mask = previous(t,raw)
        aid = {}
    check(len(h)!=1 or aid,"single noncanonical")
    check(all(x[2] in stations(edges,x[0]) for x in h),"connection")
    return h,aid,whole,mask


def cost(t,edges,uplink,halves,answers,full,oldsize):
    mask = 1<<(t%384)
    counts = [oldsize]
    for compact in (False,True):
        raw,n = frame(t,edges,compact,uplink,halves,answers,full,mask)
        check(decode(t,edges,compact,uplink,raw)==(tuple(sorted(halves)),answers,full,mask),"exact")
        check(n<=counts[-1] and n+len(narrow(full))+len(SUPPORT.encode(t,mask))==len(raw),"size")
        counts.append(n)
    return counts+[int(counts[1]==9),int(counts[2]==6)]
