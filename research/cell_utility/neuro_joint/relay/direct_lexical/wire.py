"""Additional fixed-width lexical blocks embedded in existing upward and downward frames."""
from math import frexp,ldexp
from struct import Struct

import numpy as np

from ..direct_history.wire import CENTER,decode,pack,size,unpack
from ..direct_shards.wire import body,frame
from ..direct_socket.wire import TERMINAL
from ..direct_stream.protocol import SCHEDULE
from ..model import check
from ..transport.frames import HEADER


EXP = Struct("<8h")


def width(bits):
    check(bits in (4,8),"lexical width")
    return EXP.size+32*bits


def encode(v,bits):
    check(v.shape==(256,) and v.dtype==np.float64 and np.isfinite(v).all(),"lexical vector")
    value = v.reshape(8,32)
    high = (1<<(bits-1))-1
    exponents = []
    for m in np.max(abs(value),axis=1):
        peak = float(m)
        e = max(-149,frexp(peak)[1]-(bits-1)) if peak else -149
        e += int(peak>ldexp(high,e))
        check(-149<=e<=127,"exponent")
        exponents.append(e)
    codes = np.rint(np.ldexp(value,-np.asarray(exponents)[:,None])).ravel()
    check(max(abs(codes))<=high,"code")
    q = codes.astype("i1")
    if bits==4:
        z = q.view("u1")&15
        q = z[::2]|(z[1::2]<<4)
    raw = EXP.pack(*exponents)+q.tobytes()
    check(len(raw)==width(bits),"packet")
    return raw


def restore(raw,bits):
    check(len(raw)==width(bits),"lexical payload")
    e = np.asarray(EXP.unpack_from(raw))
    check(min(e)>=-149 and max(e)<=127,"scale")
    if bits==4:
        z = np.frombuffer(raw,"u1",offset=EXP.size)
        q = np.empty(256,"i1")
        q[::2],q[1::2] = z&15,z>>4
        q[q>=8] -= 16
    else:
        q = np.frombuffer(raw,"i1",offset=EXP.size)
    check(int(q.min())>-(1<<(bits-1)),"reserved")
    values = np.ldexp(q.astype(float).reshape(8,32),e[:,None]).ravel()
    check(np.isfinite(values).all(),"lexical output")
    return values


def reserve(actual,virtual,credit,d,base,bits,limit):
    check(base>0 and credit>=SCHEDULE and actual>=virtual>=0 and limit>=bits,"funds")
    fixed = base+TERMINAL+7*(HEADER.size+size(d,8))
    cost = fixed+14*width(bits)
    ceiling = fixed+14*width(limit)
    permitted = virtual+credit-SCHEDULE>=ceiling
    spent = SCHEDULE+int(permitted)*cost
    balance = actual+credit-spent
    cap = virtual+credit-SCHEDULE-int(permitted)*ceiling
    check(balance>=cap>=0,"remaining")
    return [int(credit),SCHEDULE+cost,spent,balance,cap,int(permitted)]


def attach(blob,lexical,node,seq,bits):
    *_,kind,_,n,_ = HEADER.unpack_from(blob)
    check(len(lexical)==width(bits),"extension")
    original = body(blob,kind,node,n,seq=seq)
    return frame(kind,node,n,original+lexical,bits=bits,seq=seq)


def separate(blob,node,seq,d,bits):
    *_,kind,_,n,_ = HEADER.unpack_from(blob)
    raw = body(blob,kind,node,n,bits=bits,seq=seq)
    v = width(bits)
    history = frame(kind,node,n,raw[:-v],seq=seq)
    return decode(history,node,seq,d),restore(raw[-v:],bits)


def broadcast(history,lexical,bits,seq):
    head = pack(history,8)
    raw = head+encode(lexical,bits)
    d = len(history)
    check(len(raw)==size(d,8)+width(bits),"broadcast")
    expected = unpack(head,d,8),restore(raw[len(head):],bits)
    paid = 0
    for node in range(1,8):
        blob = frame(CENTER,node,1,raw,bits=bits,seq=seq)
        back = body(blob,CENTER,node,1,bits=bits,seq=seq)
        value = unpack(back[:len(head)],d,8),restore(back[len(head):],bits)
        check(all(a.tobytes()==b.tobytes() for a,b in zip(expected,value,strict=True)),"center")
        paid += len(blob)
    return *expected,paid
