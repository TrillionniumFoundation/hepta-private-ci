from collections import Counter
from struct import Struct

import numpy as np

from ..direct_shards.wire import COUNT,N,body,frame
from ..model import check
from ..transport.frames import HEADER


SCALE = Struct("<d")
INITIAL,REQUEST,RESPONSE,VERIFY,RESULT = range(21,26)
FORMATS = ("i8","i16","f32")
SIGNED = {"i8":(127,"i1"),"i16":(32767,"<i2")}
VALIDATION = 7*(2*HEADER.size+N*(4+8))


def width(kind):
    if kind=="f32":
        return 4*N
    return SCALE.size+N*np.dtype(SIGNED[kind][1]).itemsize


def vector(v,kind):
    check(v.shape==(N,) and np.isfinite(v).all(),"input vector")
    if kind=="f32":
        f = v.astype("<f4")
        check(np.isfinite(f).all(),"overflow")
        return f.tobytes()
    high,fmt = SIGNED[kind]
    peak = float(np.max(abs(v)))
    scale = peak/high if peak else 1.
    check(scale>0. and np.isfinite(scale),"scale")
    z = np.rint(v/scale)
    check(np.max(abs(z))<=high,"range")
    return SCALE.pack(scale)+z.astype(fmt).tobytes()


def decode(raw,kind):
    check(len(raw)==width(kind),"width")
    if kind=="f32":
        a = np.frombuffer(raw,"<f4").astype(float)
    else:
        high,fmt = SIGNED[kind]
        scale, = SCALE.unpack_from(raw)
        z = np.frombuffer(raw[SCALE.size:],fmt)
        check(0.<scale and np.isfinite(scale) and np.all(z>=-high),"signed code")
        a = z.astype(float)*scale
    check(np.isfinite(a).all(),"decoded vector")
    return a


class Channel:
    def __init__(self,cap,kind,diagonal):
        self.cost = Counter()
        self.cap,self.kind = cap,kind
        self.initial = 7*(HEADER.size+COUNT.size+width(kind)*(1+int(diagonal)))
        self.round = 14*(HEADER.size+width(kind))
        self.rounds = (cap-VALIDATION-self.initial)//self.round
        check(self.rounds>=1,"minimum budget")

    def send(self,key,opcode,node,n,raw,step=0):
        check(1<=node<8,"remote")
        message = frame(opcode,node,n,raw,seq=step)
        self.cost[key] += len(message)
        check(sum(self.cost.values())<=self.cap,"budget")
        return body(message,opcode,node,n,seq=step)

    def startup(self,node,n,v,diag):
        raw = COUNT.pack(n)+vector(v,self.kind)
        if diag is not None:
            raw += vector(diag,self.kind)
        body = self.send("setup_up",INITIAL,node,n,raw)
        check(COUNT.unpack_from(body)==(n,),"count")
        end = COUNT.size+width(self.kind)
        return decode(body[COUNT.size:end],self.kind),(
            None if diag is None else decode(body[end:],self.kind))

    def receipt(self,rounds):
        check(self.cost["setup_up"]==self.initial and
              self.cost["search_up"]+self.cost["search_down"]==rounds*self.round and
              self.cost["verify_up"]+self.cost["verify_down"]==VALIDATION,"costs")
        return dict(charges=dict(self.cost),cap=self.cap,spent=sum(self.cost.values()),
                    rounds=rounds,capacity=self.rounds)
