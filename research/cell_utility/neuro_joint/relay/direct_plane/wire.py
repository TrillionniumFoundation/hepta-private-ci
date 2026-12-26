"""Exact charges for actual framed application bytes, including the rejected second scalar."""
from collections import Counter
from fractions import Fraction as F
from struct import Struct

import numpy as np

from ..direct_bids.replay import packet
from ..direct_bitpack.codec import receive,reference,send
from ..direct_bitstar.protocol import SWITCH,plan
from ..direct_cache.codec import pack as compress,unpack as expand
from ..direct_cache.wire import ABS,DOWN,UP,Prior,live,source
from ..direct_history.system import solution
from ..direct_history.wire import ACK,pack,size,stats,unpack
from ..direct_lexical.wire import encode as lexical,restore
from ..direct_pin.wire import accept,opening
from ..direct_schur.exact import P,REPLY,aggregate,decode,encode,projected,scalar
from ..direct_schur.project import INSTALL,SCALAR,TERMS,choose
from ..direct_shards.wire import body,frame
from ..direct_shrink.metric import IDX,estimate
from ..direct_shrink.schedule import roster
from ..model import check
from ..transport.frames import HEADER
from .plane import RANDOM,installed,interaction,representable


KINDS = ("plain","matched","previous","random")
EXTRA = 7*(REPLY.size+2*SCALAR.size)
VECTOR,NOISE,PAIR,MODEL = range(121,125)
TWO = Struct("<ff")
DEFAULT = {"python":reference}


def admit(kind,previous,seq,flags,nominal,base):
    check(kind in KINDS and len(flags)==7 and 0<base<=nominal,"admission")
    return bool(kind!="plain" and live(previous,seq) and all(flags) and nominal-base>=EXTRA)


def upstream(rows,quotes,seq,position,previous,kind):
    order = roster(position.root)
    summaries,lengths,credits,flags = [],[0]*8,[0]*8,[]
    signals = []
    actual = 0
    for slot,owner in enumerate(order):
        x,y = rows[owner]
        state = stats(x[:,IDX],y)
        signal = packet(x,y)
        blob = send("python",slot or 1,seq,state,quotes[owner],signal,DEFAULT)
        check(len(blob)<=quotes[owner],"opening")
        if not slot:
            credits[owner],counts,g = quotes[owner],state,restore(signal,4)
        else:
            policy = "absolute" if kind=="plain" else "held"
            short = opening(source(blob,UP,slot,seq),policy,previous[owner])
            actual += len(short)
            raw,flag = accept(short,slot,seq,policy)
            check(len(short)<len(blob) and raw==blob,"normalized")
            flags.append(flag)
            credits[owner],counts,g = receive("python",raw,slot,seq,DEFAULT)
            blob = raw
        lengths[owner] = len(blob)
        summaries.append(counts)
        signals.append(g)
    nxt,nominal = plan(position,"cycle",seq,credits,lengths)
    state = np.sum(summaries,axis=0)
    root = position.root
    proposal,_ = estimate(rows[root][0][:,65:],int(state[0]),np.sum(signals,axis=0),"diagonal")
    raw = lexical(proposal,4)
    coded = compress(raw)
    base_fee = actual+7*(HEADER.size+len(coded)+120)
    authorized = admit(kind,previous[root],seq,flags,nominal,base_fee)
    op = (NOISE if kind=="random" else VECTOR) if authorized else ABS[DOWN]
    direction = restore(raw,4)
    other = np.zeros(256)
    cost = Counter(upload=actual)
    for slot,owner in enumerate(order):
        if slot:
            message = frame(op,slot,1,coded,bits=4,seq=seq)
            cost["direction"] += len(message)
            local = expand(body(message,op,slot,1,bits=4,seq=seq))
            check(local==raw,"downlink")
        if authorized:
            check(live(previous[owner],seq),"held copy")
            z = RANDOM if op==NOISE else restore(previous[owner].raw,4)
            if slot:
                check(z.tobytes()==other.tobytes(),"common basis")
            else:
                other = z
    check(cost.total()+840==base_fee,"base fee")
    return state,direction,other,authorized,raw,cost,nxt,nominal


def projected_reply(inputs,v,z,extended,seq):
    values = []
    for rows in inputs:
        terms = projected(rows,v)
        if extended:
            terms += projected(rows,z)+[interaction(rows,v,z)]
        values.append(terms)
    centers = [values[0]]
    radii = [[F(0)]*len(values[0])]
    count = 0
    width = P+2
    for slot,row in enumerate(values[1:],1):
        raw = encode(row[:width])
        if extended:
            raw += encode(row[width:-1])+SCALAR.pack(float(row[-1]))
        op = PAIR if extended else TERMS
        message = frame(op,slot,1,raw,bits=8,seq=seq)
        count += len(message)
        received = body(message,op,slot,1,bits=8,seq=seq)
        middle,radius = decode(received[:REPLY.size])
        if extended:
            c,r = decode(received[REPLY.size:-SCALAR.size])
            t,e = scalar(SCALAR.unpack(received[-SCALAR.size:])[0])
            middle += c+[t]
            radius += r+[e]
        check(all(abs(x-y)<=r for x,y,r in zip(row,middle,radius,strict=True)),"outward")
        centers.append(middle)
        radii.append(radius)
    return aggregate(centers),aggregate(radii),count


def single(state,v,center,radius):
    initial = unpack(pack(solution(state,P),8),P,8)
    records,_,_,_ = choose(state,initial,v,center[:P+2],radius[:P+2])
    return records["guard"]


def install(v,z,coeff,extended,nxt,seq):
    beta,x,y = coeff
    check(extended or y==0.,"second coefficient")
    w = installed(v,z,coeff)
    check(representable(v,z,x,y),"installed rounding")
    op = MODEL if extended else INSTALL
    scalars = TWO.pack(x,y) if extended else SCALAR.pack(x)
    data = pack(beta,8)+scalars+nxt.notice()
    length = size(P,8)
    paid = Counter()
    for i in range(1,8):
        message = frame(op,i,1,data,bits=8,seq=seq)
        raw = body(message,op,i,1,bits=8,seq=seq)
        check(raw[-SWITCH.size:]==nxt.notice(),"notice")
        h = unpack(raw[:length],P,8)
        a,b = TWO.unpack_from(raw,length) if extended else (SCALAR.unpack_from(raw,length)[0],0.)
        check(installed(v,z,(h,a,b)).tobytes()==w.tobytes(),"installed")
        ack = frame(ACK,i,1,bytes([nxt.root]),seq=seq)
        check(body(ack,ACK,i,1,seq=seq)==bytes([nxt.root]),"ack")
        paid.update(final=len(message),ack=len(ack))
    return w,paid
